"""Walkthrough progress follows completed work; no Tk window or device access."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from synth_workshop.first_song import FirstSongGuide
from synth_workshop.moments import SongSketch, TimelineClip


FIRST = 'Keep-20261201-120000-00000001'
SECOND = 'Keep-20261201-120100-00000002'


class Variable:
    def __init__(self, root=None, value=''):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class Widget:
    def __init__(self):
        self.options = {}
        self.states = []
        self.visible = False
        self.selection = None

    def configure(self, **options):
        self.options.update(options)

    def state(self, states):
        self.states = states

    def pack(self, **options):
        self.visible = True

    def pack_forget(self):
        self.visible = False

    grid = pack
    grid_remove = pack_forget

    def selection_set(self, selected):
        self.selection = selected


class Browser:
    """An accepted save changes its model only when the worker completes."""
    def __init__(self, song):
        self.sketch = song
        self.rows = {FIRST: object(), SECOND: object()}
        self.future = None
        self._kind = None
        self._song_loaded = True
        self.status = Variable(value='Ready')
        self.search = Variable(value='old search')
        self.tree = Widget()
        self.selected = Mock()
        self.refresh = Mock()
        self.add_calls = 0
        self.proposed = None
        self.replay_song = Mock()
        self.play_part = Mock()
        self.export = Mock()

    def add(self):
        self.add_calls += 1
        self.proposed = self.sketch.with_clips((*self.sketch.clips, TimelineClip(self.tree.selection)))
        self.future, self._kind = object(), 'sketch'

    def settle_add(self, guide, error=None):
        self.future, self._kind = None, None
        if error is None:
            self.sketch = self.proposed
        guide.song_finished(error)


class FirstSongTests(unittest.TestCase):
    def setUp(self):
        self.panel = Browser(SongSketch('My song'))
        self.app = SimpleNamespace(
            moments=self.panel,
            playroom=SimpleNamespace(canvas=Mock(), performance=SimpleNamespace(choice=Variable(), load=Mock())),
            take_writer=SimpleNamespace(pending=None),
            keep_status=Variable(value='Play something first.'),
            status=Variable(),
            set_workspace=Mock(), show_page=Mock(), _fit_window=Mock(),
            silent=True, live=Mock(),
        )
        self.root = SimpleNamespace(after_idle=Mock())
        with patch('synth_workshop.first_song.tk.StringVar', Variable):
            self.guide = FirstSongGuide(self.root, self.app)
        for name in ('frame', 'primary', 'secondary', 'back_button', 'chooser', 'done'):
            setattr(self.guide, name, Widget())
        self.app.keep_that = Mock(return_value=False)

    def saved_moment(self, identifier=SECOND):
        guide = self.guide
        guide.start();guide.next()
        guide.keep_started()
        guide.keep_finished(Path(identifier), None)
        return guide

    def test_start_and_resume_preserve_work_without_loading_or_playing(self):
        original = SongSketch('Existing song', (FIRST,))
        self.panel.sketch = original
        self.guide.start()
        self.assertEqual(self.guide.step, 0)
        self.assertIs(self.panel.sketch, original)
        self.app.playroom.performance.load.assert_not_called()
        self.app.live.play_preview.assert_not_called()
        self.panel.replay_song.assert_not_called()
        self.guide.next()
        self.guide.message.set('My place in the guide')
        self.guide.hide();self.guide.start()
        self.assertEqual(self.guide.step, 1)
        self.assertEqual(self.guide.message.get(), 'My place in the guide')
        self.assertTrue(self.guide.active and self.guide.visible)
        self.app.live.play_preview.assert_not_called()

    def test_current_sound_is_silent_and_explicit_scene_choice_uses_existing_loader(self):
        self.guide.start();self.guide.choose_sound()
        self.app.playroom.performance.load.assert_not_called()
        self.guide.sound.set('Pip Answers')
        self.app.status.set('Pip Answers ready')
        self.guide.choose_sound()
        self.assertEqual(self.app.playroom.performance.choice.get(), 'Pip Answers')
        self.app.playroom.performance.load.assert_called_once_with()
        self.assertEqual(self.guide.message.get(), 'Pip Answers ready')
        self.app.live.play_preview.assert_not_called()

    def test_empty_capture_does_not_claim_a_saved_moment(self):
        self.guide.start();self.guide.next();self.guide.next()
        self.app.keep_that.assert_called_once_with()
        self.assertEqual(self.guide.step, 1)
        self.assertFalse(self.guide.awaiting_keep)
        self.assertIsNone(self.guide.moment)
        self.assertEqual(self.guide.message.get(), 'Play something first.')
        self.assertEqual(self.panel.add_calls, 0)

    def test_keep_waits_for_acknowledgement_and_failed_save_can_retry(self):
        guide = self.guide
        guide.start();guide.next()
        self.app.keep_that.side_effect = guide.keep_started
        guide.next()
        self.assertTrue(guide.awaiting_keep)
        self.assertEqual(guide.step, 2)
        self.assertIsNone(guide.moment)
        guide.next();guide.back()
        self.assertEqual(self.app.keep_that.call_count, 1)
        guide.keep_finished(None, OSError('disk unavailable'))
        self.assertFalse(guide.awaiting_keep)
        self.assertIsNone(guide.moment)
        self.assertIn('Retry', guide.message.get())
        self.assertIn('disk unavailable', guide.message.get())
        guide.next()
        self.assertTrue(guide.awaiting_keep)
        guide.keep_finished(Path(SECOND), None)
        self.assertEqual(guide.moment, SECOND)
        self.assertEqual(guide.step, 2)
        self.assertEqual(guide.primary.options['text'], 'Add to my song')
        self.assertEqual(self.panel.add_calls, 0)

    def test_unrelated_keep_completion_does_not_advance_guide(self):
        self.guide.start()
        self.guide.keep_finished(Path(SECOND), None)
        self.assertEqual(self.guide.step, 0)
        self.assertIsNone(self.guide.moment)

    def test_existing_song_is_appended_only_after_success_and_double_next_is_ignored(self):
        original = SongSketch('My established song', clips=(TimelineClip(FIRST, 100, 500, 3),))
        self.panel.sketch = original
        guide = self.saved_moment()
        guide.next();guide.next()
        self.assertTrue(guide.pending_add)
        self.assertEqual(self.panel.add_calls, 1)
        self.assertIs(self.panel.sketch, original)
        self.assertEqual(self.panel.proposed.clips, (*original.clips, TimelineClip(SECOND)))
        self.assertEqual(self.panel.proposed.name, original.name)
        self.assertEqual(guide.step, 2)
        self.panel.settle_add(guide)
        self.assertFalse(guide.pending_add)
        self.assertEqual(guide.step, 3)
        self.assertEqual(self.panel.sketch.clips[0], original.clips[0])

    def test_busy_browser_and_failed_initial_song_load_do_not_write(self):
        guide = self.saved_moment()
        self.panel.future, self.panel._kind = object(), 'scan'
        guide.next()
        self.assertEqual(self.panel.add_calls, 0)
        self.assertFalse(guide.pending_add)
        self.panel.future = None
        self.panel._song_loaded = False
        guide.next()
        self.assertEqual(self.panel.add_calls, 0)
        self.assertIn('could not be opened', guide.message.get())
        self.assertEqual(guide.step, 2)

    def test_missing_moment_refreshes_without_adding_and_existing_reference_is_not_duplicated(self):
        guide = self.saved_moment()
        del self.panel.rows[SECOND]
        guide.next()
        self.panel.refresh.assert_called_once_with(SECOND)
        self.assertEqual(self.panel.add_calls, 0)
        self.assertEqual(guide.step, 2)
        self.panel.rows[SECOND] = object()
        self.panel.sketch = SongSketch('Already arranged', (FIRST, SECOND))
        guide.next()
        self.assertEqual(guide.step, 3)
        self.assertEqual(self.panel.add_calls, 0)
        self.assertEqual(self.panel.sketch.moments, (FIRST, SECOND))

    def test_failed_song_save_preserves_previous_song_and_is_retryable(self):
        original = SongSketch('Existing', (FIRST,))
        self.panel.sketch = original
        guide = self.saved_moment();guide.next()
        self.panel.settle_add(guide, OSError('write denied'))
        self.assertIs(self.panel.sketch, original)
        self.assertFalse(guide.pending_add)
        self.assertEqual(guide.step, 2)
        self.assertIn('recording is safe', guide.message.get())
        self.assertIn('write denied', guide.message.get())
        guide.next()
        self.assertTrue(guide.pending_add)
        self.assertEqual(self.panel.add_calls, 2)

    def test_hide_resume_during_pending_save_preserves_progress(self):
        guide = self.saved_moment();guide.next();guide.hide()
        self.assertTrue(guide.pending_add)
        self.panel.settle_add(guide)
        self.assertEqual(guide.step, 3)
        self.assertFalse(guide.visible)
        guide.start()
        self.assertEqual(guide.step, 3)
        self.assertEqual(guide.moment, SECOND)
        self.assertEqual(self.panel.add_calls, 1)
        self.assertTrue(guide.visible)

    def test_empty_song_returns_to_add_step_without_claiming_completion(self):
        guide = self.saved_moment();guide.next();self.panel.settle_add(guide)
        guide.next()
        self.assertEqual(guide.step, 4)
        self.panel.sketch = self.panel.sketch.with_clips(())
        guide.finish()
        self.assertTrue(guide.active)
        self.assertEqual(guide.step, 2)
        self.assertEqual(guide.moment, SECOND)
        self.assertIn('empty', guide.message.get())
        self.panel.replay_song.assert_not_called()

    def test_pending_replay_and_export_show_actual_completion_or_error(self):
        guide = self.saved_moment();guide.next();self.panel.settle_add(guide);guide.next()
        self.panel.future, self.panel._kind = object(), 'replay'
        self.panel.status.set('Preparing replay...')
        guide.next()
        self.assertEqual(guide.pending_action, 'replay')
        self.assertEqual(guide.message.get(), 'Preparing replay...')
        self.panel.future = None
        self.panel.status.set('Replay cancelled; live playing remains ready.')
        guide.browser_finished('replay')
        self.assertIsNone(guide.pending_action)
        self.assertIn('cancelled', guide.message.get())
        self.panel.future, self.panel._kind = object(), 'export'
        self.panel.status.set('Saving your song as audio...')
        guide.extra()
        self.assertEqual(guide.pending_action, 'export')
        self.panel.future = None
        self.panel.status.set('Could not complete that action: disk full')
        guide.browser_finished('export')
        self.assertIn('disk full', guide.message.get())
        self.assertIsNone(guide.pending_action)
        guide.extra()
        self.assertIn('Export cancelled', guide.message.get())
        self.assertEqual(guide.step, 4)

    def test_silent_phrase_does_not_open_output_or_claim_recording(self):
        self.guide.start();self.guide.try_phrase()
        self.app.live.play_preview.assert_not_called()
        self.assertIn('no audio is played or recorded', self.guide.message.get())
        self.assertIsNone(self.guide.moment)
        self.assertFalse(self.guide.awaiting_keep)

