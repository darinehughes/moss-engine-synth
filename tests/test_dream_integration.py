"""Quiet shared-effects and export integration for the dream returns."""
from dataclasses import replace
from unittest.mock import patch
import unittest

import numpy as np

from synth_workshop.dream_trails import TAIL_SECONDS
from synth_workshop.effects import FXSettings, StereoEffects
from synth_workshop.engine import SR, PEAK_CEILING, RenderResult, NoteEvent
from synth_workshop.performance import EffectPerformance, render_performance
from synth_workshop.presets import factory
from synth_workshop.soundscapes import DREAM_SCENES
from synth_workshop.atmosphere_presets import SCENES


def process_blocks(processor, source, size):
    return np.concatenate([processor.process(source[i:i+size])
                           for i in range(0, len(source), size)])


class DreamIntegrationTests(unittest.TestCase):
    def test_zero_dream_amounts_skip_processor_and_match_previous_routing(self):
        source = np.random.default_rng(82).uniform(-.08, .08, (32003, 2)).astype(np.float32)
        settings = SCENES['Pale Orbit']
        reference = StereoEffects(settings)

        class NoDreamReturn:
            active = False

            def process(self, source):
                raise AssertionError('A neutral dream return must not run.')

        reference._dreams = NoDreamReturn()
        expected = process_blocks(reference, source, 512)
        actual = StereoEffects(settings)
        with patch.object(actual._dreams, 'process', side_effect=AssertionError('Dormant CPU work')):
            heard = process_blocks(actual, source, 512)
        np.testing.assert_array_equal(heard, expected)

    def test_dry_note_attack_is_unchanged_before_memory_arrives(self):
        source = np.zeros((18000, 2), dtype=np.float32)
        source[:4000] = np.random.default_rng(15).uniform(-.1, .1, (4000, 2))
        settings = FXSettings(enabled=True, reverb=0, delay=0, reverse=1, prism=1,
                              tone_hz=18000, noise_cut_db=-90)
        result = StereoEffects(settings).process(source)
        np.testing.assert_array_equal(result[:4800], source[:4800])
        self.assertGreater(np.max(abs(result[8000:])), .001)

    def test_bypass_is_exact_and_reenabling_cannot_revive_dream_memory(self):
        settings = DREAM_SCENES['Unlit Crown Undertow']
        effect = StereoEffects(settings)
        effect.process(np.full((30000, 2), .12, dtype=np.float32))
        effect.set_settings(replace(settings, enabled=False))
        source = np.random.default_rng(16).uniform(-.1, .1, (600, 2)).astype(np.float32)
        np.testing.assert_array_equal(effect.process(source), source)
        effect.set_settings(settings)
        self.assertFalse(effect.process(np.zeros((SR, 2), dtype=np.float32)).any())

    def test_full_soundscape_is_invariant_to_odd_audio_buffer_sizes(self):
        source = np.random.default_rng(11).uniform(-.07, .07, (35009, 2)).astype(np.float32)
        settings = DREAM_SCENES['Night Lens Prism']
        small = process_blocks(StereoEffects(settings), source, 127)
        large = process_blocks(StereoEffects(settings), source, 1024)
        np.testing.assert_allclose(small, large, rtol=2e-6, atol=2e-8)

    def test_maximum_dream_and_space_amounts_keep_the_shared_peak_ceiling(self):
        settings = FXSettings(enabled=True, reverse=1, prism=1, reverb=.65, delay=.5,
                              feedback=.9, bloom=1, drift=1, stereo_spread=1,
                              delay_ms=40, tone_hz=18000, noise_cut_db=-90)
        source = np.full((40001, 2), .49, dtype=np.float32)
        source[20000:, 1] *= -1
        effect = StereoEffects(settings)
        result = process_blocks(effect, source, 128)
        self.assertTrue(np.isfinite(result).all())
        self.assertLessEqual(np.max(abs(result)), PEAK_CEILING)
        self.assertEqual(result.shape, source.shape)

    def test_offline_export_contains_complete_dream_memory_and_finite_tail(self):
        original = np.zeros((6000, 2), dtype=np.float32)
        original[2000:5500] = .06
        settings = FXSettings(enabled=True, reverse=1, prism=1, reverb=0, delay=0,
                              feedback=0, decay_seconds=.5, tone_hz=18000,
                              noise_cut_db=-90)
        with patch('synth_workshop.performance.render',
                   return_value=RenderResult(original, -24., 0.)):
            exported = render_performance(factory(), EffectPerformance((NoteEvent(60),), settings)).audio
        self.assertGreaterEqual(len(exported), len(original)+round(TAIL_SECONDS*SR))
        self.assertGreater(np.max(abs(exported[len(original):])), .001)
        self.assertFalse(exported[len(original)+round((TAIL_SECONDS+.01)*SR):].any())
        np.testing.assert_array_equal(exported[:4800], original[:4800])
