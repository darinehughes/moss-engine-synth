"""No DLL loading, audio enumeration, real COM objects, windows or playback."""
import ctypes as ct
from queue import Empty, Queue
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np
from synth_workshop import wasapi_io as io


class FakeSession:
    def __init__(self, capacity=480):
        self.capacity = capacity
        self.queued = 0
        self.owned = None
        self.calls = []
        self.packets = []
        self.events = Queue()
        self.condition = threading.Condition()
        self.closed = threading.Event()
        self.bad_pointer = False
        self.padding_override = None
        self.start_error = self.stop_error = self.close_error = None

    def record(self, name, *args):
        self.calls.append((name, threading.get_ident(), *args))

    def list_outputs(self):
        self.record('list_outputs')
        return [io.Device('endpoint-1', 'Fake stereo output')]

    def open(self, device_id):
        self.record('open', device_id)
        return io.StreamInfo(self.capacity, 12.5)

    def padding(self):
        self.record('padding')
        with self.condition:
            return self.queued if self.padding_override is None else self.padding_override

    def get_buffer(self, frames):
        self.record('get_buffer', frames)
        with self.condition:
            assert self.owned is None, 'Buffer acquired twice'
            assert 0 < frames <= self.capacity - self.queued, 'Writing frames still owned by the engine'
            storage = (ct.c_ubyte * (frames * 8 + 16))(*([0xD3] * (frames * 8 + 16)))
            self.owned = (frames, storage)
            return None if self.bad_pointer else ct.addressof(storage)

    def release_buffer(self, frames, silent=False):
        self.record('release_buffer', frames, silent)
        with self.condition:
            assert self.owned is not None and self.owned[0] == frames
            storage = self.owned[1]
            assert bytes(storage)[frames * 8:] == bytes([0xD3] * 16), 'Incomplete frame or copy overrun'
            audio = np.frombuffer(bytes(storage)[:frames * 8], dtype='<f4').reshape(frames, 2).copy()
            self.packets.append((frames, silent, audio))
            self.queued += frames
            self.owned = None
            self.condition.notify_all()

    def start(self):
        self.record('start')
        assert self.queued == self.capacity, 'Started before initial buffer was full'
        if self.start_error:
            raise RuntimeError(self.start_error)

    def stop(self):
        self.record('stop')
        if self.stop_error:
            raise RuntimeError(self.stop_error)

    def wait(self, milliseconds):
        self.record('wait', milliseconds)
        try:
            return self.events.get(timeout=milliseconds / 1000)
        except Empty:
            return False

    def wake(self):
        self.record('wake')
        self.events.put(True)

    def close(self):
        self.record('close')
        self.closed.set()
        if self.close_error:
            raise RuntimeError(self.close_error)

    def consume(self, frames):
        with self.condition:
            assert 0 <= frames <= self.queued
            self.queued -= frames
        self.events.put(True)

    def await_packets(self, count):
        with self.condition:
            assert self.condition.wait_for(lambda: len(self.packets) >= count, timeout=1), 'Worker did not fill'


class WasapiTests(unittest.TestCase):
    @staticmethod
    def silence(frames):
        return np.zeros((frames, 2), np.float32)

    def test_constructor_and_diagnostics_never_construct_native_api(self):
        with patch.object(io, '_NativeAPI', side_effect=AssertionError('No native API allowed')):
            output = io.StreamingOutput(self.silence)
            self.assertFalse(output.running)
            self.assertEqual(output.diagnostics['buffer_frames'], 0)
            output.close()
        fake = FakeSession()
        output = io.StreamingOutput(self.silence, api=fake)
        self.assertEqual(fake.calls, [])
        output.close()
        self.assertEqual(fake.calls, [])

    def test_invalid_constructor_arguments_fail_without_native_api(self):
        with patch.object(io, '_NativeAPI', side_effect=AssertionError('No native API allowed')):
            with self.assertRaises(TypeError):
                io.StreamingOutput(None)
            for device_id in (-1, 3, '', ' '):
                with self.assertRaises(ValueError):
                    io.StreamingOutput(self.silence, device_id=device_id)
    def test_explicit_refresh_returns_default_and_endpoint_ids(self):
        fake = FakeSession()
        self.assertEqual(io.list_audio_outputs(api=fake), [io.Device(None, 'Windows default output'),
                                                         io.Device('endpoint-1', 'Fake stereo output')])
        self.assertEqual([call[0] for call in fake.calls], ['list_outputs'])

    def test_prefill_precedes_start_and_only_free_frames_are_rendered(self):
        fake, requests = FakeSession(), []
        output = io.StreamingOutput(lambda frames: requests.append(frames) or self.silence(frames),
                                    device_id='endpoint-1', api=fake)
        try:
            output.start()
            self.assertTrue(output.running)
            names = [call[0] for call in fake.calls]
            self.assertLess(names.index('release_buffer'), names.index('start'))
            self.assertEqual(fake.calls[0][2], 'endpoint-1')
            fake.consume(127)
            fake.await_packets(2)
            fake.consume(353)
            fake.await_packets(3)
            self.assertEqual(requests, [480, 127, 353])
            # A spurious/coalesced signal with no free frames never calls render.
            fake.events.put(True)
        finally:
            output.close()
        self.assertEqual(requests, [480, 127, 353])
        self.assertEqual([call[0] for call in fake.calls if call[0] in ('stop', 'close')], ['stop', 'close'])
        worker_ids = {call[1] for call in fake.calls if call[0] != 'wake'}
        self.assertEqual(len(worker_ids), 1)
        self.assertNotIn(threading.get_ident(), worker_ids)
        self.assertFalse(output.running)
        self.assertIsNone(fake.owned)

    def test_frame_alignment_stereo_float_and_peak_guard(self):
        fake = FakeSession(capacity=7)
        values = np.array([[.2, -.1], [1., -1.], [.3, -.4], [0., 0.], [.7, -.9], [.1, .2], [-.3, -.2]])
        output = io.StreamingOutput(lambda frames: values, api=fake)
        try:
            output.start()
        finally:
            output.close()
        frames, silent, actual = fake.packets[0]
        self.assertEqual(frames, 7)
        self.assertFalse(silent)
        np.testing.assert_array_equal(actual, np.clip(values, -io.PEAK_CEILING, io.PEAK_CEILING).astype('<f4'))
        stats = output.diagnostics
        self.assertEqual(stats['pcm_bits'], 32)
        self.assertEqual(stats['sample_format'], 'float32')
        self.assertEqual(stats['sample_rate'], 48000)
        self.assertEqual(stats['channels'], 2)
        self.assertEqual(stats['peak_guard_samples'], 4)
        self.assertEqual(stats['buffer_frames'], 7)
        self.assertAlmostEqual(stats['buffer_latency_ms'], 7 / 48)
        self.assertEqual(stats['stream_latency_ms'], 12.5)
        self.assertEqual(stats['input_peak_dbfs'], 0.)

    def test_large_shared_buffer_uses_bounded_complete_chunks(self):
        fake = FakeSession(capacity=9001)
        output = io.StreamingOutput(self.silence, api=fake)
        try:
            output.start()
        finally:
            output.close()
        self.assertEqual([p[0] for p in fake.packets], [4096, 4096, 809])

    def test_renderer_runs_before_acquiring_native_buffer(self):
        fake = FakeSession()
        def render(frames):
            self.assertIsNone(fake.owned)
            fake.record('render', frames)
            return self.silence(frames)
        output = io.StreamingOutput(render, api=fake)
        try:
            output.start()
        finally:
            output.close()
        names = [call[0] for call in fake.calls]
        self.assertLess(names.index('render'), names.index('get_buffer'))

    def test_renderer_errors_stop_then_close_and_dispatch_error(self):
        for bad in (np.full((480, 2), np.nan, np.float32), np.zeros((480, 1), np.float32),
                    np.zeros((480, 2), np.int32)):
            with self.subTest(shape=bad.shape, dtype=bad.dtype):
                fake, errors, calls = FakeSession(), [], [0]
                def render(frames):
                    calls[0] += 1
                    return self.silence(frames) if calls[0] == 1 else bad
                output = io.StreamingOutput(render, api=fake, on_error=errors.append)
                output.start()
                fake.consume(480)
                self.assertTrue(fake.closed.wait(1))
                output.close()
                self.assertFalse(output.running)
                self.assertEqual([c[0] for c in fake.calls if c[0] in ('stop', 'close')], ['stop', 'close'])
                self.assertEqual(len(fake.packets), 1)
                self.assertIn('invalid stereo', errors[0])

    def test_empty_pointer_releases_silence_and_closes_before_start(self):
        fake = FakeSession()
        fake.bad_pointer = True
        output = io.StreamingOutput(self.silence, api=fake)
        with self.assertRaisesRegex(io.DeviceError, 'empty buffer pointer'):
            output.start()
        output.close()
        self.assertTrue(fake.closed.is_set())
        self.assertTrue(fake.packets[0][1])
        self.assertNotIn('start', [c[0] for c in fake.calls])
        self.assertIsNone(fake.owned)

    def test_bad_padding_fails_without_acquiring_buffer(self):
        fake = FakeSession()
        fake.padding_override = fake.capacity + 1
        output = io.StreamingOutput(self.silence, api=fake)
        with self.assertRaisesRegex(io.DeviceError, 'padding'):
            output.start()
        output.close()
        self.assertNotIn('get_buffer', [c[0] for c in fake.calls])
        self.assertTrue(fake.closed.is_set())

    def test_failed_start_and_cleanup_errors_are_reported(self):
        fake, errors = FakeSession(), []
        fake.start_error, fake.close_error = 'start failed', 'cleanup failed'
        output = io.StreamingOutput(self.silence, api=fake, on_error=errors.append)
        with self.assertRaisesRegex(io.DeviceError, 'start failed; cleanup failed'):
            output.start()
        output.close()
        self.assertEqual(errors, ['start failed; cleanup failed'])

    def test_stop_failure_still_closes_session(self):
        fake, errors = FakeSession(), []
        fake.stop_error = 'stop failed'
        output = io.StreamingOutput(self.silence, api=fake, on_error=errors.append)
        output.start()
        output.close()
        self.assertTrue(fake.closed.is_set())
        self.assertEqual(errors, ['stop failed'])

    def test_possible_starvation_counter_excludes_initial_prefill(self):
        fake = FakeSession()
        output = io.StreamingOutput(self.silence, api=fake)
        try:
            output.start()
            self.assertEqual(output.diagnostics['queue_starvations'], 0)
            fake.consume(480)
            fake.await_packets(2)
            self.assertEqual(output.diagnostics['queue_starvations'], 1)
        finally:
            output.close()

    def test_close_during_render_never_submits_late_audio(self):
        fake = FakeSession()
        entered, resume = threading.Event(), threading.Event()
        def render(frames):
            if fake.packets:
                entered.set()
                self.assertTrue(resume.wait(1))
            return self.silence(frames)
        output = io.StreamingOutput(render, api=fake)
        output.start()
        fake.consume(480)
        self.assertTrue(entered.wait(1))
        # Signal stop exactly as close does, before allowing a blocked renderer to finish.
        output._stop.set()
        resume.set()
        output.close()
        self.assertEqual(len(fake.packets), 1)


class AbiTests(unittest.TestCase):
    def test_fixed_width_layouts_and_stream_flags(self):
        self.assertEqual(ct.sizeof(io.GUID), 16)
        self.assertEqual(ct.sizeof(io.WAVEFORMATEX), 18)
        self.assertEqual(ct.sizeof(io.HRESULT), 4)
        self.assertEqual(ct.sizeof(io.REFERENCE_TIME), 8)
        self.assertEqual(ct.sizeof(io.PROPERTYKEY), 20)
        self.assertEqual(io.PROPVARIANT.value.offset, 8)
        self.assertEqual(ct.sizeof(io.PROPVARIANT), 24 if ct.sizeof(ct.c_void_p) == 8 else 16)
        self.assertEqual(io.STREAM_FLAGS, 0x88040000)
        self.assertEqual(bytes(io.CLSID_ENUMERATOR).hex(), '9503debc2fe57c468e3dc4579291692e')
        format = io.WAVEFORMATEX(3, 2, 48000, 384000, 8, 32, 0)
        self.assertEqual(format.nBlockAlign, format.nChannels * format.wBitsPerSample // 8)
        self.assertEqual(format.nAvgBytesPerSec, format.nBlockAlign * format.nSamplesPerSec)

    def test_fake_com_vtable_dispatch_preserves_pointer_width_and_release(self):
        # A ctypes-backed, in-process fake vtable; this never calls Windows COM.
        seen = []
        address = 0x123456789ABC if ct.sizeof(ct.c_void_p) == 8 else 0x12345678
        @io._CALL(io.HRESULT, ct.c_void_p, io.UINT32, ct.POINTER(ct.c_void_p))
        def method(this, frames, output):
            seen.append((this, frames))
            output[0] = address
            return 0
        @io._CALL(io.DWORD, ct.c_void_p)
        def release(this):
            seen.append(('release', this))
            return 0
        table = (ct.c_void_p * 4)(None, None, ct.cast(release, ct.c_void_p), ct.cast(method, ct.c_void_p))
        instance = ct.pointer(ct.cast(table, ct.POINTER(ct.c_void_p)))
        instance_address = ct.cast(instance, ct.c_void_p).value
        interface = io._Com(instance_address)
        result = ct.c_void_p()
        interface.call(3, (io.UINT32, ct.POINTER(ct.c_void_p)), 257, ct.byref(result))
        self.assertEqual(result.value, address)
        self.assertEqual(seen[0], (instance_address, 257))
        interface.release()
        interface.release()
        self.assertEqual(seen[1:], [('release', instance_address)])
        with self.assertRaisesRegex(io.DeviceError, 'released'):
            interface.call(3)

    def test_hresult_sign_bit_is_checked_for_unsigned_and_signed_results(self):
        io._check(0, 'success')
        io._check(1, 'already initialized')
        for result in (0x88890004, ct.c_int32(0x88890004).value):
            with self.assertRaisesRegex(io.DeviceError, '0x88890004'):
                io._check(result, 'fake invalidated device')

    def test_native_session_contract_using_fake_com_and_kernel_only(self):
        calls, native_memory = [], []
        def assign(pointer, ctype, value):
            ct.cast(pointer, ct.POINTER(ctype))[0] = value
        class Interface:
            def __init__(self, identifier):
                self.identifier = identifier
            def call(self, index, argtypes=(), *args):
                calls.append((self.identifier, index))
                if self.identifier == 1 and index == 4:
                    self_test.assertEqual(args[:2], (0, 1))  # eRender/eMultimedia.
                    assign(args[2], ct.c_void_p, 2)
                elif self.identifier == 2 and index == 3:
                    self_test.assertEqual(bytes(ct.cast(args[0], ct.POINTER(io.GUID)).contents), bytes(io.IID_AUDIO_CLIENT))
                    assign(args[3], ct.c_void_p, 3)
                elif self.identifier == 3 and index == 3:
                    self_test.assertEqual(args[:4], (0, 0x88040000, 0, 0))
                    format = ct.cast(args[4], ct.POINTER(io.WAVEFORMATEX)).contents
                    self_test.assertEqual((format.wFormatTag, format.nChannels, format.nSamplesPerSec,
                                           format.nAvgBytesPerSec, format.nBlockAlign, format.wBitsPerSample, format.cbSize),
                                          (3, 2, 48000, 384000, 8, 32, 0))
                    self_test.assertIsNone(args[5])
                elif self.identifier == 3 and index == 13:
                    self_test.assertEqual(args, (1234,))
                elif self.identifier == 3 and index == 14:
                    self_test.assertEqual(bytes(ct.cast(args[0], ct.POINTER(io.GUID)).contents), bytes(io.IID_RENDER_CLIENT))
                    assign(args[1], ct.c_void_p, 4)
                elif self.identifier == 3 and index == 4:
                    assign(args[0], io.UINT32, 960)
                elif self.identifier == 3 and index == 5:
                    assign(args[0], io.REFERENCE_TIME, 150000)
                elif self.identifier == 3 and index == 6:
                    assign(args[0], io.UINT32, 480)
                elif self.identifier == 4 and index == 3:
                    memory = (ct.c_float * (args[0] * 2))()
                    native_memory.append(memory)
                    assign(args[1], ct.c_void_p, ct.addressof(memory))
                elif self.identifier == 4 and index == 4:
                    self_test.assertEqual(args, (480, 2))  # Outstanding packet released silently during cleanup.
                elif not (self.identifier == 3 and index in (10, 11)):
                    raise AssertionError(f'Unexpected fake COM method {self.identifier}:{index}')
            def release(self):
                calls.append((self.identifier, 'release'))
        self_test = self
        def create_instance(clsid, outer, context, iid, result):
            self.assertEqual(bytes(ct.cast(clsid, ct.POINTER(io.GUID)).contents), bytes(io.CLSID_ENUMERATOR))
            self.assertEqual(bytes(ct.cast(iid, ct.POINTER(io.GUID)).contents), bytes(io.IID_ENUMERATOR))
            assign(result, ct.c_void_p, 1)
            return 0
        # Bypass _NativeAPI.__init__ entirely: no real DLL is loaded or bound.
        api = object.__new__(io._NativeAPI)
        api.ole = SimpleNamespace(CoInitializeEx=Mock(return_value=1), CoUninitialize=Mock(),
                                  CoCreateInstance=create_instance)
        api.kernel = SimpleNamespace(CreateEventW=Mock(return_value=1234), SetEvent=Mock(),
                                     WaitForSingleObject=Mock(return_value=258), CloseHandle=Mock())
        api._com_initialized = False
        api._enumerator = api._endpoint = api._client = api._render = None
        api._event = None
        api._event_lock = threading.Lock()
        api._started, api._owned_frames = False, 0
        api._avrt = api._mmcss = None
        with patch.object(io, '_Com', Interface), patch.object(io.ct, 'WinDLL', create=True, side_effect=OSError('MMCSS unavailable')):
            info = api.open(None)
            self.assertEqual(info, io.StreamInfo(960, 15.))
            self.assertEqual(api.padding(), 480)
            pointer = api.get_buffer(480)
            self.assertEqual(pointer, ct.addressof(native_memory[0]))
            api.start()
            self.assertFalse(api.wait(100))
            api.wake()
            # Simulate a failure while a packet is owned: native close must release, Stop, then Release interfaces.
            api._avrt = SimpleNamespace(AvRevertMmThreadCharacteristics=Mock())
            api._mmcss = 5678
            api.close()
        self.assertEqual(calls[-6:], [(4, 4), (3, 11), (4, 'release'), (3, 'release'),
                                     (2, 'release'), (1, 'release')])
        api.kernel.CreateEventW.assert_called_once_with(None, False, False, None)
        api.kernel.CloseHandle.assert_called_once_with(1234)
        api.ole.CoInitializeEx.assert_called_once_with(None, 0)
        api.ole.CoUninitialize.assert_called_once_with()
        api._avrt.AvRevertMmThreadCharacteristics.assert_called_once_with(5678)
        self.assertEqual(api._owned_frames, 0)
        self.assertIsNone(api._mmcss)


if __name__ == '__main__':
    unittest.main()
