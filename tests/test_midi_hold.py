"""Pedal learning and ordered audio-owner actions; no MIDI/audio devices or Tk."""
from threading import Thread, get_ident
import unittest
from unittest.mock import patch

from synth_workshop.midi_runtime import MidiRuntime, PARAMETERS, MAPPING_TARGETS, HOLD_TARGET
from synth_workshop.presets import BOUNDS
from test_midi_runtime import FakeSynth, message


def mappings(*entries, version=2):
    return {'schema_version': version,
            'mappings': [dict(parameter=target, channel=channel, cc=cc)
                         for target, channel, cc in entries]}


class MidiHoldTests(unittest.TestCase):
    def setUp(self):
        self.actions = []
        self.synth = FakeSynth()
        self.runtime = MidiRuntime(synth=self.synth,
                                   on_control=lambda target, action: self.actions.append((target, action)))

    def cc(self, value, cc=66, channel=2):
        return self.runtime.submit_message(message(0xb0 | channel, cc, value))

    def load_hold(self):
        self.runtime.load_mappings(mappings((HOLD_TARGET, 2, 66)))
        self.runtime.render(1)
        self.assertEqual(self.actions, [(HOLD_TARGET, 'reset')])
        self.actions.clear()
        self.runtime.poll_notifications()

    def assert_actions(self, *actions):
        self.assertEqual(self.actions, [(HOLD_TARGET, action) for action in actions])

    def test_no_default_assignment_and_numeric_parameter_contract_is_unchanged(self):
        self.assertEqual(PARAMETERS, tuple(BOUNDS))
        self.assertEqual(len(PARAMETERS), 6)
        self.assertEqual(len(MAPPING_TARGETS), 7)
        self.assertNotIn(HOLD_TARGET, BOUNDS)
        self.assertEqual(self.runtime.export_mappings(), mappings(version=1))
        self.cc(127);self.cc(0);self.runtime.render(1)
        self.assert_actions()
        self.assertIsNone(self.runtime.mapping_for(HOLD_TARGET))

    def test_legacy_six_controls_roundtrip_and_coexist_with_one_hold_mapping(self):
        entries = [(target, 0, cc) for cc, target in enumerate(sorted(PARAMETERS), 70)]
        old = mappings(*entries, version=1)
        self.runtime.load_mappings(old);self.runtime.render(1)
        self.assertEqual(self.runtime.export_mappings(), old)
        self.runtime.begin_learn(HOLD_TARGET);self.cc(127);self.runtime.render(1)
        data = self.runtime.export_mappings()
        self.assertEqual(data['schema_version'], 2)
        self.assertEqual(len(data['mappings']), 7)
        for target, channel, cc in entries:
            self.assertEqual(self.runtime.mapping_for(target), (channel, cc))
        restored = MidiRuntime(synth=FakeSynth())
        restored.load_mappings(data);restored.render(1)
        self.assertEqual(restored.export_mappings(), data)
        self.runtime.clear_mapping(HOLD_TARGET);self.runtime.render(1)
        self.assertEqual(self.runtime.export_mappings(), old)

    def test_strict_mapping_validation_preserves_existing_state(self):
        self.load_hold()
        before = self.runtime.export_mappings()
        bad = (
            mappings((HOLD_TARGET, 2, 66), version=1),
            mappings((HOLD_TARGET, True, 66)), mappings((HOLD_TARGET, 16, 66)),
            mappings((HOLD_TARGET, 2, True)), mappings((HOLD_TARGET, 2, 64)),
            mappings((HOLD_TARGET, 2, 120)), mappings((HOLD_TARGET, 2, -1)),
            mappings((HOLD_TARGET, 2, 128)), mappings(('missing', 2, 66)),
            mappings((HOLD_TARGET, 2, 66), ('brightness', 2, 66)),
            mappings((HOLD_TARGET, 2, 66), (HOLD_TARGET, 3, 67)),
            mappings(version=3), mappings(version=True),
        )
        for document in bad:
            with self.subTest(document=document), self.assertRaises(ValueError):
                self.runtime.load_mappings(document)
        self.runtime.render(1)
        self.assertEqual(self.runtime.export_mappings(), before)
        for operation in (self.runtime.begin_learn, self.runtime.clear_mapping, self.runtime.mapping_for):
            with self.assertRaises(ValueError):operation('missing')

    def test_learning_press_is_consumed_until_release_and_fresh_press(self):
        self.runtime.begin_learn(HOLD_TARGET)
        self.assertIsNone(self.runtime.learning_target)
        self.runtime.render(1)
        self.assertEqual(self.runtime.learning_target, HOLD_TARGET)
        self.cc(127);self.cc(127);self.cc(100);self.runtime.render(1)
        self.assert_actions()
        self.assertIsNone(self.runtime.learning_target)
        self.assertEqual(self.runtime.mapping_for(HOLD_TARGET), (2, 66))
        notices = self.runtime.poll_notifications()
        self.assertTrue(any(n['type'] == 'learned' and n['parameter'] == HOLD_TARGET for n in notices))
        self.cc(0);self.runtime.render(1)
        self.assert_actions()
        self.cc(127);self.runtime.render(1)
        self.assert_actions('capture')
        self.cc(0);self.runtime.render(1)
        self.assert_actions('capture', 'release')
        self.assertFalse(self.synth.presets)

    def test_learning_on_release_does_not_capture_but_next_press_works(self):
        self.runtime.begin_learn(HOLD_TARGET)
        self.cc(0);self.runtime.render(1)
        self.assert_actions()
        self.cc(127);self.runtime.render(1)
        self.assert_actions('capture')

    def test_cancel_learning_leaves_saved_assignment_and_next_control_unclaimed(self):
        self.load_hold()
        self.runtime.begin_learn(HOLD_TARGET);self.runtime.render(1)
        self.runtime.cancel_learn();self.cc(127, cc=67);self.runtime.render(1)
        self.assertIsNone(self.runtime.learning_target)
        self.assertEqual(self.runtime.mapping_for(HOLD_TARGET), (2, 66))
        self.assert_actions()

    def test_reserved_sustain_and_channel_mode_controls_cannot_be_learned(self):
        self.runtime.begin_learn(HOLD_TARGET)
        self.cc(127, cc=64)
        for cc in range(120, 128):self.cc(0, cc=cc)
        self.runtime.render(1)
        self.assertIsNone(self.runtime.mapping_for(HOLD_TARGET))
        self.assertEqual(self.runtime.learning_target, HOLD_TARGET)
        self.assertIn((0, 'sustain', 2, True), self.synth.events)
        self.cc(127, cc=67);self.runtime.render(1)
        self.assertEqual(self.runtime.mapping_for(HOLD_TARGET), (2, 67))
        self.assert_actions()

    def test_hold_learning_conflict_preserves_existing_knob_and_keeps_learning(self):
        self.runtime.load_mappings(mappings(('brightness', 2, 74), version=1));self.runtime.render(1)
        before = self.runtime.preset
        self.runtime.begin_learn(HOLD_TARGET);self.cc(127, cc=74);self.runtime.render(1)
        self.assertEqual(self.runtime.mapping_for('brightness'), (2, 74))
        self.assertIsNone(self.runtime.mapping_for(HOLD_TARGET))
        self.assertEqual(self.runtime.learning_target, HOLD_TARGET)
        self.assertEqual(self.runtime.preset, before)
        conflict = next(n for n in self.runtime.poll_notifications() if n['type'] == 'hold_learning_conflict')
        self.assertEqual((conflict['parameter'], conflict['existing_parameter'], conflict['channel'], conflict['cc']),
                         (HOLD_TARGET, 'brightness', 2, 74))
        self.cc(127);self.runtime.render(1)
        self.assertEqual(self.runtime.mapping_for('brightness'), (2, 74))
        self.assertEqual(self.runtime.mapping_for(HOLD_TARGET), (2, 66))
        self.assert_actions()

    def test_numeric_learning_cannot_silently_steal_hold_control(self):
        self.load_hold()
        self.runtime.begin_learn('room');self.cc(127);self.runtime.render(1)
        self.assertEqual(self.runtime.learning_target, 'room')
        self.assertIsNone(self.runtime.mapping_for('room'))
        self.assertEqual(self.runtime.mapping_for(HOLD_TARGET), (2, 66))
        self.assert_actions()
        self.cc(127, cc=72);self.runtime.render(1)
        self.assertEqual(self.runtime.mapping_for('room'), (2, 72))
        self.assertEqual(self.runtime.mapping_for(HOLD_TARGET), (2, 66))

    def test_numeric_learning_preserves_release_of_an_already_held_space(self):
        self.load_hold()
        self.cc(127);self.runtime.render(1)
        self.assert_actions('capture')
        self.actions.clear()
        checked = []
        def control(target, action):
            unlocked = self.runtime._mapping_lock.acquire(blocking=False)
            if unlocked:self.runtime._mapping_lock.release()
            checked.append((target, action, unlocked))
        self.runtime._on_control = control
        self.runtime.begin_learn('room')
        self.cc(0);self.cc(127);self.runtime.render(1)
        self.assertEqual(checked, [(HOLD_TARGET, 'release', True)])
        self.assertEqual(self.runtime.learning_target, 'room')
        self.assertIsNone(self.runtime.mapping_for('room'))
        self.assertEqual(self.runtime.mapping_for(HOLD_TARGET), (2, 66))
        self.cc(127, cc=72);self.runtime.render(1)
        self.assertEqual(self.runtime.mapping_for('room'), (2, 72))
        self.cc(127);self.runtime.render(1)
        self.assertEqual(checked, [(HOLD_TARGET, 'release', True)])
        self.cc(0);self.cc(127);self.runtime.render(1)
        self.assertEqual(checked, [(HOLD_TARGET, 'release', True), (HOLD_TARGET, 'capture', True)])

    def test_clear_pedal_cancels_its_queued_or_active_learning(self):
        for apply_learn in (False, True):
            with self.subTest(apply_learn=apply_learn):
                self.runtime.begin_learn(HOLD_TARGET)
                if apply_learn:self.runtime.render(1)
                self.runtime.clear_mapping(HOLD_TARGET)
                self.cc(127);self.cc(0);self.runtime.render(1)
                self.assertIsNone(self.runtime.learning_target)
                self.assertIsNone(self.runtime.mapping_for(HOLD_TARGET))
                self.assertEqual(self.runtime.export_mappings(), mappings(version=1))
                self.assertTrue(any(n['type'] == 'learn_cancelled' for n in self.runtime.poll_notifications()))
        self.assert_actions('reset', 'reset')

    def test_clear_pedal_preserves_pending_numeric_learning_and_knob_mappings(self):
        self.runtime.load_mappings(mappings((HOLD_TARGET, 2, 66), ('brightness', 2, 74)))
        self.runtime.render(1)
        self.runtime.begin_learn('room');self.runtime.clear_mapping(HOLD_TARGET)
        self.runtime.render(1)
        self.assertEqual(self.runtime.learning_target, 'room')
        self.assertEqual(self.runtime.mapping_for('brightness'), (2, 74))
        self.assertIsNone(self.runtime.mapping_for(HOLD_TARGET))
        self.cc(127, cc=72);self.runtime.render(1)
        self.assertEqual(self.runtime.mapping_for('room'), (2, 72))

    def test_edges_remain_ordered_within_one_block_without_ui_polling(self):
        self.load_hold()
        for value in (0, 127, 127, 100, 64, 63, 0, 64, 127, 0):self.cc(value)
        self.assert_actions()
        self.runtime.render(480)
        self.assert_actions('capture', 'release', 'capture', 'release')

    def test_failed_capture_consumes_press_instead_of_retrying_on_duplicate_high(self):
        self.load_hold()
        attempted = []
        self.runtime._on_control = lambda target, action: attempted.append(action) or False
        self.cc(127);self.runtime.render(1)
        for _ in range(5):self.cc(127);self.runtime.render(1)
        self.assertEqual(attempted, ['capture'])
        self.cc(0);self.cc(127);self.runtime.render(1)
        self.assertEqual(attempted, ['capture', 'release', 'capture'])

    def test_panic_drops_old_press_and_requires_fresh_release_even_after_mapping_reload(self):
        self.load_hold()
        self.cc(127);self.runtime.render(1)
        self.actions.clear()
        self.cc(0);self.cc(127)
        self.runtime.load_mappings(self.runtime.export_mappings())
        self.runtime.panic();self.runtime.render(1)
        self.assert_actions('reset', 'reset')
        self.actions.clear()
        self.cc(127);self.cc(127);self.runtime.render(1)
        self.assert_actions()
        self.cc(0);self.cc(127);self.runtime.render(1)
        self.assert_actions('capture')

    def test_overflow_discards_old_controls_and_resets_hold(self):
        self.runtime = MidiRuntime(synth=self.synth, queue_limit=8,
                                   on_control=lambda target, action: self.actions.append((target, action)))
        self.load_hold()
        for value in range(8):self.assertTrue(self.cc(127 if value % 2 else 0))
        self.assertFalse(self.cc(127))
        self.assert_actions()
        self.runtime.render(1)
        self.assert_actions('reset')
        self.assertTrue(any(n['type'] == 'overflow' for n in self.runtime.poll_notifications()))
        self.cc(127);self.runtime.render(1)
        self.assert_actions('reset')
        self.cc(0);self.cc(127);self.runtime.render(1)
        self.assert_actions('reset', 'capture')

    def test_raw_system_reset_is_ordered_after_capture_and_blocks_repeated_press(self):
        self.load_hold()
        self.cc(127);self.runtime.submit_message(255);self.cc(127);self.runtime.render(1)
        self.assert_actions('capture', 'reset')
        self.cc(0);self.cc(127);self.runtime.render(1)
        self.assert_actions('capture', 'reset', 'capture')

    def test_channel_mode_reset_clears_matching_hold_without_stealing_other_channels(self):
        self.load_hold()
        for controller in (120, 121, 123, 124, 125, 126, 127):
            with self.subTest(controller=controller):
                self.actions.clear()
                self.cc(0);self.cc(127);self.runtime.render(1)
                self.actions.clear()
                self.cc(0, cc=controller, channel=1);self.runtime.render(1)
                self.assert_actions()
                self.cc(0, cc=controller);self.cc(127);self.runtime.render(1)
                self.assert_actions('reset')
                self.cc(0);self.cc(127);self.runtime.render(1)
                self.assert_actions('reset', 'capture')

    def test_channel_filter_rejects_control_and_filter_change_resets_hold(self):
        self.load_hold()
        self.cc(127);self.runtime.render(1)
        self.runtime.set_channel(3);self.runtime.render(1)
        self.assert_actions('capture', 'reset')
        self.actions.clear()
        self.cc(0);self.cc(127);self.cc(127, channel=3);self.runtime.render(1)
        self.assert_actions()
        self.runtime.set_channel(None);self.runtime.render(1)
        self.actions.clear()
        self.cc(127);self.runtime.render(1)
        self.assert_actions()
        self.cc(0);self.cc(127);self.runtime.render(1)
        self.assert_actions('capture')

    def test_clear_and_relearn_reset_previous_control_only_on_render_owner(self):
        self.load_hold()
        self.cc(127);self.runtime.render(1)
        self.actions.clear()
        self.runtime.begin_learn(HOLD_TARGET);self.cc(127, cc=67)
        self.assert_actions()
        self.runtime.render(1)
        self.assert_actions('reset')
        self.assertEqual(self.runtime.mapping_for(HOLD_TARGET), (2, 67))
        self.cc(0);self.cc(127);self.cc(127, cc=67);self.runtime.render(1)
        self.assert_actions('reset')
        self.cc(0, cc=67);self.cc(127, cc=67);self.runtime.render(1)
        self.assert_actions('reset', 'capture')
        self.runtime.clear_mapping(HOLD_TARGET)
        self.assertEqual(self.runtime.mapping_for(HOLD_TARGET), (2, 67))
        self.runtime.render(1)
        self.assert_actions('reset', 'capture', 'reset')
        self.assertIsNone(self.runtime.mapping_for(HOLD_TARGET))

    def test_hooks_run_outside_mapping_lock_on_render_thread_and_can_read_mapping(self):
        checked = []
        def control(target, action):
            unlocked = self.runtime._mapping_lock.acquire(blocking=False)
            if unlocked:self.runtime._mapping_lock.release()
            checked.append((target, action, unlocked, get_ident(),
                            self.runtime.mapping_for(target) if unlocked else None))
        self.runtime._on_control = control
        self.runtime.load_mappings(mappings((HOLD_TARGET, 2, 66)))
        self.cc(127);self.cc(0)
        owner = Thread(target=lambda: self.runtime.render(480))
        with patch('ctypes.WinDLL', side_effect=AssertionError('No native APIs'), create=True):
            owner.start();owner.join(2)
        self.assertFalse(owner.is_alive())
        self.assertEqual([row[1] for row in checked], ['reset', 'capture', 'release'])
        self.assertTrue(all(row[2] and row[3] != get_ident() and row[4] == (2, 66) for row in checked))

    def test_hook_failure_cannot_abort_audio_or_arm_duplicate_capture(self):
        self.load_hold()
        attempted = []
        def failing(target, action):
            attempted.append(action)
            raise RuntimeError('test DSP control failure')
        self.runtime._on_control = failing
        self.cc(127);self.cc(127);audio = self.runtime.render(480)
        self.assertEqual(audio.shape, (480, 2))
        self.assertEqual(attempted, ['capture'])
        self.assertTrue(any(n['type'] == 'observation_error' for n in self.runtime.poll_notifications()))
        self.cc(0);self.runtime.render(1)
        self.assertEqual(attempted, ['capture', 'release'])
        with self.assertRaises(ValueError):MidiRuntime(synth=FakeSynth(), on_control=42)


if __name__ == '__main__':
    unittest.main()
