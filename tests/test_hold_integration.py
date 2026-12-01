"""Held-space lifecycle at fake live-device boundaries; never plays audio."""
from dataclasses import FrozenInstanceError, asdict, replace
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

import numpy as np

from synth_workshop.effects import FXSettings, StereoEffects
from synth_workshop.engine import SR
from synth_workshop.midi_runtime import MidiRuntime
from synth_workshop.moments import ReplayClip
from synth_workshop.presets import factory
from synth_workshop.soundscape_panel import SoundscapePanel
from synth_workshop.space_hold import MIN_HISTORY_FRAMES, RECENT_FRAMES
from synth_workshop.space_journey import SpaceJourney
from test_live_panel import PanelFixture, Variable


def tone(frames, offset=0):
    position = np.arange(offset, offset + frames) / SR
    return np.column_stack((.12 * np.sin(2 * np.pi * 220 * position),
                            .10 * np.sin(2 * np.pi * 330 * position))).astype(np.float32)


class HoldIntegrationTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.fixture = PanelFixture(folder.name, silent=True)
        self.addCleanup(self.fixture.close)
        self.panel = self.fixture.panel
        # A non-null output represents an already running audio owner, but has
        # no device or thread. Tests explicitly execute its render blocks.
        self.output = Mock(diagnostics={})
        self.dry_fx = FXSettings(enabled=True, reverb=0, delay=0, feedback=0)

    def assert_no_devices(self):
        for mocked in (self.fixture.list_midi, self.fixture.list_audio,
                       self.fixture.list_winmm_audio, self.fixture.create_input,
                       self.fixture.create_output, self.fixture.create_winmm_output):
            mocked.assert_not_called()
        self.assertFalse(self.fixture.root.timers)

    def prime(self, *, running=True):
        self.panel.output = self.output if running else None
        self.panel.set_effects(self.dry_fx)
        self.panel._render_audio(1)
        # Feed the DSP on its test audio-owner thread, without touching a sound
        # device or opening a stream merely to make history available.
        self.panel._effects.process(tone(MIN_HISTORY_FRAMES + 1024))
        self.assertTrue(self.panel.held_space_status.ready)

    def held(self):
        self.prime()
        self.assertTrue(self.panel.capture_space())
        self.panel._render_audio(257)
        self.assertTrue(self.panel.held_space_status.held)

    def render(self, frames, block=512):
        parts = []
        while frames:
            count = min(frames, block)
            parts.append(self.panel._render_audio(count))
            frames -= count
        return np.concatenate(parts)

    def test_inactive_default_stream_matches_existing_instrument_sample_for_sample(self):
        reference = MidiRuntime(factory())
        for owner in (self.panel.runtime, reference):
            owner.set_preview_notes([60, 64, 67], 76)
        for frames in (1, 127, 480, 1024, 257):
            np.testing.assert_array_equal(self.panel._render_audio(frames), reference.render(frames))
        for owner in (self.panel.runtime, reference):
            owner.clear_preview_notes()
        for frames in (127, 1024, 480):
            np.testing.assert_array_equal(self.panel._render_audio(frames), reference.render(frames))
        self.assertFalse(self.panel.held_space_status.held)
        self.assert_no_devices()

    def test_inactive_recorder_does_not_change_enabled_effects_output(self):
        settings = FXSettings(enabled=True, reverb=.37, delay=.28, bloom=.22,
                              reverse=.35, prism=.29, fuzz_mix=.17)
        actual, reference = StereoEffects(settings), StereoEffects(settings)
        # Remove only history recording from the reference. Its unchanged FX
        # path must produce precisely the same samples as the inactive hold.
        reference._hold = SimpleNamespace(active=False,
                                         process=lambda source, dry=None: np.zeros_like(source))
        offset = 0
        for frames in (1, 127, 480, 1024, 257, 2048):
            audio = tone(frames, offset)
            np.testing.assert_array_equal(actual.process(audio), reference.process(audio))
            offset += frames
        self.assertFalse(actual.held_space_status.held)

    def test_capture_level_and_release_are_consumed_only_by_audio_owner(self):
        self.prime()
        status = self.panel.held_space_status
        with self.assertRaises(FrozenInstanceError):
            status.held = True
        with patch.object(self.panel._effects, 'capture_space', wraps=self.panel._effects.capture_space) as capture, \
                patch.object(self.panel._effects, 'release_space', wraps=self.panel._effects.release_space) as release, \
                patch.object(self.panel._effects, 'set_held_space_level', wraps=self.panel._effects.set_held_space_level) as level:
            self.panel.set_held_space_level(.8)
            self.assertTrue(self.panel.capture_space())
            capture.assert_not_called();level.assert_not_called()
            self.assertIs(self.panel.held_space_status, status)
            self.panel._render_audio(257)
            capture.assert_called_once();level.assert_called_once_with(.8)
            self.assertTrue(self.panel.held_space_status.held)
            self.assertEqual(self.panel.held_space_status.level, .8)
            self.panel.release_space()
            release.assert_not_called()
            self.assertTrue(self.panel.held_space_status.held)
            self.panel._render_audio(257)
            release.assert_called_once()
            self.assertEqual(self.panel.held_space_status.state, 'releasing')
        self.assert_no_devices()

    def test_capture_requires_existing_output_and_never_arms_a_future_capture(self):
        self.prime(running=False)
        with patch.object(self.panel, 'ensure_output', side_effect=AssertionError('No autoplay')):
            self.assertFalse(self.panel.capture_space())
            self.assertIsNone(self.panel._hold_pending)
            self.panel.output = self.output
            self.panel._render_audio(480)
        self.assertFalse(self.panel.held_space_status.held)
        self.assert_no_devices()

    def test_empty_and_stale_history_are_not_held_when_more_notes_arrive(self):
        self.panel.output = self.output
        self.panel.set_effects(self.dry_fx)
        self.panel._render_audio(1)
        self.assertFalse(self.panel.capture_space())
        self.panel._effects.process(tone(MIN_HISTORY_FRAMES + 1024))
        self.panel._effects.process(np.zeros((RECENT_FRAMES + 1024, 2), np.float32))
        self.assertFalse(self.panel.held_space_status.ready)
        self.assertFalse(self.panel.capture_space())
        self.panel._effects.process(tone(MIN_HISTORY_FRAMES + 1024))
        self.panel._render_audio(480)
        self.assertTrue(self.panel.held_space_status.ready)
        self.assertFalse(self.panel.held_space_status.held)
        self.assertIsNone(self.panel._hold_pending)

    def test_owner_revalidates_capture_if_history_became_stale_after_ui_click(self):
        self.prime()
        self.assertTrue(self.panel.capture_space())
        # Model an in-progress audio block completing after the UI read the
        # last ready snapshot, but before the next block consumes the gesture.
        self.panel._effects.process(np.zeros((RECENT_FRAMES + 1024, 2), np.float32))
        self.panel._render_audio(480)
        self.assertFalse(self.panel.held_space_status.held)
        self.assertIsNone(self.panel._hold_pending)
        self.panel._effects.process(tone(MIN_HISTORY_FRAMES + 1024))
        self.panel._render_audio(480)
        self.assertFalse(self.panel.held_space_status.held)

    def test_release_before_pending_capture_is_consumed_cancels_it(self):
        self.prime()
        self.assertTrue(self.panel.capture_space())
        self.panel.release_space()
        self.panel._render_audio(480)
        self.assertFalse(self.panel.held_space_status.held)
        self.assertIsNone(self.panel._hold_pending)

    def test_stop_bypass_preset_load_and_audition_reset_win_pending_capture(self):
        actions = (
            ('STOP', self.panel.silence),
            ('bypass', lambda: self.panel.set_effects(replace(self.dry_fx, enabled=False))),
            ('preset load', lambda: self.panel.set_preset(factory(), reset_notes=True)),
            ('audition change', lambda: self.panel.set_duet_audition('Together')),
        )
        for name, reset in actions:
            with self.subTest(reset=name):
                self.prime()
                self.assertTrue(self.panel.capture_space())
                reset()
                self.assertFalse(self.panel.capture_space())
                with patch.object(self.panel._effects, 'capture_space', wraps=self.panel._effects.capture_space) as capture:
                    audio = self.panel._render_audio(480)
                capture.assert_not_called()
                self.assertFalse(audio.any())
                self.assertFalse(self.panel.held_space_status.held)
                self.assertFalse(self.panel.held_space_status.ready)
                self.assertIsNone(self.panel._hold_pending)

    def test_stop_clears_an_existing_bed_but_fresh_notes_still_play(self):
        self.held()
        self.assertGreater(np.max(np.abs(self.render(4800))), .001)
        self.panel.silence()
        self.assertIs(self.panel.output, self.output)
        self.assertFalse(self.panel.capture_space())
        self.assertFalse(self.render(1024).any())
        self.assertFalse(self.panel.held_space_status.held)
        self.panel.runtime.set_preview_notes([67], 82)
        self.assertGreater(np.max(np.abs(self.render(1024))), .001)
        self.assertFalse(self.panel.held_space_status.held)
        self.output.close.assert_not_called()

    def test_bypass_and_preset_load_clear_existing_bed_before_reenable(self):
        for operation in ('bypass', 'preset'):
            with self.subTest(operation=operation):
                self.held()
                if operation == 'bypass':
                    self.panel.set_effects(replace(self.dry_fx, enabled=False))
                else:
                    self.panel.set_preset(factory(), reset_notes=True)
                self.assertFalse(self.render(480).any())
                self.assertFalse(self.panel.held_space_status.held)
                self.panel.set_effects(self.dry_fx)
                self.assertFalse(self.render(480).any())
                self.assertFalse(self.panel.held_space_status.ready)

    def test_disconnect_clears_queued_capture_and_frozen_audio(self):
        self.held()
        self.panel.release_space()
        self.assertTrue(self.panel.stop())
        self.assertIsNone(self.panel.output)
        self.assertIsNone(self.panel._hold_pending)
        self.assertFalse(self.panel.held_space_status.held)
        self.assertFalse(self.panel.held_space_status.ready)
        self.assertFalse(self.panel.capture_space())
        self.assertFalse(self.panel._render_audio(480).any())
        self.output.close.assert_called_once()

    def test_journey_and_timbre_gestures_preserve_the_original_frozen_bed(self):
        self.held()
        frozen = self.panel._effects._hold._frozen.copy()
        journey = SpaceJourney(self.dry_fx, 'Night Lens Prism')
        for position in (.1, .4, .8, 1.):
            settings = journey.at(position)
            self.panel.set_effects(settings, preserve_adaptive=True)
            self.panel.set_preset(factory(), reset_notes=False)
            self.panel._render_audio(480)
            self.assertEqual(self.panel._effects.settings, settings)
            self.assertTrue(self.panel.held_space_status.held)
            np.testing.assert_array_equal(self.panel._effects._hold._frozen, frozen)
        self.assertNotIn('held', ' '.join(asdict(self.panel._effects_settings)))
        self.assert_no_devices()

    def test_release_fades_bed_away_and_does_not_capture_its_own_return(self):
        self.held()
        # Live source is silent, so after more than one history window there
        # must be no eligible recording even though the frozen return sounds.
        bed = self.render(SR + 1024)
        self.assertGreater(np.max(np.abs(bed[-1024:])), .001)
        self.panel.release_space()
        tail = self.render(6000)
        self.assertTrue(tail[:1024].any())
        self.assertFalse(tail[-512:].any())
        self.assertEqual(self.panel.held_space_status.state, 'empty')
        self.assertFalse(self.panel.capture_space())
        self.assertFalse(self.render(512).any())

    def test_keep_records_the_held_bed_exactly_as_heard(self):
        self.held()
        before = self.panel.capture.clock
        heard = self.render(9137, block=257)
        self.assertGreater(np.max(np.abs(heard)), .001)
        snapshot = self.panel.capture.snapshot()
        captured, events, missing = snapshot.materialize()
        self.assertEqual(missing, 0)
        offset = before - snapshot.start
        np.testing.assert_array_equal(captured[offset:offset + len(heard)], heard)
        self.assertFalse(events)
        self.assert_no_devices()

    def test_moment_replay_bypasses_held_bed_and_is_not_recaptured(self):
        self.held()
        self.render(512)
        before = self.panel.capture.snapshot().materialize()[0]
        frozen = self.panel._effects._hold._frozen.copy()
        stored = np.full((1024, 2), .021, np.float32)
        stored.flags.writeable = False
        self.panel.moment_replay.start((ReplayClip('test', 'Kept sound', stored),), self.panel._input_serial)
        heard = self.panel._render_audio(512)
        np.testing.assert_array_equal(heard, stored[:512])
        np.testing.assert_array_equal(self.panel.capture.snapshot().materialize()[0], before)
        np.testing.assert_array_equal(self.panel._effects._hold._frozen, frozen)
        self.assertTrue(self.panel.held_space_status.held)
        self.assert_no_devices()

    def test_level_changes_are_bounded_and_latest_target_is_owner_applied(self):
        for value in (-.1, 1.1, True, '0.5', float('nan'), float('inf')):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.panel.set_held_space_level(value)
        self.panel.set_held_space_level(.2)
        self.panel.set_held_space_level(.7)
        self.assertEqual(self.panel.held_space_level, .7)
        self.assertEqual(self.panel.held_space_status.level, .5)
        with patch.object(self.panel._effects, 'set_held_space_level', wraps=self.panel._effects.set_held_space_level) as level:
            self.panel._render_audio(1)
        level.assert_called_once_with(.7)
        self.assertEqual(self.panel.held_space_status.level, .7)
        self.assert_no_devices()

    def test_panel_hold_controls_do_not_open_output_or_change_saved_effects(self):
        interpreter = tk.Tcl()
        app = SimpleNamespace(live=self.panel, effects=Mock(), status=Variable())
        app.effects.current.return_value = FXSettings()
        controls = SoundscapePanel(interpreter, app)
        with patch.object(self.panel, 'ensure_output', side_effect=AssertionError('No autoplay')):
            controls.hold()
            self.assertIn('No sound was started', app.status.get())
            controls.change_held_level('35')
            self.assertEqual(self.panel.held_space_level, .35)
            controls.release_hold()
        app.effects.apply.assert_not_called()
        self.assertIsNone(self.panel.output)
        self.assert_no_devices()


if __name__ == '__main__':
    unittest.main()
