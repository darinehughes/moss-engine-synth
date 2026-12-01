"""Lantern pedal integration with simulated packets; no native devices."""
from dataclasses import replace
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from synth_workshop.effects import FXSettings
from test_live_panel import PanelFixture, message
from test_hold_integration import tone


class MidiHoldLiveTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.fixture = PanelFixture(temp.name, silent=True)
        self.addCleanup(self.fixture.close)
        self.panel = self.fixture.panel
        self.panel.input = Mock()
        self.panel.output = Mock(diagnostics={})
        self.fx = FXSettings(enabled=True, reverb=0, delay=0)

    def cc(self, value, cc=66):
        self.panel.runtime.submit_message(message(0xb0, cc, value))

    def prime(self):
        self.panel.set_effects(self.fx);self.panel._render_audio(1)
        self.panel._effects.process(tone(24000))
        self.assertTrue(self.panel.held_space_status.ready)

    def mapped(self):
        self.panel.runtime.load_mappings({'schema_version':2, 'mappings':[
            {'parameter':'hold_space','channel':0,'cc':66}]})
        self.panel._render_audio(1);self.prime()

    def test_press_and_release_reach_dsp_before_any_ui_poll(self):
        self.mapped();self.cc(127)
        self.assertFalse(self.panel.held_space_status.held)
        self.panel._render_audio(128)
        self.assertTrue(self.panel.held_space_status.held)
        self.cc(0);self.panel._render_audio(128)
        self.assertEqual(self.panel.held_space_status.state,'releasing')
        for _ in range(10):self.panel._render_audio(512)
        self.assertFalse(self.panel.held_space_status.held)
        self.fixture.create_output.assert_not_called();self.fixture.create_input.assert_not_called()

    def test_learning_prompt_recovers_after_poll_precedes_audio_owner(self):
        self.assertTrue(self.panel.learn_hold_pedal())
        self.panel.poll()  # Learn is still queued.
        self.panel._render_audio(1);self.panel.poll()
        self.assertIn('first press only learns',self.panel.hold_pedal_status.get())
        self.cc(127,64);self.panel._render_audio(1);self.panel.poll()
        self.assertIn('sustain pedal',self.panel.hold_pedal_status.get())
        self.assertIsNone(self.panel.runtime.mapping_for('hold_space'))

    def test_learned_mapping_saves_on_poll_and_reloads_without_capture(self):
        self.prime();self.panel.learn_hold_pedal();self.cc(127)
        self.panel._render_audio(1)
        self.assertFalse(self.panel.held_space_status.held)
        self.assertFalse(self.fixture.path.exists())
        self.panel.poll()
        self.assertEqual(json.loads(self.fixture.path.read_text())['schema_version'],2)
        self.assertIn('CC 66',self.panel.hold_pedal_status.get())
        # Reload into a separate fixture with the same data; never connects.
        restored = PanelFixture(self.fixture.path.parent, silent=True)
        try:
            self.assertEqual(restored.panel.runtime.mapping_for('hold_space'),(0,66))
            self.assertFalse(restored.panel.held_space_status.held)
            self.assertIsNone(restored.panel.output)
            restored.create_output.assert_not_called();restored.create_input.assert_not_called()
        finally:restored.close()

    def test_stop_wins_and_repeated_down_never_rearms(self):
        self.mapped();self.cc(127);self.panel._render_audio(128)
        self.assertTrue(self.panel.held_space_status.held)
        self.panel.silence();self.panel._render_audio(128)
        self.prime();self.cc(127);self.panel._render_audio(128)
        self.assertFalse(self.panel.held_space_status.held)
        self.cc(0);self.cc(127);self.panel._render_audio(128)
        self.assertTrue(self.panel.held_space_status.held)

    def test_reset_block_rejects_capture_and_no_output_cannot_arm_it(self):
        self.mapped();self.panel._effects_reset=True
        self.cc(127);self.panel._render_audio(128)
        self.assertFalse(self.panel.held_space_status.held)
        self.prime();self.cc(127);self.panel._render_audio(128)
        self.assertFalse(self.panel.held_space_status.held)
        output=self.panel.output;self.panel.output=None
        self.cc(0);self.cc(127);self.panel._render_audio(128)
        self.panel.output=output;self.panel._render_audio(128)
        self.assertFalse(self.panel.held_space_status.held)

    def test_bypass_then_enable_requires_fresh_press(self):
        self.mapped();self.cc(127);self.panel._render_audio(128)
        self.panel.set_effects(replace(self.fx,enabled=False));self.panel._render_audio(128)
        self.prime();self.cc(127);self.panel._render_audio(128)
        self.assertFalse(self.panel.held_space_status.held)
        self.cc(0);self.cc(127);self.panel._render_audio(128)
        self.assertTrue(self.panel.held_space_status.held)

    def test_clear_pedal_preserves_knob_and_persists_legacy_document(self):
        self.panel.runtime.load_mappings({'schema_version':2,'mappings':[
            {'parameter':'hold_space','channel':0,'cc':66},
            {'parameter':'brightness','channel':0,'cc':74}]})
        self.panel._render_audio(1);self.prime();self.cc(127);self.panel._render_audio(128)
        self.panel.clear_hold_pedal();self.panel._render_audio(1);self.panel.poll()
        self.assertFalse(self.panel.held_space_status.held)
        self.assertEqual(self.panel.runtime.mapping_for('brightness'),(0,74))
        self.assertEqual(json.loads(self.fixture.path.read_text())['schema_version'],1)

    def test_cancel_before_audio_owner_applies_learn_and_stale_conflict(self):
        self.panel.learn_hold_pedal();self.panel.cancel_hold_learn()
        self.cc(127);self.panel._render_audio(1);self.panel.poll()
        self.assertIsNone(self.panel.runtime.mapping_for('hold_space'))
        self.panel.runtime.load_mappings({'schema_version':1,'mappings':[
            {'parameter':'brightness','channel':0,'cc':74}]})
        self.panel.learn_hold_pedal();self.cc(127,74);self.panel._render_audio(1)
        self.panel.cancel_hold_learn();self.panel._render_audio(1);self.panel.poll()
        self.assertNotIn('already controls',self.panel.hold_pedal_status.get())

    def test_no_midi_learning_does_not_connect_or_start_audio(self):
        self.panel.input=self.panel.output=None
        self.assertFalse(self.panel.learn_hold_pedal())
        self.assertIsNone(self.panel.runtime.learning_target)
        self.assertFalse(self.fixture.root.timers)
        self.fixture.create_output.assert_not_called();self.fixture.create_input.assert_not_called()


if __name__=='__main__':unittest.main()
