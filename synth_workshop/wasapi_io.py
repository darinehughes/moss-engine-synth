"""Opt-in WASAPI shared, event-driven 48 kHz stereo float output.

Import/construction never loads a DLL or touches an audio device. COM objects,
buffer ownership and optional MMCSS registration stay on the audio worker.
Windows chooses its normal shared period; no exclusive mode, device settings,
IAudioClient3 period changes, global timer changes or process priority changes.

Microsoft API contracts:
https://learn.microsoft.com/windows/win32/api/audioclient/nf-audioclient-iaudioclient-initialize
https://learn.microsoft.com/windows/win32/api/audioclient/nf-audioclient-iaudioclient-getcurrentpadding
https://learn.microsoft.com/windows/win32/api/audioclient/nf-audioclient-iaudiorenderclient-getbuffer
https://learn.microsoft.com/windows/win32/api/audioclient/nf-audioclient-iaudiorenderclient-releasebuffer
https://learn.microsoft.com/windows/win32/coreaudio/audclnt-streamflags-xxx-constants
https://learn.microsoft.com/windows/win32/coreaudio/pkey-device-friendlyname
https://learn.microsoft.com/windows/win32/api/avrt/nf-avrt-avsetmmthreadcharacteristicsw
"""
from dataclasses import dataclass
import ctypes as ct
import os
import threading
import time
import uuid

import numpy as np
from .engine import SR, PEAK_CEILING

UINT32, DWORD, WORD = ct.c_uint32, ct.c_uint32, ct.c_uint16
HRESULT, REFERENCE_TIME, HANDLE = ct.c_int32, ct.c_int64, ct.c_void_p
_CALL = getattr(ct, 'WINFUNCTYPE', ct.CFUNCTYPE)
STREAM_FLAGS = 0x00040000 | 0x80000000 | 0x08000000  # EVENTCALLBACK, AUTOCONVERTPCM, SRC_DEFAULT_QUALITY
WAIT_OBJECT_0, WAIT_TIMEOUT = 0, 258
MAX_RENDER_FRAMES = 4096


class DeviceError(RuntimeError):
    pass


@dataclass(frozen=True)
class Device:
    id: str | None
    name: str


@dataclass(frozen=True)
class StreamInfo:
    buffer_frames: int
    stream_latency_ms: float | None = None


class GUID(ct.Structure):
    _fields_ = [('Data1', DWORD), ('Data2', WORD), ('Data3', WORD), ('Data4', ct.c_ubyte * 8)]

    @classmethod
    def parse(cls, value):
        return cls.from_buffer_copy(uuid.UUID(value).bytes_le)


class WAVEFORMATEX(ct.Structure):
    _pack_ = 1
    _fields_ = [('wFormatTag', WORD), ('nChannels', WORD), ('nSamplesPerSec', DWORD),
                ('nAvgBytesPerSec', DWORD), ('nBlockAlign', WORD), ('wBitsPerSample', WORD), ('cbSize', WORD)]


class PROPERTYKEY(ct.Structure):
    _fields_ = [('fmtid', GUID), ('pid', DWORD)]


class _BLOB(ct.Structure):
    _fields_ = [('cbSize', DWORD), ('pBlobData', ct.c_void_p)]


class _PropValue(ct.Union):
    _fields_ = [('pwszVal', ct.c_void_p), ('uhVal', ct.c_uint64), ('blob', _BLOB)]


class PROPVARIANT(ct.Structure):
    _anonymous_ = ('value',)
    _fields_ = [('vt', WORD), ('reserved1', WORD), ('reserved2', WORD), ('reserved3', WORD),
                ('value', _PropValue)]


CLSID_ENUMERATOR = GUID.parse('bcde0395-e52f-467c-8e3d-c4579291692e')
IID_ENUMERATOR = GUID.parse('a95664d2-9614-4f35-a746-de8db63617e6')
IID_AUDIO_CLIENT = GUID.parse('1cb9ad4c-dbfa-4c32-b178-c2f568a703b2')
IID_RENDER_CLIENT = GUID.parse('f294acfc-3146-4483-a7bf-addca7c260e2')
FRIENDLY_NAME = PROPERTYKEY(GUID.parse('a45c254e-df1c-4efd-8020-67d146a850e0'), 14)


def _check(result, operation):
    if result & 0x80000000:
        raise DeviceError(f'{operation} failed (HRESULT 0x{result & 0xffffffff:08X}).')


class _Com:
    """One owned interface pointer; every method is called on its owner thread."""
    def __init__(self, pointer=None):
        self.pointer = ct.c_void_p(pointer)

    def call(self, index, argtypes=(), *args):
        if not self.pointer:
            raise DeviceError('An audio interface has already been released.')
        table = ct.cast(self.pointer, ct.POINTER(ct.POINTER(ct.c_void_p))).contents
        method = _CALL(HRESULT, ct.c_void_p, *argtypes)(table[index])
        result = method(self.pointer, *args)
        _check(result, f'WASAPI method {index}')
        return result

    def release(self):
        if self.pointer:
            table = ct.cast(self.pointer, ct.POINTER(ct.POINTER(ct.c_void_p))).contents
            _CALL(DWORD, ct.c_void_p)(table[2])(self.pointer)
            self.pointer = ct.c_void_p()


class _NativeAPI:
    """Small injectable session API, created only for refresh or connection.

    open, padding, get_buffer, release_buffer, start, stop and close belong to
    one worker. wake only signals a kernel event and is safe from the UI thread.
    """
    def __init__(self):
        if os.name != 'nt':
            raise DeviceError('WASAPI audio requires Windows.')
        self.ole = ct.WinDLL('ole32.dll')
        self.kernel = ct.WinDLL('kernel32.dll', use_last_error=True)
        for name, args, result in (
            ('CoInitializeEx', [ct.c_void_p, DWORD], HRESULT),
            ('CoUninitialize', [], None),
            ('CoCreateInstance', [ct.POINTER(GUID), ct.c_void_p, DWORD, ct.POINTER(GUID), ct.POINTER(ct.c_void_p)], HRESULT),
            ('CoTaskMemFree', [ct.c_void_p], None),
            ('PropVariantClear', [ct.POINTER(PROPVARIANT)], HRESULT),
        ):
            method = getattr(self.ole, name)
            method.argtypes, method.restype = args, result
        for name, args, result in (
            ('CreateEventW', [ct.c_void_p, ct.c_int32, ct.c_int32, ct.c_wchar_p], HANDLE),
            ('SetEvent', [HANDLE], ct.c_int32),
            ('WaitForSingleObject', [HANDLE, DWORD], DWORD),
            ('CloseHandle', [HANDLE], ct.c_int32),
        ):
            method = getattr(self.kernel, name)
            method.argtypes, method.restype = args, result
        self._com_initialized = False
        self._enumerator = self._endpoint = self._client = self._render = None
        self._event = None
        self._event_lock = threading.Lock()
        self._started = False
        self._owned_frames = 0
        self._avrt = self._mmcss = None

    def _initialize_com(self):
        result = self.ole.CoInitializeEx(None, 0)  # Worker uses MTA; enumeration can reuse an existing STA.
        if result & 0xffffffff == 0x80010106:  # RPC_E_CHANGED_MODE: this caller already initialized COM.
            return
        _check(result, 'COM initialization')
        self._com_initialized = True  # Balance both S_OK and S_FALSE.

    def _new_enumerator(self):
        pointer = ct.c_void_p()
        _check(self.ole.CoCreateInstance(ct.byref(CLSID_ENUMERATOR), None, 1,
                                        ct.byref(IID_ENUMERATOR), ct.byref(pointer)), 'Audio endpoint discovery')
        return _Com(pointer.value)

    def list_outputs(self):
        self._initialize_com()
        collection = None
        try:
            self._enumerator = self._new_enumerator()
            pointer = ct.c_void_p()
            self._enumerator.call(3, (ct.c_int32, DWORD, ct.POINTER(ct.c_void_p)), 0, 1, ct.byref(pointer))
            collection = _Com(pointer.value)
            count = UINT32()
            collection.call(3, (ct.POINTER(UINT32),), ct.byref(count))
            result = []
            for index in range(count.value):
                pointer = ct.c_void_p()
                collection.call(4, (UINT32, ct.POINTER(ct.c_void_p)), index, ct.byref(pointer))
                endpoint, properties = _Com(pointer.value), None
                identifier, value = ct.c_void_p(), PROPVARIANT()
                try:
                    endpoint.call(5, (ct.POINTER(ct.c_void_p),), ct.byref(identifier))
                    endpoint_id = ct.wstring_at(identifier.value)
                    name = endpoint_id
                    try:
                        pointer = ct.c_void_p()
                        endpoint.call(4, (DWORD, ct.POINTER(ct.c_void_p)), 0, ct.byref(pointer))
                        properties = _Com(pointer.value)
                        properties.call(5, (ct.POINTER(PROPERTYKEY), ct.POINTER(PROPVARIANT)),
                                        ct.byref(FRIENDLY_NAME), ct.byref(value))
                        if value.vt == 31 and value.pwszVal:  # VT_LPWSTR
                            name = ct.wstring_at(value.pwszVal)
                    except DeviceError:
                        pass  # An endpoint can disappear while the Refresh list is being built.
                    result.append(Device(endpoint_id, name))
                finally:
                    self.ole.PropVariantClear(ct.byref(value))
                    self.ole.CoTaskMemFree(identifier)
                    if properties:
                        properties.release()
                    endpoint.release()
            return result
        finally:
            if collection:
                collection.release()
            self.close()

    def open(self, device_id):
        self._initialize_com()
        self._enumerator = self._new_enumerator()
        pointer = ct.c_void_p()
        if device_id is None:
            self._enumerator.call(4, (ct.c_int32, ct.c_int32, ct.POINTER(ct.c_void_p)),
                                  0, 1, ct.byref(pointer))  # eRender, eMultimedia
        else:
            self._enumerator.call(5, (ct.c_wchar_p, ct.POINTER(ct.c_void_p)), device_id, ct.byref(pointer))
        self._endpoint = _Com(pointer.value)
        pointer = ct.c_void_p()
        self._endpoint.call(3, (ct.POINTER(GUID), DWORD, ct.c_void_p, ct.POINTER(ct.c_void_p)),
                            ct.byref(IID_AUDIO_CLIENT), 23, None, ct.byref(pointer))
        self._client = _Com(pointer.value)
        format = WAVEFORMATEX(3, 2, SR, SR * 8, 8, 32, 0)  # IEEE float, complete stereo frames.
        self._client.call(3, (ct.c_int32, DWORD, REFERENCE_TIME, REFERENCE_TIME,
                              ct.POINTER(WAVEFORMATEX), ct.POINTER(GUID)),
                          0, STREAM_FLAGS, 0, 0, ct.byref(format), None)
        self._event = self.kernel.CreateEventW(None, False, False, None)  # Auto-reset.
        if not self._event:
            raise DeviceError('Could not create the WASAPI audio event.')
        self._client.call(13, (HANDLE,), self._event)
        pointer = ct.c_void_p()
        self._client.call(14, (ct.POINTER(GUID), ct.POINTER(ct.c_void_p)),
                          ct.byref(IID_RENDER_CLIENT), ct.byref(pointer))
        self._render = _Com(pointer.value)
        frames = UINT32()
        self._client.call(4, (ct.POINTER(UINT32),), ct.byref(frames))
        latency = REFERENCE_TIME()
        try:
            self._client.call(5, (ct.POINTER(REFERENCE_TIME),), ct.byref(latency))
            latency_ms = latency.value / 10000
        except DeviceError:
            latency_ms = None
        # MMCSS affects this worker only and is restored during close. Failure is optional.
        try:
            self._avrt = ct.WinDLL('avrt.dll')
            self._avrt.AvSetMmThreadCharacteristicsW.argtypes = [ct.c_wchar_p, ct.POINTER(DWORD)]
            self._avrt.AvSetMmThreadCharacteristicsW.restype = HANDLE
            self._avrt.AvRevertMmThreadCharacteristics.argtypes = [HANDLE]
            self._avrt.AvRevertMmThreadCharacteristics.restype = ct.c_int32
            index = DWORD()
            self._mmcss = self._avrt.AvSetMmThreadCharacteristicsW('Audio', ct.byref(index))
        except (OSError, AttributeError):
            pass
        return StreamInfo(frames.value, latency_ms)

    def padding(self):
        frames = UINT32()
        self._client.call(6, (ct.POINTER(UINT32),), ct.byref(frames))
        return frames.value

    def get_buffer(self, frames):
        pointer = ct.c_void_p()
        self._render.call(3, (UINT32, ct.POINTER(ct.c_void_p)), frames, ct.byref(pointer))
        self._owned_frames = frames
        return pointer.value

    def release_buffer(self, frames, silent=False):
        self._render.call(4, (UINT32, DWORD), frames, 2 if silent else 0)
        self._owned_frames = 0

    def start(self):
        self._client.call(10)
        self._started = True

    def stop(self):
        if self._started:
            try:
                self._client.call(11)
            finally:
                self._started = False

    def wait(self, milliseconds):
        result = self.kernel.WaitForSingleObject(self._event, milliseconds)
        if result not in (WAIT_OBJECT_0, WAIT_TIMEOUT):
            raise DeviceError('WASAPI event wait failed.')
        return result == WAIT_OBJECT_0

    def wake(self):
        with self._event_lock:
            if self._event:
                self.kernel.SetEvent(self._event)

    def close(self):
        errors = []
        try:
            if self._owned_frames and self._render:
                try:
                    self.release_buffer(self._owned_frames, silent=True)
                except Exception as error:
                    errors.append(str(error))
            try:
                self.stop()
            except Exception as error:
                errors.append(str(error))
            for name in ('_render', '_client', '_endpoint', '_enumerator'):
                interface = getattr(self, name)
                if interface:
                    interface.release()
                    setattr(self, name, None)
            with self._event_lock:
                if self._event:
                    self.kernel.CloseHandle(self._event)
                    self._event = None
        finally:
            if self._mmcss:
                self._avrt.AvRevertMmThreadCharacteristics(self._mmcss)
                self._mmcss = None
            if self._com_initialized:
                self.ole.CoUninitialize()
                self._com_initialized = False
        if errors:
            raise DeviceError('; '.join(errors))


def list_audio_outputs(*, api=None):
    """Explicit Refresh action only; the default follows Windows' multimedia role."""
    api = api if api is not None else _NativeAPI()
    return [Device(None, 'Windows default output'), *api.list_outputs()]


class StreamingOutput:
    """Render only available sample frames on a single event-driven worker.

    api is a fakeable session interface. Renderer work precedes GetBuffer, so
    native buffer ownership covers only a bounded copy and ReleaseBuffer pair.
    """
    def __init__(self, render, device_id=None, on_error=None, *, api=None):
        if not callable(render):
            raise TypeError('render must be callable.')
        if device_id is not None and (not isinstance(device_id, str) or not device_id.strip()):
            raise ValueError('device_id must be an endpoint ID string or None for Windows default.')
        self.render, self.device_id, self.on_error = render, device_id, on_error
        self._provided_api, self._api = api, None
        self._thread = None
        self._stop, self._ready = threading.Event(), threading.Event()
        self._stats_lock = threading.Lock()
        self._running, self._error = False, None
        self._reset_stats()

    def _reset_stats(self):
        with self._stats_lock:
            self._stats = dict(rendered_blocks=0, render_max_ms=0.0, render_overruns=0,
                               queue_starvations=0, input_peak_dbfs=-240.0, peak_guard_samples=0,
                               buffer_frames=0, buffer_latency_ms=0.0, stream_latency_ms=None)

    @property
    def running(self):
        return self._running

    @property
    def diagnostics(self):
        """Empty padding is a possible gap, not a measured physical dropout.

        Shared-buffer duration excludes MIDI/USB, converters and acoustic delay.
        GetStreamLatency, when supported, is reported separately by Windows.
        """
        with self._stats_lock:
            result = dict(self._stats)
        return dict(result, backend='WASAPI shared', sample_rate=SR, channels=2,
                    pcm_bits=32, sample_format='float32', last_error=self._error)

    def start(self):
        if self.running:
            return
        if self._thread and self._thread.is_alive():
            raise DeviceError('The previous audio worker is still closing.')
        self._stop.clear()
        self._ready.clear()
        self._error = None
        self._reset_stats()
        self._thread = threading.Thread(target=self._run, name='mes-wasapi-stream', daemon=True)
        self._thread.start()
        if not self._ready.wait(2):
            self._stop.set()
            raise DeviceError('WASAPI startup timed out; reconnect after the worker finishes closing.')
        if self._error:
            raise DeviceError(self._error)

    def _render_frames(self, frames):
        began = time.perf_counter()
        audio = np.asarray(self.render(frames))
        if audio.shape != (frames, 2) or not np.issubdtype(audio.dtype, np.floating) or not np.isfinite(audio).all():
            raise DeviceError('Live renderer returned invalid stereo sample frames.')
        absolute = np.abs(audio)
        peak = float(np.max(absolute))
        guarded = int(np.count_nonzero(absolute > PEAK_CEILING))
        audio = np.ascontiguousarray(np.clip(audio, -PEAK_CEILING, PEAK_CEILING), dtype='<f4')
        elapsed = (time.perf_counter() - began) * 1000
        with self._stats_lock:
            self._stats['rendered_blocks'] += 1
            self._stats['render_max_ms'] = max(self._stats['render_max_ms'], elapsed)
            self._stats['render_overruns'] += elapsed > frames / SR * 1000
            self._stats['input_peak_dbfs'] = max(self._stats['input_peak_dbfs'], 20 * float(np.log10(max(peak, 1e-12))))
            self._stats['peak_guard_samples'] += guarded
        return audio

    def _fill_available(self, capacity, *, priming=False):
        padding = self._api.padding()
        if not 0 <= padding <= capacity:
            raise DeviceError('WASAPI returned an invalid buffer padding count.')
        if not priming and padding == 0:
            with self._stats_lock:
                self._stats['queue_starvations'] += 1
        remaining = capacity - padding
        while remaining and not self._stop.is_set():
            frames = min(remaining, MAX_RENDER_FRAMES)
            audio = self._render_frames(frames)
            if self._stop.is_set():
                break
            pointer = self._api.get_buffer(frames)
            silent = True
            try:
                if not pointer:
                    raise DeviceError('WASAPI returned an empty buffer pointer.')
                ct.memmove(pointer, audio.ctypes.data, frames * 8)
                silent = False
            finally:
                self._api.release_buffer(frames, silent=silent)
            remaining -= frames

    def _run(self):
        started = False
        try:
            self._api = self._provided_api if self._provided_api is not None else _NativeAPI()
            info = self._api.open(self.device_id)
            if not 1 <= info.buffer_frames <= SR:
                raise DeviceError('WASAPI returned an invalid shared buffer size.')
            with self._stats_lock:
                self._stats.update(buffer_frames=info.buffer_frames,
                                   buffer_latency_ms=info.buffer_frames / SR * 1000,
                                   stream_latency_ms=info.stream_latency_ms)
            self._fill_available(info.buffer_frames, priming=True)
            if self._stop.is_set():
                return
            self._api.start()  # Initial buffer is fully populated before the clock starts.
            started = True
            self._running = True
            self._ready.set()
            last_event = time.monotonic()
            while not self._stop.is_set():
                signaled = self._api.wait(100)
                if self._stop.is_set():
                    break
                if signaled:
                    last_event = time.monotonic()
                    self._fill_available(info.buffer_frames)
                elif time.monotonic() - last_event > 2:
                    raise DeviceError('WASAPI stopped signaling audio buffers. Reconnect the device to resume.')
        except Exception as error:
            self._error = str(error)
        finally:
            self._running = False
            self._stop.set()
            if self._api is not None:
                for operation in ([self._api.stop] if started else []) + [self._api.close]:
                    try:
                        operation()
                    except Exception as error:
                        self._error = f'{self._error + "; " if self._error else ""}{error}'
            self._ready.set()
            if self._error and self.on_error:
                try:
                    self.on_error(self._error)
                except Exception:
                    pass  # User callbacks must not keep native audio resources alive.

    def close(self):
        self._stop.set()
        if self._api is not None:
            try:
                self._api.wake()
            except Exception:
                pass  # The worker may already have closed the event.
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(2)
            if self._thread.is_alive():
                raise DeviceError('WASAPI worker did not finish closing; its resources remain on that worker.')
