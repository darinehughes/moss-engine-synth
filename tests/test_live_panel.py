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
from synth_workshop.presets import factory
from synth_workshop.windows_io import Device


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
        self.next_timer = 0

    def after(self, milliseconds, callback):
        self.next_timer += 1
        self.timers[self.next_timer] = callback
        return self.next_timer

    def after_cancel(self, timer):
        self.timers.pop(timer, None)


class FakeOutput:
    def __init__(self, owner, render, **kwargs):
        self.owner, self.render, self.kwargs = owner, render, kwargs
        self.started = self.closed = False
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
        self.stack.enter_context(patch.object(panel_module.windows_io, '_NativeAPI', side_effect=AssertionError('No hardware')))
        self.list_midi = self.stack.enter_context(patch.object(panel_module.windows_io, 'list_midi_inputs', return_value=[Device(2, 'USB keys')]))
        self.list_audio = self.stack.enter_context(patch.object(panel_module.windows_io, 'list_audio_outputs', return_value=[Device(-1, 'Windows default output'), Device(3, 'MOTU test')]))
        self.create_output = self.stack.enter_context(patch.object(panel_module.windows_io, 'StreamingOutput', side_effect=lambda render, **kwargs: FakeOutput(self, render, **kwargs)))
        self.create_input = self.stack.enter_context(patch.object(panel_module.windows_io, 'MidiInput', side_effect=lambda device, callback, **kwargs: FakeInput(self, device, callback, **kwargs)))
        self.panel = panel_module.LivePanel(self.root, factory(), Variable(value='96'), self.path,
                                          silent=silent, on_parameter=lambda p, v: self.parameters.append((p, v)),
                                          on_note=self.notes.append, on_status=self.status.append,
                                          before_start=lambda: self.calls.append('before_start'))
        self.panel.input_combo = MagicMock()
        self.panel.output_combo = MagicMock()
        self.panel.connect_button = MagicMock()

    def connect(self):
        self.panel.refresh_devices()
        self.panel.toggle_midi()
        self.panel.runtime.render(1)
        return self.panel.input

    def close(self):
        self.panel.stop()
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
        self.assertFalse(self.panel.active)
        self.assertIsNone(self.panel.input)

    def test_refresh_lists_choices_without_opening_and_connect_is_explicit(self):
        self.panel.refresh_devices()
        self.fixture.list_midi.assert_called_once()
        self.fixture.list_audio.assert_called_once()
        self.assertEqual(self.panel.input_name.get(), '3: USB keys')
        self.assertEqual(self.panel.outputs['4: MOTU test'], 3)
        self.fixture.create_input.assert_not_called()
        self.fixture.create_output.assert_not_called()
        self.panel.output_name.set('4: MOTU test')
        self.panel.toggle_midi()
        self.assertTrue(self.panel.active)
        self.assertEqual(self.panel.input.device_id, 2)
        self.assertEqual(self.panel.output.kwargs['device_id'], 3)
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
