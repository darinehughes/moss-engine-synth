"""Native I/O tests use fake drivers only. No enumeration, sound, or device open."""
import ctypes as ct
from collections import deque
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

    def wave_pause(self, handle):
        self.calls.append('wave_pause')

    def wave_restart(self, handle):
        self.calls.append('wave_restart')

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


class TimedFakeAPI(FakeAPI):
    """Virtual sample clock consumes owned buffers while rendering/scheduling waits.

No realtime clock, native driver, or sound is involved. Completed notifications
may be coalesced exactly as they can be by a delayed Windows worker.
"""
    def __init__(self, wake_delays=()):
        super().__init__()
        self.clock = 0
        self.paused = False
        self.started = False
        self.queue = deque()
        self.wake_delays = deque(wake_delays)
        self.gap_frames = 0
        self.consumed = []
        self.restart_depths = []

    def advance(self, frames):
        self.clock += frames
        if not self.started or self.paused:
            return
        while frames:
            if not self.queue:
                self.gap_frames += frames
                return
            item = self.queue[0]
            taken = min(frames, item[1])
            item[1] -= taken
            frames -= taken
            if item[1] == 0:
                header, _, snapshot = self.queue.popleft()
                if ct.string_at(header.lpData, header.dwBufferLength) != snapshot:
                    raise AssertionError('A buffer changed while the driver owned it')
                self.consumed.append(snapshot)
                header.dwFlags = (header.dwFlags | io.WHDR_DONE) & ~16
                self.event.set()

    def wave_write(self, handle, header):
        if any(item[0] is header for item in self.queue):
            raise AssertionError('Driver-owned buffer was submitted again')
        super().wave_write(handle, header)
        self.queue.append([header, header.dwBufferLength//4, self.writes[-1][1]])
        self.started = True

    def wave_pause(self, handle):
        super().wave_pause(handle)
        self.paused = True

    def wave_restart(self, handle):
        super().wave_restart(handle)
        self.restart_depths.append(len(self.queue))
        self.paused = False

    def event_wait(self, event, timeout_ms):
        if self.wake_delays:
            self.advance(self.wake_delays.popleft())
            return event.is_set()
        return super().event_wait(event, timeout_ms)

    def wave_reset(self, handle):
        super().wave_reset(handle)
        self.queue.clear()


class NoteLatencyFakeAPI(TimedFakeAPI):
    """Measure queue-only first-sample latency with ideal completion notifications.

The note arrives after the initial silent ring is primed. This deliberately
excludes USB/MIDI transport, OS mixing, driver latency, and instrument attack;
none can be measured without the owner's actual hardware.
"""
    def __init__(self, block_frames, buffers, arrival_phase, on_note):
        super().__init__()
        self.block_frames, self.buffers = block_frames, buffers
        self.arrival_phase, self.on_note = arrival_phase, on_note
        self.note_frame = self.first_sound_frame = None
        self.waits = 0

    def advance(self, frames):
        if self.started and not self.paused and self.first_sound_frame is None:
            elapsed = 0
            for header, remaining, snapshot in self.queue:
                count = min(frames-elapsed, remaining)
                if count <= 0:
                    break
                pcm = np.frombuffer(snapshot, dtype='<i2').reshape(-1, 2)
                offset = len(pcm)-remaining
                nonzero = np.flatnonzero(np.any(pcm[offset:offset+count] != 0, axis=1))
                if len(nonzero):
                    self.first_sound_frame = self.clock+elapsed+int(nonzero[0])
                    break
                elapsed += count
        super().advance(frames)

    def event_wait(self, event, timeout_ms):
        if self.waits == 0:
            self.advance(self.arrival_phase)
            self.note_frame = self.clock
            self.on_note()
            self.advance(self.block_frames-self.arrival_phase)
        elif self.waits <= self.buffers:
            self.advance(self.block_frames)
        else:
            return super().event_wait(event, timeout_ms)
        self.waits += 1
        return event.is_set()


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
    def test_note_on_first_sample_latency_matches_each_profile_queue_bound(self):
        profiles = ((256, 3), (512, 3), (1024, 4), (2048, 4))
        for block_frames, buffers in profiles:
            for phase in (0, block_frames//2, block_frames-1):
                with self.subTest(block_frames=block_frames, buffers=buffers, arrival_phase=phase):
                    pending_note = threading.Event()
                    api = NoteLatencyFakeAPI(block_frames, buffers, phase, pending_note.set)
                    def render(frames):
                        # An instantaneous test voice isolates queue latency. Its
                        # state changes only at a render boundary, like MIDI commands.
                        return np.full((frames, 2), .125 if pending_note.is_set() else 0, np.float32)
                    errors = []
                    output = io.StreamingOutput(render, block_frames=block_frames, buffers=buffers,
                                                on_error=errors.append, api=api)
                    output.start()
                    try:
                        self.assertTrue(wait_for(lambda: api.first_sound_frame is not None))
                        latency = api.first_sound_frame-api.note_frame
                        self.assertEqual(latency, block_frames*buffers-phase)
                        self.assertGreaterEqual(latency, block_frames*(buffers-1)+1)
                        self.assertLessEqual(latency, block_frames*buffers)
                        self.assertEqual(api.restart_depths, [buffers])
                        self.assertEqual(api.gap_frames, 0)
                        self.assertEqual(output.diagnostics['queue_starvations'], 0)
                        self.assertEqual(output.diagnostics['peak_guard_samples'], 0)
                    finally:
                        output.close()
                    self.assertEqual(errors, [])

    def test_start_primes_full_queue_before_playback(self):
        api = TimedFakeAPI()
        def render(frames):
            api.advance(768)  # Cold render takes 16 ms, longer than one 512-frame buffer.
            return np.zeros((frames, 2), np.float32)
        output = io.StreamingOutput(render, block_frames=512, buffers=3, api=api)
        output.start()
        output.close()
        self.assertEqual(api.gap_frames, 0, 'The device ran dry while initial buffers were being rendered')
        self.assertEqual(api.restart_depths[0], 3)

    def test_scheduled_driver_delay_distinguishes_32ms_and_stable_buffering(self):
        results = []
        for frames, buffers in ((512, 3), (1024, 4)):
            api = TimedFakeAPI(wake_delays=[2400])  # A 50 ms scheduler stall.
            def render(count):
                api.advance(40)  # Under 1 ms processing; starvation is scheduling, not volume.
                return np.zeros((count, 2), np.float32)
            output = io.StreamingOutput(render, block_frames=frames, buffers=buffers, api=api)
            output.start()
            try:
                self.assertTrue(wait_for(lambda: len(api.writes) >= 6))
                results.append((api.gap_frames, output.diagnostics))
            finally:
                output.close()
        self.assertGreater(results[0][0], 0)
        self.assertGreater(results[0][1]['queue_starvations'], 0)
        self.assertEqual(results[0][1]['peak_guard_samples'], 0)
        self.assertEqual(results[1][0], 0)
        self.assertEqual(results[1][1]['queue_starvations'], 0)

    def test_coalesced_completions_preserve_fifo_data_and_driver_ownership(self):
        api = TimedFakeAPI(wake_delays=[1400, 1400, 1400])
        counter = 0
        def render(frames):
            nonlocal counter
            counter += 1
            api.advance(40)
            return np.full((frames, 2), counter/10000, np.float32)
        errors = []
        output = io.StreamingOutput(render, block_frames=512, buffers=3, api=api, on_error=errors.append)
        output.start()
        try:
            self.assertTrue(wait_for(lambda: len(api.writes) >= 10))
            self.assertEqual(api.consumed, [payload for _, payload in api.writes[:len(api.consumed)]])
            self.assertTrue(all(depth == 3 for depth in api.restart_depths))
            self.assertGreater(output.diagnostics['queue_starvations'], 0)
        finally:
            output.close()
        self.assertEqual(errors, [])

    def test_diagnostics_record_render_budget_peak_and_guard_separately(self):
        api = TimedFakeAPI()
        def render(frames):
            api.advance(768)
            return np.ones((frames, 2), np.float32)
        output = io.StreamingOutput(render, block_frames=512, buffers=3, api=api)
        with patch.object(io.time, 'perf_counter', side_effect=lambda: api.clock/io.SR):
            output.start()
            output.close()
        diagnostics = output.diagnostics
        self.assertEqual(diagnostics['rendered_blocks'], 3)
        self.assertAlmostEqual(diagnostics['render_max_ms'], 16.0)
        self.assertEqual(diagnostics['render_overruns'], 3)
        self.assertEqual(diagnostics['peak_guard_samples'], 3*512*2)
        self.assertEqual(diagnostics['input_peak_dbfs'], 0)
        self.assertEqual(diagnostics['queue_starvations'], 0)
        self.assertEqual(diagnostics['buffer_latency_ms'], 32)
        self.assertIsNone(diagnostics['last_error'])

    def test_default_stream_uses_stable_headroom(self):
        output = io.StreamingOutput(lambda frames: np.zeros((frames, 2), np.float32))
        self.assertEqual((output.block_frames, output.buffer_count), (1024, 4))
        self.assertAlmostEqual(output.buffer_latency_ms, 85.333333333)
        self.assertEqual(output.diagnostics['rendered_blocks'], 0)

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
