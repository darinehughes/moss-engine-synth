"""Native I/O tests use fake drivers only. No enumeration, sound, or device open."""
import ctypes as ct
import threading
import time
import unittest
from unittest.mock import patch
import numpy as np
from synth_workshop import windows_io as io


def wait_for(predicate, seconds=1):
    deadline = time.monotonic()+seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        threading.Event().wait(.005)
    return bool(predicate())


class FakeAPI:
    def __init__(self):
        self.calls = []
        self.callback = None
        self.event = threading.Event()
        self.headers = []
        self.writes = []
        self.fail_prepare = None
        self.fail_write = False
        self.fail_close = False
        self.fail_midi_start = False

    def midi_devices(self):
        self.calls.append('list_midi')
        return [io.Device(0, 'Test MIDI')]

    def audio_devices(self):
        self.calls.append('list_audio')
        return [io.Device(-1, 'Windows default output'), io.Device(0, 'Test Audio')]

    def midi_open(self, device, callback):
        self.calls.append(('midi_open', device))
        self.callback = callback
        return 17

    def midi_start(self, handle):
        self.calls.append('midi_start')
        if self.fail_midi_start:
            raise io.DeviceError('MIDI start failed')

    def midi_stop(self, handle):
        self.calls.append('midi_stop')

    def midi_reset(self, handle):
        self.calls.append('midi_reset')

    def midi_close(self, handle):
        self.calls.append('midi_close')
        if self.callback is not None:
            self.callback(handle, io.MIM_CLOSE, 0, 0, 0)

    def event_create(self):
        self.calls.append('event_create')
        return self.event

    def event_set(self, event):
        event.set()

    def event_reset(self, event):
        event.clear()

    def event_wait(self, event, timeout_ms):
        return event.wait(timeout_ms/1000)

    def event_close(self, event):
        self.calls.append('event_close')

    def wave_open(self, device, format, event):
        self.calls.append(('wave_open', device))
        self.format = format
        return 23

    def wave_prepare(self, handle, header):
        if self.fail_prepare == len(self.headers):
            raise io.DeviceError('Prepare failed')
        self.calls.append('prepare')
        header.dwFlags = 2
        self.headers.append(header)

    def wave_write(self, handle, header):
        if self.fail_write:
            raise io.DeviceError('Write failed')
        self.calls.append('write')
        header.dwFlags = (header.dwFlags | 16) & ~io.WHDR_DONE
        self.writes.append((header.dwUser, ct.string_at(header.lpData, header.dwBufferLength)))

    def complete(self, index):
        self.headers[index].dwFlags = (self.headers[index].dwFlags | io.WHDR_DONE) & ~16
        self.event.set()

    def wave_reset(self, handle):
        self.calls.append('wave_reset')
        for header in self.headers:
            header.dwFlags = (header.dwFlags | io.WHDR_DONE) & ~16

    def wave_unprepare(self, handle, header):
        self.calls.append('unprepare')
        if header.dwFlags & 16:
            raise io.DeviceError('Still playing')
        header.dwFlags &= ~2

    def wave_close(self, handle):
        self.calls.append('wave_close')
        if self.fail_close:
            raise io.DeviceError('Driver refused to close')


class LayoutTests(unittest.TestCase):
    def test_windows_structures_use_fixed_width_and_pointer_size(self):
        self.assertEqual(ct.sizeof(io.WAVEFORMATEX), 18)
        self.assertEqual(ct.sizeof(io.MIDIINCAPSW), 76)
        self.assertEqual(ct.sizeof(io.WAVEOUTCAPSW), 84)
        self.assertEqual(ct.sizeof(io.WAVEHDR), 48 if ct.sizeof(ct.c_void_p) == 8 else 32)
        self.assertEqual(io.WAVEHDR.dwUser.offset, 16 if ct.sizeof(ct.c_void_p) == 8 else 12)
        self.assertEqual(ct.sizeof(io.DWORD_PTR), ct.sizeof(ct.c_void_p))

    def test_native_bindings_keep_pointer_width_without_calling_driver(self):
        class Function:
            def __call__(self, *args):
                raise AssertionError('Binding declarations must not call a device API')
        class DLL:
            def __init__(self):
                self.functions = {}
            def __getattr__(self, name):
                return self.functions.setdefault(name, Function())
        winmm, kernel = DLL(), DLL()
        with patch.object(io.os, 'name', 'nt'), patch.object(io.ct, 'WinDLL', side_effect=[winmm, kernel], create=True):
            io._NativeAPI()
        self.assertEqual(winmm.midiInOpen.argtypes[2:4], [io.DWORD_PTR, io.DWORD_PTR])
        self.assertEqual(winmm.waveOutOpen.argtypes[3:5], [io.DWORD_PTR, io.DWORD_PTR])
        self.assertEqual(kernel.CreateEventW.restype, io.HANDLE)
        self.assertEqual(kernel.WaitForSingleObject.argtypes, [io.HANDLE, io.DWORD])

    def test_construction_and_explicit_enumeration_are_separate(self):
        api = FakeAPI()
        with patch.object(io, '_NativeAPI', side_effect=AssertionError('Hardware must stay untouched')):
            midi = io.MidiInput(0, lambda packet: None)
            audio = io.StreamingOutput(lambda n: np.zeros((n, 2), np.float32))
            midi.close()
            audio.close()
        self.assertFalse(midi.running)
        self.assertFalse(audio.running)
        self.assertEqual(io.list_midi_inputs(api=api), [io.Device(0, 'Test MIDI')])
        self.assertEqual(io.list_audio_outputs(api=api)[0].id, -1)
        self.assertEqual(api.calls, ['list_midi', 'list_audio'])

    def test_invalid_parameters_fail_without_loading_api(self):
        with patch.object(io, '_NativeAPI', side_effect=AssertionError('No native calls')):
            for device in (-2, True, '0'):
                with self.assertRaises(ValueError):
                    io.StreamingOutput(lambda n: None, device_id=device)
            for frames in (0, 63, 2049, True):
                with self.assertRaises(ValueError):
                    io.StreamingOutput(lambda n: None, block_frames=frames)
            for buffers in (1, 9, True):
                with self.assertRaises(ValueError):
                    io.StreamingOutput(lambda n: None, buffers=buffers)
            with self.assertRaises(ValueError):
                io.MidiInput(-1, lambda packet: None)


class MidiTests(unittest.TestCase):
    def test_short_messages_dispatch_off_native_callback_and_close(self):
        api, received, threads = FakeAPI(), [], []
        midi = io.MidiInput(0, lambda packet: (received.append(packet), threads.append(threading.current_thread().name)), api=api)
        midi.start()
        try:
            api.callback(17, io.MIM_DATA, 0, 0x643C90, 0)
            api.callback(17, io.MIM_MOREDATA, 0, 0x0040B0, 0)
            self.assertTrue(wait_for(lambda: len(received) == 2))
            self.assertEqual(received, [0x643C90, 0x0040B0])
            self.assertEqual(set(threads), {'mes-midi-input'})
        finally:
            midi.close()
        api.callback(17, io.MIM_DATA, 0, 0x643C90, 0)
        self.assertEqual(len(received), 2)
        self.assertEqual(api.calls[-3:], ['midi_stop', 'midi_reset', 'midi_close'])
        self.assertFalse(midi.running)

    def test_invalid_input_and_handler_failure_are_reported_and_closed(self):
        for invalid_message in (True, False):
            api, errors = FakeAPI(), []
            def handler(packet):
                raise ValueError('test handler failure')
            midi = io.MidiInput(0, handler, errors.append, api=api)
            midi.start()
            api.callback(17, io.MIM_ERROR if invalid_message else io.MIM_DATA, 0, 0x643C90, 0)
            self.assertTrue(wait_for(lambda: 'midi_close' in api.calls))
            midi.close()
            self.assertTrue(errors)
            self.assertFalse(midi.running)

    def test_partial_midi_start_failure_releases_handle(self):
        api = FakeAPI()
        api.fail_midi_start = True
        midi = io.MidiInput(0, lambda packet: None, api=api)
        with self.assertRaisesRegex(io.DeviceError, 'MIDI start failed'):
            midi.start()
        self.assertEqual(api.calls[-3:], ['midi_stop', 'midi_reset', 'midi_close'])
        self.assertIsNone(midi._callback)

    def test_unexpected_close_reports_disconnect_and_does_not_reuse_invalid_handle(self):
        api, errors, received = FakeAPI(), [], []
        midi = io.MidiInput(0, received.append, errors.append, api=api)
        retained = len(io._retained_resources)
        midi.start()
        api.callback(17, io.MIM_CLOSE, 0, 0, 0)
        self.assertTrue(wait_for(lambda: midi._handle is None))
        api.callback(17, io.MIM_DATA, 0, 0x643C90, 0)
        midi.close()
        self.assertFalse(midi.running)
        self.assertEqual(received, [])
        self.assertEqual(len(errors), 1)
        self.assertIn('closed unexpectedly', errors[0])
        self.assertNotIn('midi_stop', api.calls)
        self.assertNotIn('midi_reset', api.calls)
        self.assertNotIn('midi_close', api.calls)
        self.assertEqual(len(io._retained_resources), retained+1)
        io._retained_resources.pop()  # The fake callback has fully returned.

    def test_expected_close_notification_is_not_a_disconnect_error(self):
        api, errors = FakeAPI(), []
        midi = io.MidiInput(0, lambda packet: None, errors.append, api=api)
        midi.start()
        midi.close()  # FakeAPI emits MIM_CLOSE during normal midi_close.
        self.assertEqual(errors, [])
        self.assertFalse(midi._driver_closed)
        self.assertIsNone(midi._handle)

    def test_bounded_queue_overflow_marks_failure_without_native_calls(self):
        api = FakeAPI()
        midi = io.MidiInput(0, lambda packet: None, api=api)
        midi._accepting = True
        for _ in range(1025):
            midi._receive(0, io.MIM_DATA, 0, 0x643C90, 0)
        self.assertEqual(midi._queue.qsize(), 1024)
        self.assertFalse(midi.running)
        self.assertIn('overflowed', midi._fault)
        self.assertEqual(api.calls, [])


class StreamingTests(unittest.TestCase):
    def test_stream_frames_reuse_pcm_clamp_and_orderly_shutdown(self):
        api, calls = FakeAPI(), []
        def render(frames):
            calls.append((frames, threading.current_thread().name))
            return np.column_stack((np.ones(frames), -np.ones(frames))).astype(np.float32)
        output = io.StreamingOutput(render, block_frames=128, buffers=3, api=api)
        output.start()
        try:
            self.assertTrue(wait_for(lambda: len(api.writes) == 3))
            self.assertEqual((api.format.nSamplesPerSec, api.format.nChannels, api.format.nBlockAlign,
                              api.format.wBitsPerSample), (48000, 2, 4, 16))
            self.assertTrue(all(len(data) == 128*4 for _, data in api.writes))
            pcm = np.frombuffer(api.writes[0][1], dtype='<i2').reshape(-1, 2)
            limit = round(io.PEAK_CEILING*32767)
            self.assertTrue(np.all(pcm[:, 0] == limit))
            self.assertTrue(np.all(pcm[:, 1] == -limit))
            addresses = [h.lpData for h in api.headers]
            api.complete(0)
            self.assertTrue(wait_for(lambda: len(api.writes) == 4))
            self.assertEqual([h.lpData for h in api.headers], addresses)
            self.assertEqual(api.writes[-1][0], 0)
            self.assertEqual(set(name for _, name in calls), {'mes-audio-stream'})
        finally:
            output.close()
        self.assertFalse(output.running)
        self.assertEqual(api.calls[-6:], ['wave_reset', 'unprepare', 'unprepare', 'unprepare', 'wave_close', 'event_close'])

    def test_initial_silence_stays_silent(self):
        api = FakeAPI()
        output = io.StreamingOutput(lambda frames: np.zeros((frames, 2), np.float32), api=api)
        output.start()
        output.close()
        self.assertTrue(api.writes)
        self.assertTrue(all(not any(payload) for _, payload in api.writes))

    def test_invalid_render_never_reaches_device(self):
        for result in (np.full((128, 2), np.nan), np.zeros((128, 1))):
            api, errors = FakeAPI(), []
            output = io.StreamingOutput(lambda n: result, block_frames=128, on_error=errors.append, api=api)
            with self.assertRaisesRegex(io.DeviceError, 'invalid stereo'):
                output.start()
            output.close()
            self.assertEqual(api.writes, [])
            self.assertIn('wave_close', api.calls)
            self.assertTrue(errors)

    def test_partial_prepare_and_write_failures_clean_up(self):
        for fail in ('prepare', 'write'):
            api = FakeAPI()
            if fail == 'prepare':
                api.fail_prepare = 1
            else:
                api.fail_write = True
            output = io.StreamingOutput(lambda n: np.zeros((n, 2), np.float32), api=api)
            with self.assertRaises(io.DeviceError):
                output.start()
            output.close()
            self.assertIn('wave_reset', api.calls)
            self.assertIn('wave_close', api.calls)
            self.assertIn('event_close', api.calls)
            self.assertEqual(api.calls.count('prepare'), api.calls.count('unprepare'))

    def test_driver_close_failure_retains_native_memory_and_reports(self):
        api, errors = FakeAPI(), []
        api.fail_close = True
        output = io.StreamingOutput(lambda n: np.zeros((n, 2), np.float32), api=api, on_error=errors.append)
        before = len(io._retained_resources)
        output.start()
        output.close()
        self.assertEqual(len(io._retained_resources), before+1)
        self.assertNotIn('event_close', api.calls)
        self.assertIn('refused', errors[0])
        io._retained_resources.pop()  # Fake driver only: it has no native ownership.


if __name__ == '__main__':
    unittest.main(verbosity=2)
