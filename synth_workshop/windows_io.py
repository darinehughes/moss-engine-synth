"""Opt-in Windows MIDI input and frame-aligned streaming audio, without packages.

Importing or constructing these objects never enumerates or opens a device.
WinMM is a compatibility backend, not an ASIO or hard-realtime guarantee.
Audio uses a native event and a worker; MIDI's native callback only enqueues.
Unexpected driver close notifications stop MIDI input. Whether a physical USB
unplug produces such a notification depends on the device driver.

API references (Microsoft):
https://learn.microsoft.com/windows/win32/api/mmeapi/nf-mmeapi-midiinopen
https://learn.microsoft.com/windows/win32/api/mmeapi/ns-mmeapi-wavehdr
https://learn.microsoft.com/windows/win32/api/mmeapi/nf-mmeapi-waveoutopen
https://learn.microsoft.com/windows/win32/multimedia/using-an-callback-to-process-driver-messages
https://learn.microsoft.com/windows/win32/multimedia/mim-close
"""
from dataclasses import dataclass
from collections import deque
import ctypes as ct
import os
from queue import Empty, Full, Queue
import threading
import time
import numpy as np
from .engine import SR, PEAK_CEILING

WORD, DWORD, UINT = ct.c_uint16, ct.c_uint32, ct.c_uint32
DWORD_PTR, HANDLE = ct.c_size_t, ct.c_void_p
CALLBACK_FUNCTION, CALLBACK_EVENT, MIDI_IO_STATUS = 0x30000, 0x50000, 0x20
MIM_CLOSE, MIM_DATA, MIM_ERROR, MIM_MOREDATA = 0x3C2, 0x3C3, 0x3C5, 0x3CC
WHDR_DONE = 1
WAVE_MAPPER = 0xFFFFFFFF
WAIT_OBJECT_0, WAIT_TIMEOUT = 0, 258
_CALLBACK = getattr(ct, 'WINFUNCTYPE', ct.CFUNCTYPE)(None, HANDLE, UINT, DWORD_PTR, DWORD_PTR, DWORD_PTR)
# A defective driver must not be allowed to retain pointers into freed Python
# storage. Exceptional failed closes are retained for the life of the process.
_retained_resources = []


class DeviceError(RuntimeError):
    pass


@dataclass(frozen=True)
class Device:
    id: int
    name: str


class WAVEFORMATEX(ct.Structure):
    _pack_ = 1
    _fields_ = [('wFormatTag', WORD), ('nChannels', WORD), ('nSamplesPerSec', DWORD),
                ('nAvgBytesPerSec', DWORD), ('nBlockAlign', WORD), ('wBitsPerSample', WORD), ('cbSize', WORD)]


class WAVEHDR(ct.Structure):
    _fields_ = [('lpData', ct.c_void_p), ('dwBufferLength', DWORD), ('dwBytesRecorded', DWORD),
                ('dwUser', DWORD_PTR), ('dwFlags', DWORD), ('dwLoops', DWORD),
                ('lpNext', ct.c_void_p), ('reserved', DWORD_PTR)]


class MIDIINCAPSW(ct.Structure):
    _fields_ = [('wMid', WORD), ('wPid', WORD), ('vDriverVersion', DWORD),
                ('szPname', WORD*32), ('dwSupport', DWORD)]


class WAVEOUTCAPSW(ct.Structure):
    _fields_ = [('wMid', WORD), ('wPid', WORD), ('vDriverVersion', DWORD),
                ('szPname', WORD*32), ('dwFormats', DWORD), ('wChannels', WORD),
                ('wReserved1', WORD), ('dwSupport', DWORD)]


def _name(caps):
    return bytes(caps.szPname).decode('utf-16-le').split('\0', 1)[0]


class _NativeAPI:
    """ctypes bindings. Created only by an explicit Refresh or Start action."""
    def __init__(self):
        if os.name != 'nt':
            raise DeviceError('Live MIDI/audio currently requires Windows.')
        self.winmm = ct.WinDLL('winmm.dll')
        self.kernel = ct.WinDLL('kernel32.dll', use_last_error=True)
        for name, args in {
            'midiInGetNumDevs': [], 'waveOutGetNumDevs': [],
            'midiInGetDevCapsW': [DWORD_PTR, ct.POINTER(MIDIINCAPSW), UINT],
            'waveOutGetDevCapsW': [DWORD_PTR, ct.POINTER(WAVEOUTCAPSW), UINT],
            'midiInOpen': [ct.POINTER(HANDLE), UINT, DWORD_PTR, DWORD_PTR, DWORD],
            'midiInStart': [HANDLE], 'midiInStop': [HANDLE], 'midiInReset': [HANDLE], 'midiInClose': [HANDLE],
            'waveOutOpen': [ct.POINTER(HANDLE), UINT, ct.POINTER(WAVEFORMATEX), DWORD_PTR, DWORD_PTR, DWORD],
            'waveOutPrepareHeader': [HANDLE, ct.POINTER(WAVEHDR), UINT],
            'waveOutWrite': [HANDLE, ct.POINTER(WAVEHDR), UINT],
            'waveOutUnprepareHeader': [HANDLE, ct.POINTER(WAVEHDR), UINT],
            'waveOutReset': [HANDLE], 'waveOutClose': [HANDLE],
            'waveOutPause': [HANDLE], 'waveOutRestart': [HANDLE],
            'midiInGetErrorTextW': [UINT, ct.c_wchar_p, UINT],
            'waveOutGetErrorTextW': [UINT, ct.c_wchar_p, UINT],
        }.items():
            function = getattr(self.winmm, name)
            function.argtypes, function.restype = args, UINT
        for name, args, result in (
            ('CreateEventW', [ct.c_void_p, ct.c_int, ct.c_int, ct.c_wchar_p], HANDLE),
            ('SetEvent', [HANDLE], ct.c_int), ('ResetEvent', [HANDLE], ct.c_int),
            ('WaitForSingleObject', [HANDLE, DWORD], DWORD), ('CloseHandle', [HANDLE], ct.c_int),
        ):
            function = getattr(self.kernel, name)
            function.argtypes, function.restype = args, result

    def _check(self, code, operation, midi=False):
        if code:
            text = ct.create_unicode_buffer(256)
            function = self.winmm.midiInGetErrorTextW if midi else self.winmm.waveOutGetErrorTextW
            function(code, text, len(text))
            raise DeviceError(f'{operation}: {text.value or "Windows multimedia error"} ({code})')

    def midi_devices(self):
        devices = []
        for index in range(self.winmm.midiInGetNumDevs()):
            caps = MIDIINCAPSW()
            self._check(self.winmm.midiInGetDevCapsW(index, ct.byref(caps), ct.sizeof(caps)), 'List MIDI input', True)
            devices.append(Device(index, _name(caps)))
        return devices

    def audio_devices(self):
        devices = [Device(-1, 'Windows default output')]
        for index in range(self.winmm.waveOutGetNumDevs()):
            caps = WAVEOUTCAPSW()
            self._check(self.winmm.waveOutGetDevCapsW(index, ct.byref(caps), ct.sizeof(caps)), 'List audio output')
            devices.append(Device(index, _name(caps)))
        return devices

    def midi_open(self, device, callback):
        handle = HANDLE()
        self._check(self.winmm.midiInOpen(ct.byref(handle), device,
                    ct.cast(callback, ct.c_void_p).value, 0, CALLBACK_FUNCTION | MIDI_IO_STATUS), 'Open MIDI input', True)
        return handle

    def midi_start(self, handle):
        self._check(self.winmm.midiInStart(handle), 'Start MIDI input', True)

    def midi_stop(self, handle):
        self._check(self.winmm.midiInStop(handle), 'Stop MIDI input', True)

    def midi_reset(self, handle):
        self._check(self.winmm.midiInReset(handle), 'Reset MIDI input', True)

    def midi_close(self, handle):
        self._check(self.winmm.midiInClose(handle), 'Close MIDI input', True)

    def event_create(self):
        event = self.kernel.CreateEventW(None, True, False, None)
        if not event:
            raise DeviceError(f'Could not create audio event ({ct.get_last_error()}).')
        return event

    def event_set(self, event):
        if not self.kernel.SetEvent(event):
            raise DeviceError('Could not signal audio event.')

    def event_reset(self, event):
        if not self.kernel.ResetEvent(event):
            raise DeviceError('Could not reset audio event.')

    def event_wait(self, event, timeout_ms):
        result = self.kernel.WaitForSingleObject(event, timeout_ms)
        if result not in (WAIT_OBJECT_0, WAIT_TIMEOUT):
            raise DeviceError('Waiting for the audio device failed.')
        return result == WAIT_OBJECT_0

    def event_close(self, event):
        if not self.kernel.CloseHandle(event):
            raise DeviceError('Could not close audio event.')

    def wave_open(self, device, format, event):
        handle = HANDLE()
        self._check(self.winmm.waveOutOpen(ct.byref(handle), WAVE_MAPPER if device == -1 else device,
                    ct.byref(format), event, 0, CALLBACK_EVENT), 'Open 48 kHz audio output')
        return handle

    def wave_prepare(self, handle, header):
        self._check(self.winmm.waveOutPrepareHeader(handle, ct.byref(header), ct.sizeof(header)), 'Prepare audio buffer')

    def wave_write(self, handle, header):
        self._check(self.winmm.waveOutWrite(handle, ct.byref(header), ct.sizeof(header)), 'Write audio buffer')

    def wave_reset(self, handle):
        self._check(self.winmm.waveOutReset(handle), 'Stop audio output')

    def wave_pause(self, handle):
        self._check(self.winmm.waveOutPause(handle), 'Pause audio output for buffering')

    def wave_restart(self, handle):
        self._check(self.winmm.waveOutRestart(handle), 'Start buffered audio output')

    def wave_unprepare(self, handle, header):
        self._check(self.winmm.waveOutUnprepareHeader(handle, ct.byref(header), ct.sizeof(header)), 'Release audio buffer')

    def wave_close(self, handle):
        self._check(self.winmm.waveOutClose(handle), 'Close audio output')


def list_midi_inputs(*, api=None):
    return (api if api is not None else _NativeAPI()).midi_devices()


def list_audio_outputs(*, api=None):
    return (api if api is not None else _NativeAPI()).audio_devices()


def _notify(callback, message):
    if callback is not None:
        try:
            callback(str(message))
        except Exception:
            pass  # A status handler must not strand native buffers or callbacks.


class MidiInput:
    def __init__(self, device_id, on_message, on_error=None, *, api=None):
        if type(device_id) is not int or device_id < 0:
            raise ValueError('Select a valid MIDI input device.')
        if not callable(on_message):
            raise TypeError('MIDI message handler must be callable.')
        self.device_id, self.on_message, self.on_error = device_id, on_message, on_error
        self._api, self._handle, self._callback, self._thread = api, None, None, None
        self._queue = Queue(maxsize=1024)
        self._stop = threading.Event()
        self._native_lock = threading.Lock()
        self._accepting, self._fault = False, None
        self._driver_closed = False

    @property
    def running(self):
        return self._accepting and not self._stop.is_set()

    def _receive(self, handle, message, instance, packet, timestamp):
        if not self._accepting:
            return
        if message == MIM_CLOSE:
            # Microsoft specifies that this notification invalidates the handle.
            # The dispatcher reports the error; never call WinMM from here.
            self._driver_closed = True
            self._fault = 'The MIDI input closed unexpectedly. Reconnect to resume.'
            self._accepting = False
        elif message == MIM_ERROR:
            self._fault = 'The MIDI input reported invalid data. Reconnect to resume.'
            self._accepting = False
        elif message in (MIM_DATA, MIM_MOREDATA):
            try:
                self._queue.put_nowait(int(packet) & 0xFFFFFF)
            except Full:
                self._fault = 'MIDI input overflowed; stopped to prevent stuck notes. Reconnect to resume.'
                self._accepting = False

    def start(self):
        if self.running:
            return
        if self._handle is not None:
            raise DeviceError('Close the previous MIDI connection before restarting.')
        self._api = self._api if self._api is not None else _NativeAPI()
        self._stop.clear()
        self._fault = None
        self._driver_closed = False
        self._queue = Queue(maxsize=1024)
        self._callback = _CALLBACK(self._receive)
        try:
            self._handle = self._api.midi_open(self.device_id, self._callback)
            self._accepting = True
            self._api.midi_start(self._handle)
        except Exception:
            self._accepting = False
            self.close()
            raise
        self._thread = threading.Thread(target=self._dispatch, name='mes-midi-input', daemon=True)
        self._thread.start()

    def _dispatch(self):
        while not self._stop.is_set():
            if self._fault:
                _notify(self.on_error, self._fault)
                try:
                    self.close()
                except DeviceError as error:
                    _notify(self.on_error, error)
                return
            try:
                packet = self._queue.get(timeout=.05)
            except Empty:
                continue
            if not self._accepting or self._stop.is_set():
                continue
            try:
                self.on_message(packet)
            except Exception as error:
                self._fault = f'MIDI handler failed: {error}'
                self._accepting = False

    def close(self):
        self._accepting = False
        self._stop.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=1)
        errors = []
        with self._native_lock:
            if self._handle is not None:
                if self._driver_closed:
                    # The driver already invalidated this handle. Retain the
                    # thunk in case cleanup overlaps the closing callback's
                    # final native return, rather than freeing its code early.
                    _retained_resources.append((self._api, self._callback))
                else:
                    for function in (self._api.midi_stop, self._api.midi_reset):
                        try:
                            function(self._handle)
                        except Exception as error:
                            errors.append(str(error))
                    try:
                        self._api.midi_close(self._handle)
                    except Exception as error:
                        errors.append(str(error))
                        _retained_resources.append((self._api, self._handle, self._callback))
                self._handle = None
            self._callback = None
        if errors:
            raise DeviceError('; '.join(errors))


class _AudioBuffer:
    def __init__(self, frames, index):
        self.storage = (ct.c_int16*(frames*2))()
        self.samples = np.ctypeslib.as_array(self.storage).reshape(frames, 2)
        self.header = WAVEHDR(lpData=ct.addressof(self.storage), dwBufferLength=frames*4, dwUser=index)
        self.prepared = False
        self.submitted = False


class StreamingOutput:
    """Explicitly started, 48 kHz stereo PCM16 stream with reusable native buffers.

The renderer runs on a single worker, not a driver callback. on_error runs on
that worker and should enqueue a UI notification rather than touching Tk.
"""
    def __init__(self, render, device_id=-1, block_frames=1024, buffers=4, on_error=None, *, api=None):
        if not callable(render):
            raise TypeError('Audio renderer must be callable.')
        if type(device_id) is not int or device_id < -1:
            raise ValueError('Invalid audio output device.')
        if type(block_frames) is not int or not 64 <= block_frames <= 2048:
            raise ValueError('Audio blocks must contain 64–2048 complete frames.')
        if type(buffers) is not int or not 2 <= buffers <= 8:
            raise ValueError('Use 2–8 reusable audio buffers.')
        self.render, self.device_id, self.block_frames = render, device_id, block_frames
        self.buffer_count, self.on_error, self._api = buffers, on_error, api
        self._handle, self._event, self._thread = None, None, None
        self._buffers = []
        self._stop, self._ready = threading.Event(), threading.Event()
        self._error = None
        self._running = False
        self._queued = deque()
        self._stats_lock = threading.Lock()
        self._reset_stats()

    def _reset_stats(self):
        with self._stats_lock:
            self._stats = dict(rendered_blocks=0, render_max_ms=0.0, render_overruns=0,
                               queue_starvations=0, input_peak_dbfs=-240.0, peak_guard_samples=0)

    @property
    def running(self):
        return self._running and not self._stop.is_set()

    @property
    def buffer_latency_ms(self):
        return self.block_frames*self.buffer_count/SR*1000

    @property
    def diagnostics(self):
        """Thread-safe session evidence; empty-queue counts are possible gaps.

        WinMM cannot measure the physical output's gap duration here. A starvation
        means every queued header had completed before its replacement was ready.
        """
        with self._stats_lock:
            result = dict(self._stats)
        return dict(result, sample_rate=SR, channels=2, pcm_bits=16,
                    block_frames=self.block_frames, buffers=self.buffer_count,
                    buffer_latency_ms=self.buffer_latency_ms, last_error=self._error)

    def start(self):
        if self.running:
            return
        if self._thread and self._thread.is_alive():
            raise DeviceError('The previous audio worker is still closing.')
        self._stop.clear()
        self._ready.clear()
        self._error = None
        self._reset_stats()
        self._thread = threading.Thread(target=self._run, name='mes-audio-stream', daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout=2):
            self._stop.set()
            raise DeviceError('Audio device startup timed out; no further buffers will be submitted.')
        if self._error:
            raise DeviceError(self._error)

    def _fill(self, buffer):
        began = time.perf_counter()
        audio = np.asarray(self.render(self.block_frames))
        if audio.shape != (self.block_frames, 2) or not np.isfinite(audio).all():
            raise DeviceError('Live renderer returned invalid stereo sample frames.')
        absolute = np.abs(audio)
        peak = float(np.max(absolute))
        clipped = int(np.count_nonzero(absolute > PEAK_CEILING))
        # Reuse native storage; keep the conservative limit even for a faulty renderer.
        scaled = np.rint(np.clip(audio, -PEAK_CEILING, PEAK_CEILING)*32767)
        buffer.samples[:] = scaled.astype(np.int16)
        elapsed = (time.perf_counter()-began)*1000
        with self._stats_lock:
            self._stats['rendered_blocks'] += 1
            self._stats['render_max_ms'] = max(self._stats['render_max_ms'], elapsed)
            self._stats['render_overruns'] += elapsed > self.block_frames/SR*1000
            self._stats['input_peak_dbfs'] = max(self._stats['input_peak_dbfs'], 20*float(np.log10(max(peak, 1e-12))))
            self._stats['peak_guard_samples'] += clipped

    def _completed(self):
        """Reclaim returned headers in submission order, not their storage index."""
        completed = []
        while self._queued and self._queued[0].header.dwFlags & WHDR_DONE:
            completed.append(self._queued.popleft())
        return completed

    def _refill(self, available, *, priming=False):
        available = deque(available)
        paused = priming
        if priming or not self._queued:
            self._api.wave_pause(self._handle)
            paused = True
            if not priming:
                with self._stats_lock:
                    self._stats['queue_starvations'] += 1
        while available and not self._stop.is_set():
            buffer = available.popleft()
            if buffer.submitted and not buffer.header.dwFlags & WHDR_DONE:
                raise DeviceError('Audio buffer is still owned by the driver.')
            self._fill(buffer)
            if self._stop.is_set():
                break
            if not paused:
                # Rendering itself can consume the remaining queued time. If it
                # did, refill the full ring while paused instead of repeatedly
                # starting a single buffer that will run dry again.
                available.extend(self._completed())
                if not self._queued:
                    with self._stats_lock:
                        self._stats['queue_starvations'] += 1
                    self._api.wave_pause(self._handle)
                    paused = True
            self._api.wave_write(self._handle, buffer.header)
            buffer.submitted = True
            self._queued.append(buffer)
        if paused and not self._stop.is_set():
            self._api.wave_restart(self._handle)

    def _run(self):
        try:
            self._api = self._api if self._api is not None else _NativeAPI()
            self._event = self._api.event_create()
            format = WAVEFORMATEX(1, 2, SR, SR*4, 4, 16, 0)
            self._handle = self._api.wave_open(self.device_id, format, self._event)
            self._buffers = [_AudioBuffer(self.block_frames, index) for index in range(self.buffer_count)]
            for buffer in self._buffers:
                self._api.wave_prepare(self._handle, buffer.header)
                buffer.prepared = True
            self._queued.clear()
            # waveOutWrite otherwise starts the first buffer immediately, while
            # the rest of the ring is still being rendered. Start only once full.
            self._api.event_reset(self._event)
            self._refill(self._buffers, priming=True)
            self._running = True
            self._ready.set()
            last_completion = time.monotonic()
            while not self._stop.is_set():
                # Reset before checking flags, so a completion during the scan is not lost.
                self._api.event_reset(self._event)
                completed = self._completed()
                if completed:
                    self._refill(completed)
                    last_completion = time.monotonic()
                if time.monotonic()-last_completion > 2:
                    raise DeviceError('Audio output stopped returning buffers. Reconnect the device to resume.')
                # Native event wait gives the CPU back; timeout also handles disconnects.
                self._api.event_wait(self._event, 100)
        except Exception as error:
            self._error = str(error)
        finally:
            self._running = False
            self._stop.set()
            cleanup_error = self._cleanup()
            if cleanup_error:
                self._error = f'{self._error + "; " if self._error else ""}{cleanup_error}'
            self._ready.set()
            if self._error:
                _notify(self.on_error, self._error)

    def _cleanup(self):
        errors = []
        close_succeeded = self._handle is None
        if self._handle is not None:
            try:
                self._api.wave_reset(self._handle)
            except Exception as error:
                errors.append(str(error))
            for buffer in self._buffers:
                if buffer.prepared:
                    try:
                        self._api.wave_unprepare(self._handle, buffer.header)
                        buffer.prepared = False
                    except Exception as error:
                        errors.append(str(error))
            try:
                self._api.wave_close(self._handle)
                close_succeeded = True
            except Exception as error:
                errors.append(str(error))
        if not close_succeeded or any(buffer.prepared for buffer in self._buffers):
            _retained_resources.append((self._api, self._handle, self._event, self._buffers))
        elif self._event is not None:
            try:
                self._api.event_close(self._event)
            except Exception as error:
                errors.append(str(error))
        self._handle, self._event, self._buffers = None, None, []
        self._queued.clear()
        return '; '.join(errors)

    def close(self):
        self._stop.set()
        event = self._event
        if event is not None:
            try:
                self._api.event_set(event)
            except Exception:
                pass  # A concurrent worker cleanup may already have closed it.
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=2)
            if self._thread.is_alive():
                raise DeviceError('Audio worker did not finish closing; its buffers remain retained.')
