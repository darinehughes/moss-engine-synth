"""Texture journeys without windows, device access, timers, or audio playback."""
from dataclasses import asdict, replace
import math
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

from synth_workshop.effects import FXSettings
from synth_workshop.generative import GenerativeSettings
from synth_workshop.soundscapes import SOUNDSCAPES, choose_soundscape
from synth_workshop.space_journey import SpaceJourney, MOVING_FIELDS
from synth_workshop.soundscape_panel import SoundscapePanel
from synth_workshop.ui import Workshop
from test_live_panel import PanelFixture


def original_effects():
    # Distinctive timing and non-space pedals make accidental preset replacement
    # visible, including settings not used by the factory destinations.
    return FXSettings(enabled=True, reverb=.12, delay=.08, feedback=.22,
                      tone_hz=1200., delay_ms=731., delay_right_ratio=1.37,
                      echo_pattern='scatter', noise_cut_db=-63.,
                      fuzz_mix=.4, fuzz_drive=.67, fuzz_tone_hz=1700.,
                      fuzz_level_db=-13., tremolo_depth=.27, tremolo_hz=2.3,
                      tremolo_stereo=.61, comp_mix=.71, comp_ratio=4.,
                      comp_makeup_db=1.5)


class SpaceJourneyTests(unittest.TestCase):
    def test_start_is_exact_and_destination_retains_echo_rhythm_and_other_pedals(self):
        original = original_effects()
        fixed = set(asdict(original)) - set(MOVING_FIELDS)
        for name in SOUNDSCAPES:
            with self.subTest(destination=name):
                journey = SpaceJourney(original, name)
                self.assertIs(journey.at(0), original)
                destination = choose_soundscape(original, name)
                arrived = journey.at(1)
                for field in fixed:
                    self.assertEqual(getattr(arrived, field), getattr(original, field), field)
                for field in MOVING_FIELDS:
                    self.assertAlmostEqual(getattr(arrived, field), getattr(destination, field), places=9, msg=field)
                self.assertEqual(journey.start, original)

    def test_rhythm_and_non_space_pedals_stay_fixed_throughout_the_trip(self):
        original = original_effects()
        # This contract is intentionally independent of MOVING_FIELDS: extending
        # that implementation list must not quietly make an echo-time sweep pass.
        protected = ['enabled', 'delay_ms', 'delay_right_ratio', 'echo_pattern', 'noise_cut_db']
        protected += [name for name in asdict(original) if name.startswith(('fuzz_', 'tremolo_', 'comp_'))]
        for destination in SOUNDSCAPES:
            journey = SpaceJourney(original, destination)
            for position in (0., .1, .5, .9, 1.):
                actual = journey.at(position)
                for field in protected:
                    with self.subTest(destination=destination, position=position, field=field):
                        self.assertEqual(getattr(actual, field), getattr(original, field))

    def test_halfway_has_linear_amounts_and_perceptual_tone_without_accumulation(self):
        original = original_effects()
        journey = SpaceJourney(original, 'Night Lens Prism')
        destination = choose_soundscape(original, journey.destination)
        halfway = journey.at(.5)
        for field in MOVING_FIELDS:
            first, last = getattr(original, field), getattr(destination, field)
            expected = math.sqrt(first * last) if field == 'tone_hz' else (first + last) / 2
            self.assertAlmostEqual(getattr(halfway, field), expected, places=9, msg=field)
        journey.at(.9)
        journey.at(.1)
        self.assertEqual(journey.at(.5), halfway)

    def test_every_factory_pair_stays_finite_and_between_endpoints(self):
        for start in SOUNDSCAPES.values():
            for name in SOUNDSCAPES:
                journey = SpaceJourney(start, name)
                end = choose_soundscape(start, name)
                for position in (.001, .1, .5, .9, .999):
                    with self.subTest(destination=name, position=position):
                        actual = journey.at(position)
                        self.assertEqual(FXSettings(**asdict(actual)), actual)
                        for field in MOVING_FIELDS:
                            first, last = getattr(start, field), getattr(end, field)
                            value = getattr(actual, field)
                            self.assertTrue(math.isfinite(value), field)
                            self.assertGreaterEqual(value, min(first, last) - 1e-9, field)
                            self.assertLessEqual(value, max(first, last) + 1e-9, field)

    def test_rejects_unknown_destination_bypass_and_non_settings_start(self):
        for start, destination in ((FXSettings(), 'Moss Dreamwalk'),
                                   (None, 'Moss Dreamwalk'),
                                   (original_effects(), 'Missing scene')):
            with self.subTest(start=start, destination=destination), self.assertRaises(ValueError):
                SpaceJourney(start, destination)

    def test_rejects_invalid_positions_without_modifying_start(self):
        journey = SpaceJourney(original_effects(), 'Moss Dreamwalk')
        for position in (-.01, 1.01, float('nan'), float('inf'), True, False, '0.5', None):
            with self.subTest(position=position), self.assertRaises(ValueError):
                journey.at(position)
        self.assertEqual(journey.start, original_effects())

    def test_elapsed_progress_is_monotonic_eased_and_catches_up_after_a_late_tick(self):
        positions = [SpaceJourney.progress(.2, elapsed, 16.) for elapsed in (-1., 0., 1., 4., 8., 12., 16., 200.)]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(positions[:2], [.2, .2])
        self.assertAlmostEqual(positions[4], .6)
        self.assertEqual(positions[-2:], [1., 1.])
        self.assertLess(positions[2] - .2, .8 / 16)
        self.assertEqual(SpaceJourney.progress(1., 8., 16.), 1.)

    def test_progress_rejects_nonfinite_or_invalid_duration_and_start(self):
        for start, elapsed, seconds in ((-.1, 1., 16.), (1.1, 1., 16.),
                                         (False, 1., 16.), (0., float('nan'), 16.),
                                         (0., float('inf'), 16.), (0., True, 16.),
                                         (0., '1', 16.), (0., 1., 0.),
                                         (0., 1., -1.), (0., 1., float('nan')),
                                         (0., 1., float('inf')), (0., 1., True)):
            with self.subTest(start=start, elapsed=elapsed, seconds=seconds), self.assertRaises(ValueError):
                SpaceJourney.progress(start, elapsed, seconds)


class SpaceJourneyPanelTests(unittest.TestCase):
    def setUp(self):
        self.interpreter = tk.Tcl()  # Tcl variables only; never creates a Tk window.
        self.original = original_effects()
        self.state = [self.original]
        self.app = Mock()
        self.app._closing = False
        self.app.status = tk.StringVar(self.interpreter, '')
        self.app.effects.current.side_effect = lambda: self.state[0]
        self.app.effects.apply.side_effect = lambda settings: self.state.__setitem__(0, settings)
        self.app.apply_soundscape_frame.side_effect = lambda settings: self.state.__setitem__(0, settings)
        self.panel = SoundscapePanel(self.interpreter, self.app)

    def choose_start(self):
        self.panel.choice.set('Moss Dreamwalk')
        self.panel.choose()
        self.panel.destination.set('Night Lens Prism')
        return self.state[0]

    def start_at(self, timestamp=100.):
        with patch('synth_workshop.soundscape_panel.time.monotonic', return_value=timestamp):
            self.panel.start_travel()

    def writes(self):
        return self.app.effects.apply.call_count + self.app.apply_soundscape_frame.call_count

    def test_unprepared_controls_do_not_change_effects_or_start_sound(self):
        self.panel.seek('50')
        self.panel.start_travel()
        self.panel.advance(500.)
        self.panel.return_home()
        self.assertEqual(self.state[0], self.original)
        self.assertEqual(self.writes(), 0)
        self.assertFalse(self.panel._travelling)
        self.assertLessEqual(set(call[0] for call in self.app.method_calls), {'effects.current'})

    def test_manual_travel_uses_frozen_endpoints_and_does_not_start_audio(self):
        start = self.choose_start()
        journey = SpaceJourney(start, 'Night Lens Prism')
        for percent in (80., 30., 100., 30.):
            self.panel.seek(str(percent))
            self.assertEqual(self.state[0], journey.at(percent / 100))
            self.assertEqual(self.panel.travel.get(), percent)
        self.assertEqual(self.panel._before, self.original)
        self.assertEqual(set(call[0] for call in self.app.method_calls),
                         {'effects.current', 'effects.apply', 'apply_soundscape_frame'})

    def test_late_poll_arrives_once_and_does_not_keep_writing_after_completion(self):
        start = self.choose_start()
        self.start_at()
        self.panel.advance(108.)
        self.assertEqual(self.state[0], SpaceJourney(start, 'Night Lens Prism').at(.5))
        self.panel.advance(250.)
        self.assertFalse(self.panel._travelling)
        self.assertEqual(self.panel.travel.get(), 100.)
        self.assertIn('Arrived', self.panel.journey_hint.get())
        before = self.writes()
        self.panel.advance(300.)
        self.assertEqual(self.writes(), before)

    def test_pause_holds_sound_and_resume_starts_at_held_position(self):
        start = self.choose_start()
        self.start_at()
        self.panel.advance(108.)
        self.panel.pause_travel()
        held = self.state[0]
        before = self.writes()
        self.panel.advance(999.)
        self.assertEqual(self.writes(), before)
        self.assertEqual(self.state[0], held)
        self.start_at(1000.)
        self.panel.advance(1000.)
        self.assertEqual(self.state[0], held)
        self.panel.advance(1008.)
        self.assertEqual(self.state[0], SpaceJourney(start, 'Night Lens Prism').at(.75))
        self.panel.advance(1016.)
        self.assertEqual(self.panel._position, 1.)

    def test_manual_seek_pauses_automatic_travel_and_return_uses_original_start(self):
        start = self.choose_start()
        self.start_at()
        self.panel.advance(104.)
        self.panel.seek('70')
        self.assertFalse(self.panel._travelling)
        before = self.writes()
        self.panel.advance(120.)
        self.assertEqual(self.writes(), before)
        self.panel.return_home()
        self.assertEqual(self.state[0], start)
        self.assertEqual(self.panel._position, 0.)

    def test_changing_destination_rebases_on_current_texture_without_writing(self):
        self.choose_start()
        self.panel.seek('40')
        held = self.state[0]
        before = self.writes()
        self.panel.destination.set('Unlit Crown Undertow')
        self.panel.new_destination()
        self.assertEqual(self.writes(), before)
        self.assertFalse(self.panel._travelling)
        self.assertIsNone(self.panel._journey)
        self.panel.seek('50')
        self.assertEqual(self.state[0], SpaceJourney(held, 'Unlit Crown Undertow').at(.5))

    def test_external_edit_before_callback_cannot_be_overwritten_by_stale_journey(self):
        for callback in ('advance', 'seek', 'start', 'home', 'undo', 'depth'):
            with self.subTest(callback=callback):
                self.choose_start()
                self.start_at()
                self.panel.advance(104.)
                external = replace(self.original, prism=.27, delay_ms=159.)
                self.state[0] = external  # A load/edit occurred before the next refresh.
                before = self.writes()
                actions = {'advance': lambda: self.panel.advance(108.),
                           'seek': lambda: self.panel.seek('90'),
                           'start': self.panel.start_travel,
                           'home': self.panel.return_home,
                           'undo': self.panel.undo,
                           'depth': lambda: self.panel.change_depth('90')}
                actions[callback]()
                self.assertEqual(self.writes(), before)
                self.assertEqual(self.state[0], external)
                self.assertFalse(self.panel._travelling)
                self.assertIsNone(self.panel._journey)
                self.assertIsNone(self.panel._target)
                self.assertIsNone(self.panel._before)

    def test_close_guard_cancels_late_poll_without_touching_current_effects(self):
        self.choose_start()
        self.start_at()
        before = self.writes()
        held = self.state[0]
        self.app._closing = True
        self.panel.advance(108.)
        self.assertFalse(self.panel._travelling)
        self.assertEqual(self.writes(), before)
        self.assertEqual(self.state[0], held)

    def test_one_undo_after_travel_restores_original_effects(self):
        self.choose_start()
        self.start_at()
        self.panel.advance(108.)
        self.panel.undo()
        self.assertEqual(self.state[0], self.original)
        self.assertFalse(self.panel._travelling)
        self.assertIsNone(self.panel._journey)
        before = self.writes()
        self.panel.advance(200.)
        self.assertEqual(self.writes(), before)

    def test_stop_pauses_journey_before_silencing_and_preserves_midi_connection(self):
        self.choose_start()
        self.start_at()
        self.panel.advance(104.)
        workshop = Workshop.__new__(Workshop)
        workshop.playroom = SimpleNamespace(soundscapes=self.panel)
        workshop._stop_preview = Mock()
        workshop.live = Mock()
        workshop.live.silence.side_effect = lambda: self.assertFalse(self.panel._travelling)
        workshop.active_midi_notes = {(0, 60)}
        workshop.draw_keyboard = Mock()
        workshop._sync_pedal = Mock()
        workshop.status = Mock()
        held = self.state[0]
        workshop.stop()
        before = self.writes()
        self.panel.advance(200.)
        self.assertEqual(self.state[0], held)
        self.assertEqual(self.writes(), before)
        workshop.live.silence.assert_called_once()
        workshop.live.stop.assert_not_called()
        self.assertFalse(workshop.active_midi_notes)
        self.start_at(300.)
        workshop.stop(announce=False, disconnect=True)
        self.assertFalse(self.panel._travelling)
        workshop.live.stop.assert_called_once()


class SpaceJourneyGestureTests(unittest.TestCase):
    def workshop(self):
        workshop = Workshop.__new__(Workshop)
        workshop._awesome_undo = object()
        workshop._mark_sound_edited = Mock()
        workshop._clear_awesome = Mock(side_effect=lambda: setattr(workshop, '_awesome_undo', None))
        workshop._stop_preview = Mock()
        workshop._sync_pedal = Mock()
        workshop.status = Mock()
        workshop.live = Mock()
        workshop.effects = Mock()
        workshop.effects.apply.side_effect = workshop.effects_changed
        return workshop

    def test_journey_updates_base_effects_without_stopping_playback_or_rewriting_status(self):
        workshop = self.workshop()
        journey = SpaceJourney(original_effects(), 'Night Lens Prism')
        for position in (.25, .5):
            settings = journey.at(position)
            workshop.apply_soundscape_frame(settings)
            workshop.live.set_effects.assert_called_with(settings, preserve_adaptive=True)
        self.assertFalse(workshop._soundscape_gesture)
        self.assertEqual(workshop.effects.apply.call_count, 2)
        self.assertEqual(workshop._mark_sound_edited.call_count, 2)
        workshop._clear_awesome.assert_called_once()
        workshop._stop_preview.assert_not_called()
        workshop.status.set.assert_not_called()
        workshop.live.start.assert_not_called()
        workshop.live.connect.assert_not_called()

    def test_failed_frame_restores_normal_edit_behavior(self):
        workshop = self.workshop()
        workshop.effects.apply.side_effect = ValueError('edited value is invalid')
        with self.assertRaises(ValueError):
            workshop.apply_soundscape_frame(original_effects())
        self.assertFalse(workshop._soundscape_gesture)
        workshop.effects_changed(original_effects())
        workshop._stop_preview.assert_called_once()
        workshop.live.set_effects.assert_called_once_with(original_effects())
        workshop.status.set.assert_called_once()


class SpaceJourneyLiveTests(unittest.TestCase):
    def test_repeated_gestures_reach_dsp_with_learning_and_prediction_intact(self):
        # Exercise each independent FX follower as well as their combination.
        # The note plan stays enabled in every case to detect an accidental
        # learner reset when a performance control updates the editable base.
        for adaptive, predictive_fx in ((True, False), (False, True), (True, True)):
            with self.subTest(adaptive=adaptive, predictive_fx=predictive_fx), TemporaryDirectory() as folder:
                fixture = PanelFixture(folder, silent=True)
                try:
                    live = fixture.panel
                    start = choose_soundscape(original_effects(), 'Moss Dreamwalk')
                    live.set_effects(start)
                    live._render_audio(1)
                    live.set_generative(GenerativeSettings(adaptive=adaptive, predictive=True,
                                                          predictive_fx=predictive_fx,
                                                          fx_influence=1, arp_influence=1,
                                                          surprise=0))
                    for index, note in enumerate((60, 62, 64, 66, 68, 70)):
                        live.generative.observe(note, 90, index * 15000)
                    live.generative.advance(90000 - 2400)
                    learned = live.generative.process_pending()
                    self.assertEqual(learned.notes_seen, 6)
                    self.assertTrue(learned.plan.intervals)
                    if predictive_fx:
                        self.assertIn('Likely', learned.forecast)
                    live.sync_generative()
                    live._render_audio(1)
                    model = live.generative.export_model()
                    plan = live.prediction_plan
                    self.assertTrue(model['counts'])
                    self.assertEqual(live.runtime.prediction, plan)

                    workshop = Workshop.__new__(Workshop)
                    workshop.live = live
                    workshop.effects = Mock()
                    workshop.effects.apply.side_effect = workshop.effects_changed
                    workshop._awesome_undo = None
                    workshop._mark_sound_edited = Mock()
                    workshop._clear_awesome = Mock()
                    workshop._stop_preview = Mock()
                    workshop._sync_pedal = Mock()
                    workshop.status = Mock()
                    journey = SpaceJourney(start, 'Night Lens Prism')
                    for position in (.1, .25, .4, .75, 1.):
                        # Real UI ordering: consume the learner, then advance the
                        # journey, then audio consumes the sole pending target.
                        live.generative.process_pending()
                        live.sync_generative()
                        base = journey.at(position)
                        workshop.apply_soundscape_frame(base)
                        snapshot = live.generative.snapshot()
                        self.assertEqual(snapshot.base_fx, base)
                        self.assertNotEqual(snapshot.effective_fx, base)
                        self.assertEqual(live._effects_settings, base)
                        self.assertEqual(live.effective_effects, snapshot.effective_fx)
                        self.assertEqual(live._effects_pending, snapshot.effective_fx)
                        self.assertFalse(live._effects_reset)
                        self.assertFalse(live._render_audio(1).any())
                        self.assertEqual(live._effects.settings, snapshot.effective_fx)
                        self.assertEqual(live.generative.export_model(), model)
                        self.assertEqual(live.generative.snapshot().notes_seen, 6)
                        self.assertEqual(live.prediction_plan, plan)
                        self.assertEqual(live.runtime.prediction, plan)

                    workshop._stop_preview.assert_not_called()
                    workshop.status.set.assert_not_called()
                    for mocked in (fixture.list_midi, fixture.list_audio,
                                   fixture.list_winmm_audio, fixture.create_input,
                                   fixture.create_output, fixture.create_winmm_output):
                        mocked.assert_not_called()
                    self.assertIsNone(live.input)
                    self.assertIsNone(live.output)
                    self.assertFalse(fixture.root.timers)
                finally:
                    fixture.close()


if __name__ == '__main__':
    unittest.main()
