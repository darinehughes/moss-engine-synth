"""Offline/live performance parity and FX export checks; no devices or GUI."""
from dataclasses import replace
import threading
import unittest
from unittest.mock import Mock, patch
import numpy as np

from synth_workshop.effects import FXSettings, deep_sea
from synth_workshop.engine import NoteEvent, PEAK_CEILING, RenderCancelled, SR, render
from synth_workshop.midi_runtime import ArpSettings, MidiRuntime
from synth_workshop.performance import ArpPerformance, EffectPerformance, render_performance
from synth_workshop.presets import factory


def live_capture(preset, performance, block_frames=257):
    """Drive the public live API with a different block size than offline exports."""
    runtime = MidiRuntime(preset)
    runtime.set_arp(replace(performance.settings, enabled=True, latch=False))
    runtime.set_prediction(performance.prediction)
    runtime.set_preview_notes(list(performance.notes), performance.velocity)
    music_frames = round(performance.bars*4*60/performance.settings.bpm*SR)
    blocks = []
    remaining = music_frames
    while remaining:
        count = min(block_frames, remaining)
        blocks.append(runtime.render(count))
        remaining -= count
    runtime.clear_preview_notes()
    remaining = 5*SR
    while remaining:
        count = min(block_frames, remaining)
        blocks.append(runtime.render(count))
        remaining -= count
    return np.concatenate(blocks)


class ArpPerformanceTests(unittest.TestCase):
    def test_predictive_snapshot_export_matches_live_without_worker_or_learning(self):
        from test_midi_runtime import prediction_plan
        preset = factory()
        performance = ArpPerformance((60, 64, 67), ArpSettings(
            enabled=True, bpm=137, division='1/16', octaves=2), prediction=prediction_plan())
        with patch('threading.Thread', side_effect=AssertionError('Offline snapshots must not start workers')):
            offline = render_performance(preset, performance)
            live = live_capture(preset, performance, 257)
        np.testing.assert_allclose(offline.audio, live, atol=2e-7, rtol=2e-6)
        self.assertTrue(np.isfinite(offline.audio).all())
        self.assertTrue(np.all(offline.audio[-round(.1*SR):] == 0))
        self.assertLess(offline.seconds, 30)

    def test_predictive_midi_guide_and_wav_have_identical_note_gate_frames(self):
        from test_midi_runtime import FakeSynth, prediction_plan
        cases = ((ArpSettings(enabled=True, bpm=160, division='1/16', gate=.1), (.5,)),
                 (ArpSettings(enabled=True, bpm=137, gate=.95, octaves=2), (2., 2., .5)))
        for settings, rhythms in cases:
            with self.subTest(settings=settings):
                plan = prediction_plan(rhythms=rhythms)
                performance = ArpPerformance((60, 64, 67), settings, prediction=plan)
                guide = performance.midi_events()
                fake = FakeSynth()
                with patch('synth_workshop.performance.MidiRuntime', side_effect=lambda preset: MidiRuntime(preset, synth=fake)):
                    render_performance(factory(), performance)
                ons = [(event[0], event[3], event[4]) for event in fake.events if event[1] == 'on']
                offs = [(event[0], event[3]) for event in fake.events if event[1] == 'off']
                self.assertEqual(ons, [(round(e.start*SR), e.note, e.velocity) for e in guide])
                self.assertEqual(offs, [(round((e.start+e.duration)*SR), e.note) for e in guide])
                if settings.division == '1/16':
                    self.assertEqual(len(guide), 64)
                    self.assertTrue(all(0.001 <= e.duration < .05 for e in guide))
                self.assertLessEqual(max(e.start+e.duration for e in guide), 8*60/settings.bpm)

    def test_predictive_export_retains_note_limit_and_short_gate_validation(self):
        from test_midi_runtime import prediction_plan
        plan = prediction_plan(rhythms=(.5,))
        settings = ArpSettings(enabled=True, bpm=160, division='1/16', gate=.1)
        with self.assertRaisesRegex(ValueError, '64-note'):
            ArpPerformance((60,), settings, bars=4, prediction=plan).midi_events()
        with self.assertRaises(ValueError):
            NoteEvent(60, duration=.0009)
        with self.assertRaises(ValueError):
            ArpPerformance((60,), settings, prediction=object()).midi_events()

    def test_export_matches_live_notes_and_frame_clock(self):
        preset = factory()
        performance = ArpPerformance((60, 64, 67), ArpSettings(
            enabled=True, bpm=137, direction='Down', octaves=2, latch=True), bars=2)
        offline = render_performance(preset, performance)
        live = live_capture(preset, performance)
        expected_frames = round(8*60/137*SR)+5*SR
        self.assertEqual(offline.audio.shape, (expected_frames, 2))
        self.assertEqual(offline.audio.dtype, np.float32)
        self.assertTrue(np.isfinite(offline.audio).all())
        self.assertLessEqual(float(np.max(np.abs(offline.audio))), PEAK_CEILING)
        # Differing block splits may vary the last bit of overlapping float32 sums.
        np.testing.assert_allclose(offline.audio, live, atol=2e-7, rtol=2e-6)
        self.assertTrue(np.all(offline.audio[-round(.1*SR):] == 0))

    def test_longest_pad_release_and_room_finish_before_export_ends(self):
        preset = factory('pad').changed(decay=2.5, room=2)
        performance = ArpPerformance((60, 64, 67), ArpSettings(enabled=True, bpm=160, gate=.95))
        result = render_performance(preset, performance)
        self.assertTrue(np.isfinite(result.audio).all())
        self.assertGreater(float(np.max(np.abs(result.audio))), 0)
        self.assertLessEqual(float(np.max(np.abs(result.audio))), PEAK_CEILING)
        self.assertTrue(np.all(result.audio[-round(.1*SR):] == 0))
        self.assertLess(result.seconds, 30)

    def test_two_bar_midi_guide_order_tempo_and_duration(self):
        performance = ArpPerformance((60, 64, 67), ArpSettings(
            enabled=True, bpm=120, division='1/8', direction='Down', octaves=2))
        events = performance.midi_events()
        self.assertEqual(len(events), 16)
        self.assertEqual([e.note for e in events[:6]], [79, 76, 72, 67, 64, 60])
        np.testing.assert_array_equal([e.start for e in events], np.arange(16)*.25)
        self.assertTrue(all(e.duration == .1625 for e in events))
        self.assertLessEqual(max(e.start+e.duration for e in events), 4)
        self.assertLess(max(e.start+e.duration for e in events)+5, 30)

    def test_cancel_before_and_during_arp_render(self):
        performance = ArpPerformance((60,), ArpSettings(enabled=True))
        stopped = threading.Event()
        stopped.set()
        with self.assertRaises(RenderCancelled):
            render_performance(factory(), performance, stopped)
        cancel = Mock()
        cancel.is_set.side_effect = [False, True]
        with self.assertRaises(RenderCancelled):
            render_performance(factory(), performance, cancel)
        self.assertEqual(cancel.is_set.call_count, 2)

    def test_empty_or_out_of_range_performance_rejected(self):
        for notes in ((), (20,), (60, 127)):
            with self.assertRaises(ValueError):
                render_performance(factory(), ArpPerformance(notes, ArpSettings(enabled=True)))


class EffectPerformanceTests(unittest.TestCase):
    def test_disabled_effects_preserve_original_samples_exactly(self):
        preset = factory()
        events = (NoteEvent(60, duration=.5), NoteEvent(67, start=.21, duration=.5))
        original = render(preset, events)
        bypassed = render_performance(preset, EffectPerformance(events, FXSettings(enabled=False)))
        np.testing.assert_array_equal(bypassed.audio, original.audio)
        self.assertEqual(bypassed.peak_dbfs, original.peak_dbfs)
        self.assertEqual(bypassed.attenuation_db, original.attenuation_db)

    def test_enabled_effects_extend_tail_and_end_at_zero(self):
        preset = factory().changed(room=0)
        events = (NoteEvent(60, duration=.25),)
        dry = render(preset, events)
        settings = FXSettings(enabled=True, reverb=.35, decay_seconds=1.0,
                              delay=.3, delay_ms=250, feedback=.3,
                              tone_hz=4000, noise_cut_db=-80)
        wet = render_performance(preset, EffectPerformance(events, settings))
        self.assertGreater(len(wet.audio), len(dry.audio))
        self.assertEqual(wet.audio.shape[1], 2)
        self.assertEqual(wet.audio.dtype, np.float32)
        self.assertTrue(np.isfinite(wet.audio).all())
        self.assertLessEqual(float(np.max(np.abs(wet.audio))), PEAK_CEILING)
        self.assertGreater(float(np.max(np.abs(wet.audio[len(dry.audio):]))), 0)
        self.assertTrue(np.all(wet.audio[-1] == 0))
        self.assertLessEqual(wet.seconds, 30)

    def test_effects_do_not_change_midi_guide(self):
        arp = ArpPerformance((60, 64), ArpSettings(enabled=True, direction='Up & down'))
        wrapped = EffectPerformance(arp, deep_sea())
        self.assertEqual(wrapped.midi_events(), arp.midi_events())
        notes = (NoteEvent(60),)
        self.assertEqual(EffectPerformance(notes, FXSettings()).midi_events(), notes)

    def test_spatial_export_includes_late_taps_even_without_feedback(self):
        preset = factory().changed(room=0)
        events = (NoteEvent(60, duration=.1),)
        dry = render(preset, events)
        settings = FXSettings(enabled=True, reverb=0, decay_seconds=.5,
                              delay=.5, delay_ms=900, feedback=0,
                              tone_hz=18000, noise_cut_db=-90,
                              stereo_spread=1, echo_pattern='orbit')
        wet = render_performance(preset, EffectPerformance(events, settings))
        self.assertGreaterEqual(len(wet.audio), len(dry.audio) + round(2.7*SR))
        self.assertGreater(float(np.max(np.abs(wet.audio[round(2.7*SR):]))), 1e-6)
        self.assertTrue(np.isfinite(wet.audio).all())
        self.assertLessEqual(float(np.max(np.abs(wet.audio))), PEAK_CEILING)
        self.assertTrue(np.all(wet.audio[-1] == 0))

    def test_spatial_tail_still_obeys_thirty_second_limit(self):
        preset = factory().changed(room=0)
        events = (NoteEvent(60, duration=.1, start=10),)
        settings = FXSettings(enabled=True, delay_ms=900, feedback=.7,
                              stereo_spread=1, echo_pattern='cascade')
        result = render_performance(preset, EffectPerformance(events, settings))
        self.assertEqual(len(result.audio), 30*SR)
        self.assertTrue(np.all(result.audio[-1] == 0))

    def test_cancel_during_effects_tail_render(self):
        # Original one-note rendering checks twice; the next checks are FX blocks.
        cancel = Mock()
        cancel.is_set.side_effect = [False, False, False, True]
        events = EffectPerformance((NoteEvent(60, duration=.05),), FXSettings(enabled=True))
        with self.assertRaises(RenderCancelled):
            render_performance(factory(), events, cancel)
        self.assertEqual(cancel.is_set.call_count, 4)


if __name__ == '__main__':
    unittest.main(verbosity=2)
