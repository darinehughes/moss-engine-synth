"""Headless Awesome mix and whole-sound recall, without native devices or GUI."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from synth_workshop import ui as ui_module
from synth_workshop.effects import FXSettings
from synth_workshop.generative import GenerativeSettings
from synth_workshop.pipeline import load_pipeline
from synth_workshop.presets import factory
from synth_workshop.sound_library import SoundLibrary
from test_live_panel import Variable
from test_pipeline import WorkshopFixture, complete_pipeline


class AwesomeFixture(WorkshopFixture):
    def __init__(self, directory):
        super().__init__(directory)
        app = self.app
        app._awesome_full = None
        app._awesome_amount = 1.0
        app.awesome_amount = Variable(value=100.0)
        app.awesome_amount_label = Variable(value='100%')
        app.awesome_amount_scale = MagicMock()
        app.sound_library = SoundLibrary(Path(directory) / 'sounds')
        app.sound_options = {}
        app.sound_choice = Variable(value='Choose a saved sound')
        app.sounds_combo = MagicMock()


class AwesomeControlsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.fixture = AwesomeFixture(self.directory.name)
        self.addCleanup(self.fixture.close)
        self.addCleanup(self.fixture.assert_no_hardware, self)
        self.app = self.fixture.app

    def current_pair(self):
        return self.app.effects.current(), self.app.generative_panel.current()

    def assert_quiet(self):
        self.assertFalse(self.app.root.timers)
        self.app.player.play.assert_not_called()
        self.app.controller.submit.assert_not_called()

    def assert_session_cleared(self):
        self.assertIsNone(self.app._awesome_full)
        self.assertIsNone(self.app._awesome_result)
        self.assertIsNone(self.app._awesome_undo)
        self.assertEqual(self.app._awesome_amount, 1.0)
        self.assertEqual(self.app.awesome_amount.get(), 100.0)

    def test_inactive_mix_is_noop_and_invalid_percent_never_mutates_sound(self):
        app = self.app
        before = app.pipeline_snapshot().to_dict()
        app.set_awesome_amount(35.0)
        self.assertEqual(app.pipeline_snapshot().to_dict(), before)
        self.assertEqual(app._awesome_amount, 1.0)
        for value in (-.1, 100.1, float('nan'), float('inf'), True, '50', None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                app.set_awesome_amount(value)
            self.assertEqual(app.pipeline_snapshot().to_dict(), before)
        self.assert_quiet()

    def test_zero_is_dry_while_compare_restores_exact_starting_sound(self):
        app = self.app
        app.apply_pipeline(complete_pipeline())
        original = self.current_pair()
        instrument, arp = app.current(), app.live.settings()
        model = app.live.generative.export_model()
        app.make_awesome()
        full = app._awesome_full
        app.set_awesome_amount(0.0)
        dry = self.current_pair()
        self.assertFalse(dry[0].enabled)
        self.assertNotEqual(dry, original)
        self.assertEqual(dry[1].seed, full[1].seed)
        self.assertEqual(dry[1].predictive, full[1].predictive)
        self.assertEqual(app.current(), instrument)
        self.assertEqual(app.live.settings(), arp)
        self.assertEqual(app.live.generative.export_model(), model)
        app.compare_awesome()
        self.assertEqual(self.current_pair(), original)
        app.compare_awesome()
        self.assertEqual(self.current_pair(), dry)
        self.assert_quiet()

    def test_mix_changes_wet_levels_without_changing_voice_or_echo_identity(self):
        app = self.app
        instrument = app.current()
        app.make_awesome()
        full = app._awesome_full
        app.set_awesome_amount(25.0)
        blended = self.current_pair()
        self.assertEqual(app._awesome_amount, .25)
        self.assertEqual(app.awesome_amount.get(), 25.0)
        self.assertTrue(blended[0].enabled)
        self.assertLess(blended[0].reverb, full[0].reverb)
        self.assertLess(blended[0].delay, full[0].delay)
        for field in ('delay_ms', 'stereo_spread', 'echo_pattern', 'tone_hz', 'feedback', 'decay_seconds'):
            self.assertEqual(getattr(blended[0], field), getattr(full[0], field))
        self.assertEqual(app.current(), instrument)
        self.assertEqual(app.pedal_values['space'].get(), blended[0].reverb)
        self.assertEqual(app.pedal_values['echo'].get(), blended[0].delay)
        app.set_awesome_amount(100.0)
        self.assertEqual(self.current_pair(), full)
        self.assert_quiet()

    def test_adjusting_mix_during_original_audition_only_changes_candidate(self):
        app = self.app
        original = self.current_pair()
        app.make_awesome()
        full = app._awesome_full
        app.compare_awesome()
        app.set_awesome_amount(37.5)
        self.assertTrue(app._awesome_original_active)
        self.assertEqual(self.current_pair(), original)
        self.assertEqual(app._awesome_full, full)
        candidate = app._awesome_result
        self.assertNotEqual(candidate, full)
        saved = app.pipeline_snapshot()
        self.assertEqual((saved.effects, saved.generative), original)
        app.compare_awesome()
        self.assertEqual(self.current_pair(), candidate)
        self.assertFalse(app._awesome_original_active)
        self.assert_quiet()

    def test_cycling_preserves_mix_and_stable_original_without_accumulation(self):
        app = self.app
        original = self.current_pair()
        app.make_awesome()
        app.set_awesome_amount(40.0)
        choices = [self.current_pair()]
        for _ in range(4):
            app.make_awesome()
            choices.append(self.current_pair())
            self.assertEqual(app._awesome_amount, .4)
            self.assertEqual(app.awesome_amount.get(), 40.0)
            self.assertEqual(app._awesome_undo, original)
        self.assertEqual(len(set(choices[:4])), 4)
        self.assertEqual(choices[0], choices[4])
        self.assert_quiet()

    def test_undo_resets_mix_session_and_restores_exact_original(self):
        app = self.app
        original = self.current_pair()
        app.make_awesome()
        app.set_awesome_amount(22.0)
        app.undo_awesome()
        self.assertEqual(self.current_pair(), original)
        self.assert_session_cleared()
        app.awesome_amount_scale.state.assert_called_with(['disabled'])
        app.compare_awesome()
        self.assertEqual(self.current_pair(), original)
        self.assert_quiet()

    def test_factory_recovery_resets_mix_and_all_treatment_state(self):
        app = self.app
        app.apply_pipeline(complete_pipeline())
        app.make_awesome()
        app.set_awesome_amount(18.0)
        app.restore_approved()
        self.assert_session_cleared()
        self.assertEqual(app.current(), factory())
        self.assertEqual(self.current_pair(), (FXSettings(), GenerativeSettings()))
        self.assert_quiet()

    def test_manual_effect_edit_clears_mix_and_becomes_next_original(self):
        app = self.app
        app.make_awesome()
        app.set_awesome_amount(33.0)
        manual = replace(app.effects.current(), delay=.11, delay_ms=290)
        app.effects.apply(manual)
        self.assert_session_cleared()
        self.assertEqual(app.effects.current(), manual)
        app.make_awesome()
        self.assertEqual(app._awesome_undo[0], manual)
        self.assertEqual(app._awesome_amount, 1.0)
        self.assert_quiet()

    def test_stop_then_mix_compare_and_cycle_never_rearm_or_play(self):
        app = self.app
        app.make_awesome()
        app.stop()
        app.set_awesome_amount(45.0)
        app.compare_awesome()
        app.set_awesome_amount(12.0)
        app.compare_awesome()
        app.make_awesome()
        self.assertTrue(app.live._auto_suppressed)
        self.assert_quiet()

    def test_external_save_and_quick_recall_capture_actually_auditioned_mix(self):
        app = self.app
        app.apply_pipeline(complete_pipeline())
        app.make_awesome()
        app.set_awesome_amount(35.0)
        auditioned = app.pipeline_snapshot()
        target = Path(self.directory.name) / 'My saved moss.json'
        with patch.object(ui_module.filedialog, 'asksaveasfilename', return_value=str(target)):
            app.save_pipeline()
        saved = load_pipeline(target)
        self.assertEqual(saved, replace(auditioned, name=target.stem))
        entries, warnings = app.sound_library.list()
        self.assertFalse(warnings)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0][1], saved)
        self.assertEqual(app.sound_options[app.sound_choice.get()], saved)
        app.restore_approved()
        app.sound_choice.set(next(label for label, item in app.sound_options.items() if item == saved))
        app.select_sound()
        self.assertEqual(app.pipeline_snapshot(), saved)
        self.assert_session_cleared()
        self.assert_quiet()

    def test_saving_original_side_keeps_it_in_both_file_and_sound_library(self):
        app = self.app
        app.apply_pipeline(complete_pipeline())
        original = app.pipeline_snapshot()
        app.make_awesome()
        app.set_awesome_amount(12.0)
        app.compare_awesome()
        target = Path(self.directory.name) / 'My original.json'
        with patch.object(ui_module.filedialog, 'asksaveasfilename', return_value=str(target)):
            app.save_pipeline()
        saved = load_pipeline(target)
        self.assertEqual(saved, replace(original, name=target.stem))
        entries, warnings = app.sound_library.list()
        self.assertFalse(warnings)
        self.assertEqual(entries[0][1], saved)
        self.assertTrue(app._awesome_original_active)
        self.assert_quiet()

    def test_refresh_only_updates_selector_until_a_saved_sound_is_chosen(self):
        app = self.app
        before = app.pipeline_snapshot()
        saved = complete_pipeline()
        app.sound_library.save(saved)
        app.refresh_sounds()
        self.assertEqual(app.pipeline_snapshot(), before)
        self.assertIn(saved, app.sound_options.values())
        self.assert_quiet()
        app.sound_choice.set(next(label for label, item in app.sound_options.items() if item == saved))
        app.select_sound()
        self.assertEqual(app.pipeline_snapshot(), saved)
        self.assertTrue(app.live._auto_suppressed)
        self.assert_quiet()

    def test_cancel_save_has_no_files_or_sound_changes(self):
        app = self.app
        app.make_awesome()
        app.set_awesome_amount(57.0)
        before = app.pipeline_snapshot()
        with patch.object(ui_module.filedialog, 'asksaveasfilename', return_value=''):
            app.save_pipeline()
        self.assertEqual(app.pipeline_snapshot(), before)
        self.assertEqual(app.sound_library.list(), ([], []))
        self.assertFalse(app.sound_library.directory.exists())
        self.assert_quiet()

    def test_quick_copy_failure_keeps_external_save_and_previous_library_options(self):
        app = self.app
        remembered = complete_pipeline()
        app.sound_library.save(remembered)
        app.refresh_sounds()
        options = dict(app.sound_options)
        app.make_awesome()
        app.set_awesome_amount(38.0)
        before = app.pipeline_snapshot()
        target = Path(self.directory.name) / 'External sound survived.json'
        with patch.object(ui_module.filedialog, 'asksaveasfilename', return_value=str(target)), \
                patch.object(app.sound_library, 'save', side_effect=OSError('library is read-only')):
            app.save_pipeline()
        self.assertEqual(load_pipeline(target), replace(before, name=target.stem))
        self.assertEqual(app.sound_options, options)
        self.assertEqual(app.sound_library.list()[0][0][1], remembered)
        self.assertIn('chosen file', app.status.get())
        self.assertIn('quick-recall', app.status.get())
        app.show_error.assert_not_called()
        self.assert_quiet()

    def test_invalid_active_mix_preserves_candidate_comparison_and_recall_state(self):
        app = self.app
        app.make_awesome()
        app.set_awesome_amount(38.0)
        app.compare_awesome()
        before = (app.pipeline_snapshot(), app._awesome_full, app._awesome_result,
                  app._awesome_amount, app._awesome_original_active, app.awesome_amount.get())
        for value in (-1, 101, float('nan'), False):
            with self.subTest(value=value), self.assertRaises(ValueError):
                app.set_awesome_amount(value)
            after = (app.pipeline_snapshot(), app._awesome_full, app._awesome_result,
                     app._awesome_amount, app._awesome_original_active, app.awesome_amount.get())
            self.assertEqual(after, before)
        self.assert_quiet()

    def test_failed_external_save_does_not_create_quick_copy_or_rename_sound(self):
        app = self.app
        app.make_awesome()
        before = app.pipeline_snapshot()
        target = Path(self.directory.name) / 'Unwritable sound.json'
        with patch.object(ui_module.filedialog, 'asksaveasfilename', return_value=str(target)), \
                patch.object(ui_module, 'save_pipeline', side_effect=OSError('file is read-only')), \
                patch.object(app.sound_library, 'save') as quick_copy:
            app.save_pipeline()
        quick_copy.assert_not_called()
        app.show_error.assert_called_once()
        self.assertEqual(app.pipeline_snapshot(), before)
        self.assertFalse(target.exists())
        self.assert_quiet()

    def test_recall_name_clears_after_factory_and_audible_manual_edits(self):
        app = self.app
        saved = complete_pipeline()
        app.apply_pipeline(saved)
        self.assertEqual(app.sound_choice.get(), saved.name)
        app.restore_approved()
        self.assertEqual(app.sound_choice.get(), 'Unsaved sound')
        app.apply_pipeline(saved)
        app.set_pedal_control('tone', .6)
        self.assertEqual(app.sound_choice.get(), 'Unsaved sound')
        app.apply_pipeline(saved)
        app.set_pedal_control('space', .2)
        self.assertEqual(app.sound_choice.get(), 'Unsaved sound')
        app.apply_pipeline(saved)
        app.make_awesome()
        app.set_awesome_amount(30.0)
        self.assertEqual(app.sound_choice.get(), 'Unsaved sound')
        self.assert_quiet()

    def test_external_load_sets_current_sound_name_and_complete_state(self):
        from synth_workshop.pipeline import save_pipeline
        app = self.app
        saved = complete_pipeline()
        target = Path(self.directory.name) / 'A separately named file.json'
        save_pipeline(target, saved)
        with patch.object(ui_module.filedialog, 'askopenfilename', return_value=str(target)):
            app.load_pipeline()
        self.assertEqual(app.sound_choice.get(), saved.name)
        self.assertEqual(app.pipeline_snapshot(), saved)
        self.assert_quiet()


if __name__ == '__main__':
    unittest.main()
