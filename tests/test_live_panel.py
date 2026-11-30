"""Headless MIDI-panel integration: fake native devices and no Tk windows."""
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import numpy as np
from synth_workshop import live_panel as panel_module
from synth_workshop.engine import NoteEvent
from synth_workshop.effects import FXSettings
from synth_workshop.generative import GenerativeController, GenerativeSettings
from synth_workshop.midi_runtime import MidiRuntime
from synth_workshop.presets import factory
from synth_workshop.windows_io import Device
from synth_workshop.wasapi_io import Device as SharedDevice


def message(status, first=0, second=0):
    return status | first << 8 | second << 16


class Variable:
    def __init__(self, master=None, value=''):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class Root:
    def __init__(self):
        self.timers = {}
        self.delays = {}
        self.next_timer = 0

    def after(self, milliseconds, callback):
        self.next_timer += 1
        self.timers[self.next_timer] = callback
        self.delays[self.next_timer] = milliseconds
        return self.next_timer

    def after_cancel(self, timer):
        self.timers.pop(timer, None)
        self.delays.pop(timer, None)

    def run_next(self):
        timer = next(iter(self.timers))
        callback = self.timers.pop(timer)
        self.delays.pop(timer)
        callback()


class FakeOutput:
    def __init__(self, owner, render, *, backend='WASAPI shared', **kwargs):
        self.owner, self.render, self.kwargs = owner, render, kwargs
        self.started = self.closed = False
        self.backend = backend
        self.diagnostics = ({'backend': backend, 'sample_rate': 48000, 'channels': 2,
                             'pcm_bits': 32, 'sample_format': 'float32', 'buffer_frames': 480,
                             'buffer_latency_ms': 10.0, 'stream_latency_ms': 12.0}
                            if backend == 'WASAPI shared' else
                            {'backend': backend, 'sample_rate': 48000, 'channels': 2,
                             'pcm_bits': 16, 'sample_format': 'int16',
                             'buffer_latency_ms': kwargs['block_frames']*kwargs['buffers']/48})
        owner.calls.append('output_construct')

    def start(self):
        self.owner.calls.append('output_start')
        if self.owner.fail_output_start:
            raise RuntimeError('fake output failure')
        self.started = True

    def close(self):
        self.owner.calls.append('output_close')
        self.closed = True


class FakeInput:
    def __init__(self, owner, device_id, on_message, on_error=None):
        self.owner, self.device_id = owner, device_id
        self.on_message, self.on_error = on_message, on_error
        self.started = self.closed = False
        owner.calls.append('input_construct')

    def start(self):
        self.owner.calls.append('input_start')
        if self.owner.fail_input_start:
            raise RuntimeError('fake MIDI failure')
        self.started = True

    def close(self):
        self.owner.calls.append('input_close')
        self.closed = True

    def send(self, packet):
        if self.started and not self.closed:
            self.on_message(packet)


class PanelFixture:
    def __init__(self, directory, *, silent=False):
        self.calls, self.status, self.parameters, self.notes = [], [], [], []
        self.fail_input_start = self.fail_output_start = False
        self.root = Root()
        self.path = Path(directory)/'midi-mappings.json'
        self.stack = ExitStack()
        self.stack.enter_context(patch.object(panel_module.tk, 'StringVar', Variable))
        self.stack.enter_context(patch.object(panel_module, 'GenerativeController', side_effect=lambda: GenerativeController(threaded=False)))
        self.stack.enter_context(patch.object(panel_module.windows_io, '_NativeAPI', side_effect=AssertionError('No hardware')))
        self.stack.enter_context(patch.object(panel_module.wasapi_io, '_NativeAPI', side_effect=AssertionError('No hardware'), create=True))
        self.list_midi = self.stack.enter_context(patch.object(panel_module.windows_io, 'list_midi_inputs', return_value=[Device(2, 'USB keys')]))
        self.list_audio = self.stack.enter_context(patch.object(panel_module.wasapi_io, 'list_audio_outputs', return_value=[SharedDevice(None, 'Windows default output'), SharedDevice('motu-endpoint', 'MOTU test')]))
        self.list_winmm_audio = self.stack.enter_context(patch.object(panel_module.windows_io, 'list_audio_outputs', return_value=[Device(-1, 'Windows default output'), Device(3, 'MOTU test')]))
        self.create_output = self.stack.enter_context(patch.object(panel_module.wasapi_io, 'StreamingOutput', side_effect=lambda render, **kwargs: FakeOutput(self, render, **kwargs)))
        self.create_winmm_output = self.stack.enter_context(patch.object(panel_module.windows_io, 'StreamingOutput', side_effect=lambda render, **kwargs: FakeOutput(self, render, backend='WinMM', **kwargs)))
        self.create_input = self.stack.enter_context(patch.object(panel_module.windows_io, 'MidiInput', side_effect=lambda device, callback, **kwargs: FakeInput(self, device, callback, **kwargs)))
        self.panel = panel_module.LivePanel(self.root, factory(), Variable(value='96'), self.path,
                                          silent=silent, on_parameter=lambda p, v: self.parameters.append((p, v)),
                                          on_note=self.notes.append, on_status=self.status.append,
                                          before_start=lambda: self.calls.append('before_start'))
        self.panel.input_combo = MagicMock()
        self.panel.output_combo = MagicMock()
        self.panel.connect_button = MagicMock()
        self.panel.buffer_combo = MagicMock()
        self.panel._update_backend_controls()

    def connect(self):
        self.panel.refresh_devices()
        self.panel.toggle_midi()
        self.panel.runtime.render(1)
        return self.panel.input

    def close(self):
        self.panel.stop()
        self.panel.generative.close()
        self.stack.close()


class LivePanelTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.fixture = PanelFixture(self.directory.name)
        self.addCleanup(self.directory.cleanup)
        self.addCleanup(self.fixture.close)

    @property
    def panel(self):
        return self.fixture.panel

    def test_constructor_never_enumerates_or_starts(self):
        self.fixture.list_midi.assert_not_called()
        self.fixture.list_audio.assert_not_called()
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()
        self.fixture.list_winmm_audio.assert_not_called()
        self.fixture.create_winmm_output.assert_not_called()
        self.assertEqual(self.panel.audio_backend.get(), panel_module.WASAPI_BACKEND)
        self.panel.buffer_combo.configure.assert_called_with(state='disabled')
        self.assertFalse(self.panel.active)
        self.assertIsNone(self.panel.input)

    def test_performance_stop_keeps_midi_and_restarts_only_on_fresh_notes(self):
        midi = self.fixture.connect()
        output = self.panel.output
        generation = self.panel.generation
        self.panel.set_effects(FXSettings(enabled=True, bloom=.4, mist=.1))
        for arp, latch in (('Off', 'Off'), ('On', 'Off'), ('On', 'On')):
            with self.subTest(arp=arp, latch=latch):
                self.panel.arp_enabled.set(arp)
                self.panel.latch.set(latch)
                self.panel.update_arp()
                midi.send(message(0xB0, 64, 127))
                midi.send(message(0x90, 60, 96))
                self.assertGreater(np.max(np.abs(output.render(480))), .001)
                midi.send(message(0x80, 60))
                output.render(480)
                self.panel.silence()
                self.assertIs(self.panel.input, midi)
                self.assertIs(self.panel.output, output)
                self.assertEqual(self.panel.generation, generation)
                self.assertFalse(midi.closed or output.closed)
                # Sustain, latch, preview and atmosphere tails must not restart.
                for _ in range(40):
                    self.assertFalse(output.render(480).any())
                midi.send(message(0x90, 65, 96))
                self.assertGreater(np.max(np.abs(output.render(480))), .001)
                # A note arriving after Stop but before the next render survives.
                self.panel.silence()
                midi.send(message(0x90, 67, 96))
                self.assertGreater(np.max(np.abs(output.render(480))), .001)
                self.panel.silence()
                self.assertFalse(output.render(480).any())
        self.panel.arp_enabled.set('Off')
        self.panel.update_arp()
        midi.send(message(0x90, 72, 96))
        self.assertGreater(np.max(np.abs(output.render(480))), .001)
        self.panel.toggle_midi()
        self.assertTrue(midi.closed and output.closed)

    def test_performance_stop_when_idle_opens_no_devices(self):
        self.panel.schedule_auto_connect()
        self.panel.runtime.set_preview_notes([60])
        self.panel.silence()
        self.assertFalse(self.fixture.root.timers)
        self.assertFalse(self.panel.runtime.render(480).any())
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()

    def test_sequence_can_play_beside_midi_without_training_or_cutting_held_notes(self):
        from synth_workshop.sequencer import SequencePattern, Step
        midi=self.fixture.connect()
        output=self.panel.output
        self.panel.set_generative(GenerativeSettings(predictive=True))
        pattern=SequencePattern(steps=(Step(60),Step())*8,gate=.2)
        self.panel.start_sequence(pattern)
        for _ in range(10):output.render(480)
        self.panel.generative.process_pending()
        self.assertEqual(self.panel.generative.snapshot().notes_seen,0)
        midi.send(message(0x90,60,100))
        output.render(480)
        for _ in range(10):output.render(480)
        self.assertIn((0,60),self.panel.runtime._physical)
        self.assertGreater(self.panel.runtime.active_voice_count,0)
        self.panel.sequencer.stop()
        self.assertGreater(np.max(abs(output.render(480))),.001)
        self.panel.silence()
        self.assertFalse(output.render(480).any())
        self.assertFalse(self.panel.sequencer.snapshot[0])
        self.assertFalse(midi.closed)
        midi.send(message(0x90,64,100))
        self.assertGreater(np.max(abs(output.render(480))),.001)

    def test_generative_off_preserves_audio_exactly_and_does_not_train(self):
        ordinary = MidiRuntime(factory())
        for runtime in (self.panel.runtime, ordinary):
            runtime.set_preview_notes([60, 64], 72)
        for index in range(24):
            if index == 12:
                self.panel.runtime.clear_preview_notes()
                ordinary.clear_preview_notes()
            np.testing.assert_array_equal(self.panel._render_audio(480), ordinary.render(480))
            self.panel.poll()
        self.assertIsNone(self.panel.prediction_plan)
        self.assertIsNone(self.panel.runtime.prediction)
        self.assertEqual(self.panel.generative.export_model()['counts'], [])
        self.assertEqual(self.panel.generative.snapshot().notes_seen, 0)
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()
        self.assertFalse(self.fixture.root.timers)

    def test_live_learned_prediction_snapshot_reaches_audio_owned_runtime(self):
        self.panel.auto_connect_enabled.set('Off')
        self.panel.bpm.set('120')
        self.panel.set_generative(GenerativeSettings(predictive=True, surprise=0, arp_influence=1))
        for note in (48, 50, 52, 54, 56, 58):
            self.panel.runtime.submit_message(message(0x90, note, 72))
            self.panel.runtime.render(12000)
            self.panel.runtime.submit_message(message(0x80, note))
        self.panel.generative.process_pending()
        snapshot = self.panel.sync_generative()
        self.assertEqual(set(snapshot.plan.intervals), {2})
        self.assertIs(self.panel.prediction_plan, snapshot.plan)
        self.assertIsNone(self.panel.runtime.prediction)  # The audio thread has not applied it yet.
        self.panel.runtime.render(1)
        self.assertIs(self.panel.runtime.prediction, snapshot.plan)
        self.panel.stop()
        self.panel.arp_enabled.set('On')
        self.panel.update_arp()
        self.panel.runtime.set_preview_notes([60, 62, 64])
        self.panel._render_audio(480)
        self.assertTrue(self.panel.runtime.arp.enabled)
        self.assertGreater(self.panel.runtime.active_voice_count, 0)
        self.assertIs(self.panel.runtime.prediction, snapshot.plan)
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()

    def test_adaptive_target_reaches_processor_without_changing_base_effects(self):
        base = FXSettings(enabled=True, reverb=.1, delay=.1)
        self.panel.set_effects(base)
        self.panel._render_audio(1)
        self.panel.set_generative(GenerativeSettings(adaptive=True, fx_influence=1))
        self.panel.runtime.set_preview_notes([60], 100)
        self.panel._render_audio(480)
        self.panel.generative.process_pending()
        snapshot = self.panel.sync_generative()
        self.assertNotEqual(snapshot.effective_fx, base)
        self.assertEqual(self.panel.effective_effects, snapshot.effective_fx)
        self.assertEqual(self.panel._effects_settings, base)
        self.assertEqual(self.panel.generative.snapshot().base_fx, base)
        self.panel._render_audio(480)
        self.assertEqual(self.panel._effects.settings, snapshot.effective_fx)
        self.assertEqual(self.panel._effects_settings, base)

    def test_stop_clears_pending_adaptive_fx_but_retains_learned_model(self):
        base = FXSettings(enabled=True, reverb=.1, delay=.1)
        self.panel.set_effects(base)
        self.panel._render_audio(1)
        self.panel.set_generative(GenerativeSettings(adaptive=True, predictive=True, fx_influence=1))
        for index, note in enumerate((48, 50, 52, 54, 56, 58)):
            self.panel.generative.observe(note, 100, index*12000)
        self.panel.generative.advance(72000)
        self.panel.generative.process_pending()
        self.panel.sync_generative()
        self.assertNotEqual(self.panel._effects_pending, base)
        self.assertIsNotNone(self.panel._effects_pending)
        model = self.panel.generative.export_model()
        self.assertTrue(model['counts'])
        self.assertTrue(self.panel.stop())
        self.assertIsNone(self.panel._effects_pending)
        self.assertFalse(self.panel._effects_reset)
        self.assertEqual(self.panel.generative.export_model(), model)
        self.assertEqual(self.panel.generative.snapshot().density, 0)
        self.assertEqual(self.panel.effective_effects, base)
        self.assertEqual(self.panel._effects.settings, base)
        self.panel.sync_generative()
        self.panel._render_audio(480)
        self.assertEqual(self.panel._effects.settings, base)
        self.assertEqual(self.panel.runtime.active_voice_count, 0)
        self.assertFalse(self.fixture.root.timers)

    def test_explicit_winmm_stable_profile_uses_1024_frames_and_four_buffers(self):
        self.assertEqual(self.panel.buffer_profile.get(), 'Stable (85 ms)')
        self.panel.audio_backend.set(panel_module.WINMM_BACKEND)
        self.fixture.connect()
        self.assertEqual(self.panel.output.kwargs['block_frames'], 1024)
        self.assertEqual(self.panel.output.kwargs['buffers'], 4)
        self.assertEqual(self.panel.audio_report()['session']['sample_rate'], 48000)

    def test_buffer_change_disconnects_then_manual_reconnect_uses_new_profile(self):
        self.panel.auto_connect_enabled.set('Off')
        self.panel.audio_backend.set(panel_module.WINMM_BACKEND)
        self.fixture.connect()
        previous_input, previous_output = self.panel.input, self.panel.output
        self.panel.buffer_profile.set('Responsive (32 ms)')
        self.panel.buffer_changed()
        self.assertTrue(previous_input.closed)
        self.assertTrue(previous_output.closed)
        self.assertFalse(self.panel.active)
        self.assertIsNone(self.panel.input)
        self.fixture.create_winmm_output.assert_called_once()
        stored = json.loads(self.panel.device_path.read_text())
        self.assertEqual(stored['buffer_profile'], 'Responsive (32 ms)')
        self.panel.toggle_midi()
        self.assertTrue(self.panel.active)
        self.assertEqual(self.panel.output.kwargs['block_frames'], 512)
        self.assertEqual(self.panel.output.kwargs['buffers'], 3)
        self.assertEqual(self.fixture.create_winmm_output.call_count, 2)

    def test_backend_switch_stops_refreshes_by_name_and_never_reopens(self):
        self.panel.auto_connect_enabled.set('Off')
        self.panel.refresh_devices()
        self.panel.output_name.set('1: MOTU test')
        self.panel.toggle_midi()
        previous_input, previous_output = self.panel.input, self.panel.output
        self.panel.audio_backend.set(panel_module.WINMM_BACKEND)
        self.panel.backend_changed()
        self.assertTrue(previous_input.closed)
        self.assertTrue(previous_output.closed)
        self.assertFalse(self.panel.active)
        self.assertIsNone(self.panel.input)
        self.assertEqual(self.panel.output_name.get(), '4: MOTU test')
        self.assertEqual(self.panel.outputs['Windows default output'], -1)
        self.panel.buffer_combo.configure.assert_called_with(state='readonly')
        self.fixture.create_winmm_output.assert_not_called()
        self.panel.auto_start()
        self.fixture.create_winmm_output.assert_not_called()
        self.panel.toggle_midi()
        self.assertEqual(self.panel.output.kwargs['device_id'], 3)
        self.assertEqual(self.panel.output.kwargs['block_frames'], 1024)
        self.assertEqual(self.panel.output.kwargs['buffers'], 4)
        self.panel.audio_backend.set(panel_module.WASAPI_BACKEND)
        self.panel.backend_changed()
        self.assertFalse(self.panel.active)
        self.assertEqual(self.panel.output_name.get(), '1: MOTU test')
        self.assertIsNone(self.panel.outputs['Windows default output'])
        self.panel.buffer_combo.configure.assert_called_with(state='disabled')
        self.fixture.create_output.assert_called_once()

    def test_wasapi_buffer_control_cannot_change_or_restart_native_stream(self):
        self.fixture.connect()
        previous_output = self.panel.output
        self.panel.buffer_profile.set('Responsive (32 ms)')
        self.panel.buffer_changed()
        self.assertIs(self.panel.output, previous_output)
        self.assertFalse(previous_output.closed)
        self.assertNotIn('block_frames', previous_output.kwargs)
        self.assertNotIn('buffers', previous_output.kwargs)
        self.fixture.create_output.assert_called_once()
        self.fixture.create_winmm_output.assert_not_called()
        self.assertNotIn('Fast (16 ms)', panel_module.BUFFER_PROFILES)

    def test_missing_or_invalid_backend_migrates_to_wasapi_with_other_preferences(self):
        self.fixture.close()
        legacy = {'schema_version': 1, 'auto_connect': False, 'midi_input': 'USB keys',
                  'audio_output': 'MOTU test', 'buffer_profile': 'Responsive (32 ms)'}
        for backend in (None, 'Unknown engine', [], {'invalid': True}, 42):
            with self.subTest(backend=backend):
                data = dict(legacy)
                if backend is not None:
                    data['audio_backend'] = backend
                (Path(self.directory.name)/'devices.json').write_text(json.dumps(data))
                reloaded = PanelFixture(self.directory.name)
                try:
                    self.assertEqual(reloaded.panel.audio_backend.get(), panel_module.WASAPI_BACKEND)
                    self.assertEqual(reloaded.panel.buffer_profile.get(), 'Responsive (32 ms)')
                    self.assertEqual(reloaded.panel.auto_connect_enabled.get(), 'Off')
                    self.assertEqual(reloaded.panel._preferred_output, 'MOTU test')
                    reloaded.panel.auto_start()
                    reloaded.list_midi.assert_not_called()
                    reloaded.list_audio.assert_not_called()
                    reloaded.list_winmm_audio.assert_not_called()
                    reloaded.create_output.assert_not_called()
                    reloaded.create_winmm_output.assert_not_called()
                finally:
                    reloaded.close()

    def test_explicit_winmm_choice_and_buffer_survive_reload(self):
        self.panel.auto_connect_enabled.set('Off')
        self.panel.audio_backend.set(panel_module.WINMM_BACKEND)
        self.panel.buffer_profile.set('Extra buffer (171 ms)')
        self.panel.backend_changed()
        self.panel.output_name.set('4: MOTU test')
        self.panel.auto_connect_enabled.set('On')
        self.panel.toggle_midi()
        stored = json.loads(self.panel.device_path.read_text())
        self.assertEqual(stored['schema_version'], 1)
        self.assertEqual(stored['audio_backend'], panel_module.WINMM_BACKEND)
        self.fixture.close()
        reloaded = PanelFixture(self.directory.name)
        try:
            self.assertEqual(reloaded.panel.audio_backend.get(), panel_module.WINMM_BACKEND)
            self.assertEqual(reloaded.panel.outputs['Windows default output'], -1)
            reloaded.panel.auto_start()
            self.assertEqual(reloaded.panel.output.kwargs['device_id'], 3)
            self.assertEqual(reloaded.panel.output.kwargs['block_frames'], 2048)
            self.assertEqual(reloaded.panel.output.kwargs['buffers'], 4)
            reloaded.create_output.assert_not_called()
            reloaded.list_audio.assert_not_called()
            reloaded.create_winmm_output.assert_called_once()
        finally:
            reloaded.close()

    def test_wasapi_failure_requires_explicit_winmm_and_stable_selection(self):
        self.panel.buffer_profile.set('Responsive (32 ms)')
        self.fixture.fail_output_start = True
        self.panel.auto_start()
        self.assertFalse(self.panel.active)
        self.assertIsNone(self.panel.input)
        self.assertIn('WinMM (compatibility)', self.fixture.status[-1])
        self.assertIn('Stable (85 ms)', self.fixture.status[-1])
        self.fixture.create_winmm_output.assert_not_called()
        self.fixture.list_winmm_audio.assert_not_called()
        self.fixture.fail_output_start = False
        self.panel.auto_connect_enabled.set('Off')
        self.panel.audio_backend.set(panel_module.WINMM_BACKEND)
        self.panel.backend_changed()
        self.assertEqual(self.panel.buffer_profile.get(), 'Responsive (32 ms)')
        self.fixture.create_winmm_output.assert_not_called()
        self.panel.buffer_profile.set('Stable (85 ms)')
        self.panel.buffer_changed()
        self.panel.toggle_midi()
        self.assertTrue(self.panel.active)
        self.assertEqual(self.panel.output.kwargs['block_frames'], 1024)
        self.assertEqual(self.panel.output.kwargs['buffers'], 4)

    def test_silent_backend_switch_preserves_name_without_device_access(self):
        self.panel.silent = True
        self.panel._preferred_output = 'MOTU test'
        self.panel._output_names['1: MOTU test'] = 'MOTU test'
        self.panel.output_name.set('1: MOTU test')
        self.panel.audio_backend.set(panel_module.WINMM_BACKEND)
        self.panel.backend_changed()
        self.panel.refresh_devices()
        self.panel.auto_start()
        self.fixture.list_midi.assert_not_called()
        self.fixture.list_audio.assert_not_called()
        self.fixture.list_winmm_audio.assert_not_called()
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()
        self.fixture.create_winmm_output.assert_not_called()
        stored = json.loads(self.panel.device_path.read_text())
        self.assertEqual(stored['audio_backend'], panel_module.WINMM_BACKEND)
        self.assertEqual(stored['audio_output'], 'MOTU test')

    def test_wasapi_diagnostics_show_actual_float_buffer_without_total_latency_claim(self):
        self.fixture.connect()
        self.assertIn('480 frames / 10.0 ms', self.panel.stream_status.get())
        self.assertIn('device latency additional', self.panel.stream_status.get())
        self.assertIn('empty queue 0', self.panel.stream_status.get())
        report = self.panel.audio_report()
        self.assertEqual(report['session']['audio_backend'], panel_module.WASAPI_BACKEND)
        self.assertEqual(report['session']['sample_rate'], 48000)
        self.assertEqual(report['session']['pcm_bits'], 32)
        self.assertEqual(report['session']['sample_format'], 'float32')
        self.assertEqual(report['session']['buffer_frames'], 480)
        self.assertEqual(report['session']['buffer_latency_ms'], 10.0)
        self.assertEqual(report['session']['stream_latency_ms'], 12.0)
        self.assertNotIn('block_frames', report['session'])
        self.assertNotIn('buffers', report['session'])
        self.panel.stop()
        self.assertEqual(self.panel.audio_report(), report)

    def test_auto_start_attaches_midi_to_preview_output_without_restarting_audio(self):
        self.panel.ensure_output()
        previous_output = self.panel.output
        self.panel.runtime.set_preview_notes([60, 64])
        self.panel.runtime.render(128)
        self.panel.auto_start()
        self.assertIs(self.panel.output, previous_output)
        self.assertFalse(previous_output.closed)
        self.assertIsNotNone(self.panel.input)
        self.assertTrue(self.panel.input.started)
        self.fixture.create_output.assert_called_once()
        self.fixture.create_input.assert_called_once()
        self.assertFalse(self.fixture.root.timers)

    def test_early_preview_resolves_remembered_output_before_midi_auto_attach(self):
        saved = {'schema_version': 1, 'auto_connect': True, 'midi_input': 'USB keys',
                 'audio_output': 'MOTU test', 'buffer_profile': 'Stable (85 ms)',
                 'audio_backend': panel_module.WASAPI_BACKEND}
        self.panel.device_path.write_text(json.dumps(saved))
        self.fixture.close()
        reloaded = PanelFixture(self.directory.name)
        try:
            reloaded.list_audio.assert_not_called()
            reloaded.panel.play_preview((NoteEvent(60, 0, .1),))
            preview_output = reloaded.panel.output
            self.assertEqual(preview_output.kwargs['device_id'], 'motu-endpoint')
            self.assertEqual(reloaded.panel.output_name.get(), '1: MOTU test')
            self.assertIsNone(reloaded.panel.input)
            reloaded.panel.auto_start()
            self.assertIsNotNone(reloaded.panel.input)
            self.assertIs(reloaded.panel.output, preview_output)
            self.assertEqual(reloaded.panel._preferred_output, 'MOTU test')
            persisted = json.loads(reloaded.panel.device_path.read_text())
            self.assertEqual(persisted['audio_output'], 'MOTU test')
            reloaded.create_output.assert_called_once()
            reloaded.list_audio.assert_called_once()
        finally:
            reloaded.close()

    def test_auto_midi_attach_failure_preserves_preview_output_and_retries(self):
        self.panel.ensure_output()
        previous_output = self.panel.output
        previous_generation = self.panel.generation
        self.panel.runtime.set_preview_notes([60, 64])
        self.panel.runtime.render(128)
        self.fixture.fail_input_start = True
        self.panel.auto_start()
        self.assertIs(self.panel.output, previous_output)
        self.assertFalse(previous_output.closed)
        self.assertIsNone(self.panel.input)
        self.assertEqual(self.panel.generation, previous_generation)
        self.assertGreater(self.panel.runtime.active_voice_count, 0)
        self.assertIn('input_close', self.fixture.calls)
        self.assertEqual(list(self.fixture.root.delays.values()), [3000])
        self.fixture.fail_input_start = False
        self.fixture.root.run_next()
        self.assertIsNotNone(self.panel.input)
        self.assertIs(self.panel.output, previous_output)
        self.fixture.create_output.assert_called_once()
        self.assertEqual(self.fixture.create_input.call_count, 2)
        self.assertFalse(self.fixture.root.timers)

    def test_first_workshop_play_uses_live_preview_and_keeps_midi_auto_connect_armed(self):
        from synth_workshop.ui import Workshop
        workshop = Workshop.__new__(Workshop)
        workshop.silent = False
        workshop.live = self.panel
        workshop.snapshot = MagicMock(return_value=(factory(), (NoteEvent(60, 0, .1),), 96))
        workshop._stop_preview = MagicMock()
        workshop.start_render = MagicMock()
        workshop.show_error = MagicMock()
        workshop.play()
        workshop.show_error.assert_not_called()
        workshop.start_render.assert_not_called()
        self.assertTrue(self.panel.active)
        self.assertIsNone(self.panel.input)
        timer = next(timer for timer, delay in self.fixture.root.delays.items() if delay == 300)
        callback = self.fixture.root.timers.pop(timer)
        self.fixture.root.delays.pop(timer)
        callback()
        self.assertIsNotNone(self.panel.input)
        self.fixture.create_output.assert_called_once()

    def test_auto_connect_retries_late_input_once_per_timer(self):
        self.fixture.list_midi.return_value = []
        self.panel.auto_start()
        self.assertFalse(self.panel.active)
        self.assertEqual(list(self.fixture.root.delays.values()), [3000])
        old_callback = next(iter(self.fixture.root.timers.values()))
        self.panel.auto_start()
        self.assertEqual(list(self.fixture.root.delays.values()), [3000])
        self.assertEqual(self.fixture.list_midi.call_count, 2)
        old_callback()  # A replaced timer already dequeued by Tk is harmless.
        self.assertEqual(self.fixture.list_midi.call_count, 2)
        self.assertEqual(len(self.fixture.root.timers), 1)
        self.fixture.list_midi.return_value = [Device(2, 'USB keys')]
        self.fixture.root.run_next()
        self.assertIsNotNone(self.panel.input)
        self.assertTrue(self.panel.active)
        self.assertFalse(self.fixture.root.timers)
        self.fixture.create_input.assert_called_once()
        self.fixture.create_output.assert_called_once()

    def test_auto_connect_retries_start_failure_without_backend_fallback(self):
        self.fixture.fail_output_start = True
        self.panel.auto_start()
        self.assertFalse(self.panel.active)
        self.assertIsNone(self.panel.input)
        self.assertEqual(list(self.fixture.root.delays.values()), [3000])
        self.fixture.create_winmm_output.assert_not_called()
        self.fixture.fail_output_start = False
        self.fixture.root.run_next()
        self.assertTrue(self.panel.active)
        self.assertIsNotNone(self.panel.input)
        self.assertEqual(self.fixture.create_output.call_count, 2)
        self.fixture.create_input.assert_called_once()
        self.assertFalse(self.fixture.root.timers)

    def test_auto_connect_retries_transient_enumeration_error(self):
        self.fixture.list_midi.side_effect = OSError('controller is not ready')
        self.panel.auto_start()
        self.assertIsNone(self.panel.input)
        self.assertFalse(self.panel.active)
        self.assertEqual(list(self.fixture.root.delays.values()), [3000])
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()
        self.fixture.list_midi.side_effect = None
        self.fixture.root.run_next()
        self.assertIsNotNone(self.panel.input)
        self.assertTrue(self.panel.active)
        self.assertFalse(self.fixture.root.timers)

    def test_explicit_stop_cancels_retry_and_configuration_changes_stay_stopped(self):
        self.fixture.list_midi.return_value = []
        self.panel.auto_start()
        old_callback = next(iter(self.fixture.root.timers.values()))
        self.panel.stop()
        self.assertFalse(self.fixture.root.timers)
        old_callback()
        self.panel.auto_start()
        self.assertEqual(self.fixture.list_midi.call_count, 1)
        self.panel.audio_backend.set(panel_module.WINMM_BACKEND)
        self.panel.backend_changed()
        self.panel.buffer_profile.set('Responsive (32 ms)')
        self.panel.buffer_changed()
        self.panel.device_changed()
        self.assertFalse(self.fixture.root.timers)
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()
        self.fixture.create_winmm_output.assert_not_called()

    def test_explicit_auto_on_rearms_after_stop_and_auto_off_cancels_retry(self):
        self.fixture.list_midi.return_value = []
        self.panel.auto_start()
        old_callback = next(iter(self.fixture.root.timers.values()))
        self.panel.auto_connect_enabled.set('Off')
        self.panel.auto_connect_changed()
        self.assertFalse(self.fixture.root.timers)
        old_callback()
        self.assertEqual(self.fixture.list_midi.call_count, 1)
        self.panel.stop()
        self.fixture.list_midi.return_value = [Device(2, 'USB keys')]
        self.panel.auto_connect_enabled.set('On')
        self.panel.auto_connect_changed()
        self.assertTrue(self.panel.active)
        self.assertIsNotNone(self.panel.input)
        self.assertFalse(self.fixture.root.timers)
        self.assertTrue(json.loads(self.panel.device_path.read_text())['auto_connect'])

    def test_silent_schedule_and_rearm_never_enumerate_or_open_devices(self):
        self.panel.silent = True
        self.panel.schedule_auto_connect(resume=True)
        self.panel.auto_connect_changed()
        self.panel.auto_start()
        self.assertFalse(self.fixture.root.timers)
        self.fixture.list_midi.assert_not_called()
        self.fixture.list_audio.assert_not_called()
        self.fixture.list_winmm_audio.assert_not_called()
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()
        self.fixture.create_winmm_output.assert_not_called()

    def test_auto_backend_change_reconnects_after_delay_with_selected_backend(self):
        self.fixture.connect()
        previous_input, previous_output = self.panel.input, self.panel.output
        self.panel.audio_backend.set(panel_module.WINMM_BACKEND)
        self.panel.backend_changed()
        self.assertTrue(previous_input.closed)
        self.assertTrue(previous_output.closed)
        self.assertFalse(self.panel.active)
        self.assertEqual(list(self.fixture.root.delays.values()), [300])
        self.fixture.create_winmm_output.assert_not_called()
        self.fixture.root.run_next()
        self.assertIsNotNone(self.panel.input)
        self.assertTrue(self.panel.active)
        self.assertEqual(self.panel.output.backend, 'WinMM')
        self.assertEqual(self.panel.output.kwargs['block_frames'], 1024)
        self.assertEqual(self.panel.output.kwargs['buffers'], 4)

    def test_auto_device_change_reconnects_selected_input_after_delay(self):
        self.fixture.list_midi.return_value = [Device(2, 'USB keys'), Device(7, 'Other keys')]
        self.fixture.connect()
        previous_input, previous_output = self.panel.input, self.panel.output
        self.panel.input_name.set('8: Other keys')
        self.panel.device_changed()
        self.assertTrue(previous_input.closed)
        self.assertTrue(previous_output.closed)
        self.assertEqual(list(self.fixture.root.delays.values()), [300])
        self.assertIsNone(self.panel.input)
        self.fixture.root.run_next()
        self.assertIsNotNone(self.panel.input)
        self.assertEqual(self.panel.input.device_id, 7)

    def test_failed_output_cleanup_blocks_retry_until_successful_stop(self):
        self.fixture.connect()
        previous_output = self.panel.output
        with patch.object(previous_output, 'close', side_effect=RuntimeError('worker still closing')):
            self.panel.device_changed()
            self.assertIsNone(self.panel.input)
            self.assertIs(self.panel.output, previous_output)
            self.assertFalse(self.fixture.root.timers)
            self.assertIn('cleanup needs attention', self.panel.midi_status.get())
            self.panel.schedule_auto_connect(resume=True)
            self.panel.auto_start()
            self.assertFalse(self.fixture.root.timers)
            self.fixture.create_input.assert_called_once()
            self.fixture.create_output.assert_called_once()
            with self.assertRaisesRegex(RuntimeError, 'still closing'):
                self.panel.ensure_output()
        self.assertTrue(self.panel.stop())
        self.assertIsNone(self.panel.output)
        self.assertFalse(self.fixture.root.timers)
        self.panel.toggle_midi()
        self.assertIsNotNone(self.panel.input)
        self.assertTrue(self.panel.active)
        self.assertIsNot(self.panel.output, previous_output)
        self.assertEqual(self.fixture.create_input.call_count, 2)
        self.assertEqual(self.fixture.create_output.call_count, 2)

    def test_auto_winmm_buffer_change_reconnects_selected_profile_after_delay(self):
        self.panel.audio_backend.set(panel_module.WINMM_BACKEND)
        self.fixture.connect()
        previous_output = self.panel.output
        self.panel.buffer_profile.set('Responsive (32 ms)')
        self.panel.buffer_changed()
        self.assertTrue(previous_output.closed)
        self.assertFalse(self.panel.active)
        self.assertEqual(list(self.fixture.root.delays.values()), [300])
        self.fixture.root.run_next()
        self.assertTrue(self.panel.active)
        self.assertIsNotNone(self.panel.input)
        self.assertEqual(self.panel.output.kwargs['block_frames'], 512)
        self.assertEqual(self.panel.output.kwargs['buffers'], 3)

    def test_explicit_arp_enable_rearms_midi_after_stop(self):
        self.panel.stop()
        self.panel.arp_enabled.set('On')
        self.panel.update_arp()
        self.assertEqual(list(self.fixture.root.delays.values()), [300])
        self.assertIsNone(self.panel.input)
        self.fixture.root.run_next()
        self.assertIsNotNone(self.panel.input)
        self.assertTrue(self.panel.active)

    def test_arp_edits_after_stop_stay_stopped_until_off_to_on(self):
        self.panel.arp_enabled.set('On')
        self.panel.update_arp()
        self.fixture.root.run_next()
        self.assertTrue(self.panel.active)
        self.assertIsNotNone(self.panel.input)
        self.panel.stop()
        for mocked in (self.fixture.list_midi, self.fixture.list_audio, self.fixture.list_winmm_audio,
                       self.fixture.create_input, self.fixture.create_output, self.fixture.create_winmm_output):
            mocked.reset_mock()
        self.panel.bpm.set('120')
        self.panel.update_arp()
        self.panel.direction.set('Down')
        self.panel.update_arp()
        self.assertFalse(self.fixture.root.timers)
        self.assertFalse(self.panel.active)
        for mocked in (self.fixture.list_midi, self.fixture.list_audio, self.fixture.list_winmm_audio,
                       self.fixture.create_input, self.fixture.create_output, self.fixture.create_winmm_output):
            mocked.assert_not_called()
        self.panel.arp_enabled.set('Off')
        self.panel.update_arp()
        self.assertFalse(self.fixture.root.timers)
        self.panel.arp_enabled.set('On')
        self.panel.update_arp()
        self.assertEqual(list(self.fixture.root.delays.values()), [300])
        self.fixture.root.run_next()
        self.assertTrue(self.panel.active)
        self.assertIsNotNone(self.panel.input)
        self.fixture.create_output.assert_called_once()
        self.fixture.create_input.assert_called_once()

    def test_auto_start_chooses_first_input_and_windows_default_output(self):
        self.panel.auto_start()
        self.fixture.list_midi.assert_called_once()
        self.fixture.list_audio.assert_called_once()
        self.assertTrue(self.panel.active)
        self.assertEqual(self.panel.input.device_id, 2)
        self.assertIsNone(self.panel.output.kwargs['device_id'])
        self.assertNotIn('block_frames', self.panel.output.kwargs)
        self.assertNotIn('buffers', self.panel.output.kwargs)
        self.fixture.list_winmm_audio.assert_not_called()
        self.fixture.create_winmm_output.assert_not_called()
        self.panel.auto_start()
        self.fixture.list_midi.assert_called_once()
        self.fixture.list_audio.assert_called_once()
        self.fixture.create_input.assert_called_once()
        self.fixture.create_output.assert_called_once()

    def test_auto_off_does_not_enumerate_or_open_any_device(self):
        self.panel.auto_connect_enabled.set('Off')
        self.panel.auto_start()
        self.fixture.list_midi.assert_not_called()
        self.fixture.list_audio.assert_not_called()
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()

    def test_silent_auto_start_does_not_enumerate_or_open_any_device(self):
        self.panel.silent = True
        self.panel.auto_start()
        self.fixture.list_midi.assert_not_called()
        self.fixture.list_audio.assert_not_called()
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()

    def test_stop_before_auto_start_suppresses_devices_but_manual_connect_works(self):
        self.panel.stop()
        self.panel.auto_start()
        self.fixture.list_midi.assert_not_called()
        self.fixture.list_audio.assert_not_called()
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()
        self.panel.refresh_devices()
        self.panel.toggle_midi()
        self.assertTrue(self.panel.active)
        self.assertTrue(self.panel.input.started)
        self.assertTrue(self.panel.output.started)

    def test_saved_device_names_survive_reenumerated_device_indices(self):
        self.panel.refresh_devices()
        self.panel.output_name.set('1: MOTU test')
        self.panel.toggle_midi()
        stored = json.loads(self.panel.device_path.read_text())
        self.assertEqual(stored['midi_input'], 'USB keys')
        self.assertEqual(stored['audio_output'], 'MOTU test')
        self.fixture.close()
        reloaded = PanelFixture(self.directory.name)
        try:
            reloaded.list_midi.assert_not_called()
            reloaded.list_audio.assert_not_called()
            reloaded.list_midi.return_value = [Device(0, 'Other MIDI'), Device(5, 'USB keys')]
            reloaded.list_audio.return_value = [SharedDevice(None, 'Windows default output'),
                                                SharedDevice('other', 'Other output'), SharedDevice('new-motu-id', 'MOTU test')]
            reloaded.panel.auto_start()
            self.assertEqual(reloaded.panel.input.device_id, 5)
            self.assertEqual(reloaded.panel.output.kwargs['device_id'], 'new-motu-id')
            self.assertNotIn('block_frames', reloaded.panel.output.kwargs)
            self.assertNotIn('buffers', reloaded.panel.output.kwargs)
        finally:
            reloaded.close()

    def test_persisted_auto_off_suppresses_startup_hardware(self):
        self.panel.auto_connect_enabled.set('Off')
        self.panel._save_device_preferences()
        self.fixture.close()
        reloaded = PanelFixture(self.directory.name)
        try:
            self.assertEqual(reloaded.panel.auto_connect_enabled.get(), 'Off')
            reloaded.panel.auto_start()
            reloaded.list_midi.assert_not_called()
            reloaded.list_audio.assert_not_called()
            reloaded.create_input.assert_not_called()
            reloaded.create_output.assert_not_called()
        finally:
            reloaded.close()

    def test_malformed_device_preferences_fall_back_without_hardware(self):
        self.fixture.close()
        valid = {'schema_version': 1, 'auto_connect': True, 'midi_input': 'USB keys',
                 'audio_output': 'MOTU test', 'buffer_profile': 'Stable (85 ms)'}
        for field, value in (('buffer_profile', []), ('buffer_profile', {'bad': 'profile'}),
                             ('buffer_profile', 123), ('auto_connect', []), ('midi_input', [])):
            with self.subTest(field=field, value=value):
                data = dict(valid, **{field: value})
                (Path(self.directory.name)/'devices.json').write_text(json.dumps(data))
                reloaded = PanelFixture(self.directory.name)
                try:
                    self.assertEqual(reloaded.panel.buffer_profile.get(), 'Stable (85 ms)')
                    self.assertIn('could not be read', reloaded.panel.midi_status.get())
                    reloaded.list_midi.assert_not_called()
                    reloaded.list_audio.assert_not_called()
                    reloaded.create_input.assert_not_called()
                    reloaded.create_output.assert_not_called()
                finally:
                    reloaded.close()

    def test_audio_report_keeps_diagnostics_after_stop_without_performance_data(self):
        midi = self.fixture.connect()
        output = self.panel.output
        output.diagnostics = {'rendered_blocks': 15, 'render_overruns': 2,
                              'queue_starvations': 1, 'peak_guard_samples': 0,
                              'input_peak_dbfs': -21.5}
        midi.send(message(0x90, 60, 99))
        self.panel.runtime.render(512)
        self.panel._next_diagnostics = 0
        self.panel.poll()
        self.assertIn('Peak -21.5 dBFS', self.panel.stream_status.get())
        connected_report = self.panel.audio_report()
        self.assertEqual(connected_report['stream'], output.diagnostics)
        self.panel.stop()
        # A saved report owns a copy of counters, rather than retaining the device.
        output.diagnostics['rendered_blocks'] = 999
        stopped_report = self.panel.audio_report()
        self.assertEqual(stopped_report['stream']['rendered_blocks'], 15)
        self.assertEqual(stopped_report['session'], connected_report['session'])
        self.assertIsNone(self.panel.input)
        self.assertIsNone(self.panel.output)
        self.assertEqual(set(stopped_report), {'application', 'version', 'session', 'stream',
                                             'instrument', 'effects_enabled', 'scope'})
        self.assertIn('No audio recording or MIDI performance captured', stopped_report['scope'])
        path = Path(self.directory.name)/'audio-report.json'
        with patch.object(panel_module.filedialog, 'asksaveasfilename', return_value=str(path)):
            self.panel.save_audio_report()
        self.assertEqual(json.loads(path.read_text()), stopped_report)
        forbidden = {'samples', 'audio', 'notes', 'midi_messages', 'midi_events', 'recording'}
        def all_keys(value):
            if isinstance(value, dict):
                return set(value).union(*(all_keys(v) for v in value.values()))
            if isinstance(value, list):
                return set().union(*(all_keys(v) for v in value))
            return set()
        self.assertFalse(all_keys(stopped_report) & forbidden)

    def test_refresh_lists_choices_without_opening_and_connect_is_explicit(self):
        self.panel.refresh_devices()
        self.fixture.list_midi.assert_called_once()
        self.fixture.list_audio.assert_called_once()
        self.assertEqual(self.panel.input_name.get(), '3: USB keys')
        self.assertEqual(self.panel.outputs['1: MOTU test'], 'motu-endpoint')
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()
        self.panel.output_name.set('1: MOTU test')
        self.panel.toggle_midi()
        self.assertTrue(self.panel.active)
        self.assertEqual(self.panel.input.device_id, 2)
        self.assertEqual(self.panel.output.kwargs['device_id'], 'motu-endpoint')
        self.assertEqual(self.fixture.calls[:5], ['before_start', 'output_construct', 'output_start', 'input_construct', 'input_start'])
        self.panel.refresh_devices()
        self.fixture.list_midi.assert_called_once()
        self.assertIn('Stop before refreshing', self.fixture.status[-1])

    def test_silent_mode_cannot_open_devices(self):
        self.panel.silent = True
        self.panel.refresh_devices()
        self.panel.toggle_midi()
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()
        self.assertFalse(self.panel.active)
        self.assertTrue(any('Silent mode' in text for text in self.fixture.status))
        with self.assertRaisesRegex(RuntimeError, 'Silent mode'):
            self.panel.start_arp([60, 64, 67])
        self.fixture.create_output.assert_not_called()

    def test_stop_closes_input_before_output_and_cancels_late_preview(self):
        old_input = self.fixture.connect()
        old_input.send(message(0x90, 60, 99))
        self.panel.runtime.render(256)
        self.assertGreater(self.panel.runtime.active_voice_count, 0)
        self.panel.play_preview([NoteEvent(67, start=1)])
        delayed = list(self.fixture.root.timers.values())
        self.panel.stop()
        self.assertLess(self.fixture.calls.index('input_close'), self.fixture.calls.index('output_close'))
        self.assertIsNone(self.panel.input)
        self.assertIsNone(self.panel.output)
        self.assertFalse(self.fixture.root.timers)
        for callback in delayed:
            callback()  # A callback already dequeued by Tk must also be harmless.
        old_input.send(message(0x90, 72, 99))
        audio = self.panel.runtime.render(512)
        self.assertEqual(self.panel.runtime.active_voice_count, 0)
        np.testing.assert_array_equal(audio, np.zeros((512, 2), dtype=np.float32))

    def test_start_failures_release_partial_connections(self):
        self.panel.refresh_devices()
        self.fixture.fail_output_start = True
        self.panel.toggle_midi()
        self.assertFalse(self.panel.active)
        self.assertIsNone(self.panel.input)
        self.assertIn('output_close', self.fixture.calls)
        self.fixture.fail_output_start = False
        self.fixture.fail_input_start = True
        self.panel.toggle_midi()
        self.assertFalse(self.panel.active)
        self.assertIsNone(self.panel.input)
        self.assertTrue(any('fake MIDI failure' in text for text in self.fixture.status))

    def test_current_renderer_error_disconnects_and_stale_error_is_ignored(self):
        self.fixture.connect()
        previous_error = self.panel.output.kwargs['on_error']
        previous_error('fake renderer failure')
        self.panel.poll()
        self.assertIsNone(self.panel.output)
        self.assertIsNone(self.panel.input)
        self.assertIn('fake renderer failure', self.fixture.status[-1])
        self.panel.toggle_midi()
        current = self.panel.output
        previous_error('late old failure')
        self.panel.poll()
        self.assertIs(self.panel.output, current)

    def test_arp_controls_and_stop_clear_latch(self):
        self.panel.arp_enabled.set('On')
        self.panel.division.set('1/16')
        self.panel.direction.set('Down')
        self.panel.octaves.set('2')
        self.panel.latch.set('On')
        self.panel.bpm.set('120')
        self.panel.start_arp([60, 64, 67])
        self.panel.runtime.render(512)
        self.assertGreater(self.panel.runtime.active_voice_count, 0)
        self.assertTrue(self.panel.runtime.arp.latch)
        self.assertEqual(self.panel.runtime.arp.direction, 'Down')
        self.assertEqual(self.panel.runtime.arp.octaves, 2)
        self.panel.stop()
        after_stop = np.concatenate([self.panel.runtime.render(512) for _ in range(48)])
        np.testing.assert_array_equal(after_stop, np.zeros((512*48, 2), np.float32))

    def test_preset_change_survives_stop_and_reconnect(self):
        target = factory('pad').changed(brightness=.4, output_db=-24)
        self.panel.set_preset(target)
        self.panel.stop()
        self.assertEqual(self.panel.runtime.preset, target)
        self.fixture.connect()
        self.assertEqual(self.panel.runtime.preset, target)

    def test_learn_saves_mapping_and_reload_does_not_connect(self):
        midi = self.fixture.connect()
        self.panel.learn_parameter.set('Brightness')
        self.panel.begin_learn()
        midi.send(message(0xB2, 74, 127))
        self.panel.runtime.render(1)
        self.panel.poll()
        expected = {'schema_version': 1, 'mappings': [{'parameter': 'brightness', 'channel': 2, 'cc': 74}]}
        self.assertEqual(json.loads(self.fixture.path.read_text()), expected)
        self.assertIn(('brightness', 2.0), self.fixture.parameters)
        self.panel.stop()
        self.fixture.stack.close()
        reloaded = PanelFixture(self.directory.name)
        try:
            self.assertEqual(reloaded.panel.runtime.export_mappings(), expected)
            reloaded.list_midi.assert_not_called()
            reloaded.create_input.assert_not_called()
            reloaded.create_output.assert_not_called()
        finally:
            reloaded.close()

    def test_clearing_live_mapping_persists_after_audio_ack(self):
        midi = self.fixture.connect()
        self.panel.begin_learn()
        midi.send(message(0xB0, 74, 100))
        self.panel.runtime.render(1)
        self.panel.poll()
        self.assertEqual(len(json.loads(self.fixture.path.read_text())['mappings']), 1)
        self.panel.clear_mapping()
        self.panel.runtime.render(1)
        self.panel.poll()
        self.assertEqual(json.loads(self.fixture.path.read_text())['mappings'], [])

    def test_stale_cc_notice_does_not_replace_new_instrument_values(self):
        midi = self.fixture.connect()
        self.panel.set_preset(factory('pad'))
        self.panel.learn_parameter.set('Attack')
        self.panel.begin_learn()
        midi.send(message(0xB0, 74, 127))
        self.panel.runtime.render(1)
        self.panel.set_preset(factory('marimba'))
        self.panel.poll()
        self.assertNotIn(('attack_ms', 5000), self.fixture.parameters)
        self.panel.runtime.render(1)
        midi.send(message(0xB0, 74, 127))
        self.panel.runtime.render(1)
        self.panel.poll()
        self.assertIn(('attack_ms', 120), self.fixture.parameters)


if __name__ == '__main__':
    unittest.main(verbosity=2)
