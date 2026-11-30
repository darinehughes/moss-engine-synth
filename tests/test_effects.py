"""Quiet effects regression tests; no audio/MIDI devices or windows."""
from dataclasses import replace
import unittest
import numpy as np

from synth_workshop.effects import FXSettings, StereoEffects, deep_sea
from synth_workshop.engine import SR, PEAK_CEILING


def render_chunks(effect, audio, size=512):
    return np.concatenate([effect.process(audio[i:i+size]) for i in range(0, len(audio), size)])


def impulse(seconds=2, level=.2):
    result = np.zeros((round(seconds*SR), 2), dtype=np.float32)
    result[0, 0] = level
    return result


class EffectsTests(unittest.TestCase):
    def test_bypass_exact_and_default_disabled(self):
        samples = np.random.default_rng(1).uniform(-.3, .3, (2049, 2)).astype(np.float32)
        effect = StereoEffects()
        np.testing.assert_array_equal(effect.process(samples), samples)
        self.assertFalse(effect.settings.enabled)
        self.assertEqual(effect.process(np.zeros((0, 2), np.float32)).shape, (0, 2))

    def test_silence_is_silent_and_reset_flushes_all_tails(self):
        effect = StereoEffects(deep_sea())
        zeros = np.zeros((512, 2), dtype=np.float32)
        np.testing.assert_array_equal(effect.process(zeros), zeros)
        effect.process(impulse(.1))
        self.assertGreater(float(np.max(np.abs(effect.process(np.zeros((SR, 2), np.float32))))), 0)
        effect.reset()
        np.testing.assert_array_equal(effect.process(np.zeros((SR*2, 2), np.float32)), 0)

    def test_reverb_is_stereo_diffuse_and_decays(self):
        settings = FXSettings(enabled=True, reverb=.65, delay=0, decay_seconds=.6,
                              tone_hz=16000, noise_cut_db=-90)
        result = render_chunks(StereoEffects(settings), impulse(2))
        self.assertGreater(np.count_nonzero(np.abs(result[SR//20:SR//2]) > 1e-9), SR//10)
        self.assertGreater(float(np.max(np.abs(result[:, 1]))), 1e-5)
        early = np.sqrt(np.mean(result[SR//10:SR//2]**2))
        late = np.sqrt(np.mean(result[SR:SR*2]**2))
        self.assertLess(late, early*.01)

    def test_delay_spacing_and_feedback_falloff(self):
        settings = FXSettings(enabled=True, reverb=0, delay=.5, delay_ms=100,
                              feedback=.5, tone_hz=18000, noise_cut_db=-90)
        audio = render_chunks(StereoEffects(settings), impulse(.6))[:, 0]
        # The linear-phase tone filter adds 127 frames of group delay.
        delay = round(.1*SR)
        peaks = [float(np.max(np.abs(audio[i*delay:i*delay+255]))) for i in range(1, 5)]
        self.assertGreater(peaks[0], .01)
        for a, b in zip(peaks, peaks[1:]):
            self.assertAlmostEqual(b/a, .5, places=5)

    def test_tone_reduces_high_frequency_wet_energy(self):
        count = SR
        t = np.arange(count)/SR
        samples = np.column_stack([.03*np.sin(2*np.pi*10000*t)]*2).astype(np.float32)
        base = FXSettings(enabled=True, reverb=0, delay=.5, delay_ms=100, feedback=0,
                          noise_cut_db=-90, tone_hz=18000)
        bright = render_chunks(StereoEffects(base), samples)-samples
        dark = render_chunks(StereoEffects(replace(base, tone_hz=600)), samples)-samples
        bright_power = np.mean(bright[SR//2:]**2)
        dark_power = np.mean(dark[SR//2:]**2)
        self.assertLess(dark_power, bright_power*.001)

    def test_noise_cut_only_reduces_quiet_effect_excitation(self):
        samples = np.full((SR//2, 2), 1e-4, dtype=np.float32)
        base = FXSettings(enabled=True, reverb=0, delay=.5, delay_ms=100, feedback=0,
                          tone_hz=18000, noise_cut_db=-90)
        open_wet = render_chunks(StereoEffects(base), samples)-samples
        cut_wet = render_chunks(StereoEffects(replace(base, noise_cut_db=-35)), samples)-samples
        self.assertLess(float(np.max(np.abs(cut_wet))), float(np.max(np.abs(open_wet)))*.001)
        np.testing.assert_array_equal(cut_wet[:round(.1*SR)], 0)

    def test_arbitrary_block_partition_invariance(self):
        samples = np.random.default_rng(5).uniform(-.05, .05, (SR, 2)).astype(np.float32)
        a = render_chunks(StereoEffects(deep_sea()), samples, 127)
        b = render_chunks(StereoEffects(deep_sea()), samples, 1024)
        np.testing.assert_allclose(a, b, atol=2e-8, rtol=2e-6)

    def test_static_delay_remains_sample_exact_with_previous_lookup(self):
        class PreviousStationaryLookup:
            def __init__(self, samples):
                self.samples = samples

            def read(self, history, positions):
                # The old delay ramp at rest used a floating read position and
                # interpolation. Preserve exactly those steady-delay samples.
                delayed = positions - np.full(len(positions), self.samples, dtype=np.float64)
                left = np.floor(delayed).astype(np.int64)
                fraction = (delayed - left)[:, None]
                return (history[left % len(history)] * (1 - fraction)
                        + history[(left + 1) % len(history)] * fraction)

        samples = np.random.default_rng(19).uniform(-.03, .03, (SR, 2)).astype(np.float32)
        settings = FXSettings(enabled=True, delay_ms=217, feedback=.65)
        old, current = StereoEffects(settings), StereoEffects(settings)
        old._delay_taps = PreviousStationaryLookup(round(settings.delay_ms * SR / 1000))
        np.testing.assert_array_equal(render_chunks(current, samples, 357), render_chunks(old, samples, 357))

    def test_zero_spread_is_sample_exact_with_classic_echo_return(self):
        class ClassicReturn(StereoEffects):
            def _stereo_return(self, echo, position):
                return echo

        samples = np.random.default_rng(31).uniform(-.03, .03, (SR * 2, 2)).astype(np.float32)
        settings = deep_sea()
        expected = render_chunks(ClassicReturn(settings), samples, 480)
        for pattern in ('pingpong', 'cascade', 'orbit'):
            actual = render_chunks(StereoEffects(replace(settings, echo_pattern=pattern)), samples, 480)
            np.testing.assert_array_equal(actual, expected)

    def test_stereo_patterns_have_deliberate_tempo_relative_arrivals(self):
        base = FXSettings(enabled=True, reverb=0, delay=.5, delay_ms=100,
                          feedback=0, tone_hz=18000, noise_cut_db=-90, stereo_spread=1)
        source = impulse(.4)
        source[:, 1] = source[:, 0]
        patterns = {}
        for pattern in ('pingpong', 'cascade', 'orbit'):
            result = render_chunks(StereoEffects(replace(base, echo_pattern=pattern)), source)
            # The 255-tap tone FIR adds 127 frames; each energy window covers
            # one isolated half-step arrival with no dry sound or feedback.
            peaks = []
            for ratio in (.5, 1, 1.5, 2, 2.5, 3):
                start = round(.1 * SR * ratio)
                peaks.append(np.max(np.abs(result[start:start + 255]), axis=0))
            patterns[pattern] = np.asarray(peaks)
            self.assertTrue(np.isfinite(result).all())
            self.assertLessEqual(float(np.max(np.abs(result))), PEAK_CEILING)
        ping = patterns['pingpong']
        self.assertGreater(ping[1, 0], ping[1, 1] * 9)
        self.assertGreater(ping[3, 1], .01)
        self.assertEqual(ping[3, 0], 0)
        cascade = patterns['cascade']
        self.assertGreater(cascade[0, 0], .005)
        self.assertEqual(cascade[0, 1], 0)
        self.assertGreater(cascade[2, 1], .01)
        self.assertGreater(cascade[4, 1], .01)
        orbit = patterns['orbit']
        self.assertGreater(orbit[5, 0], .01)
        self.assertEqual(orbit[5, 1], 0)
        self.assertGreater(orbit[4, 1], .01)

    def test_spatial_delay_changes_do_not_pitch_scan_and_reset_flushes(self):
        samples = np.column_stack([.02 * np.sin(2 * np.pi * 440 * np.arange(SR + 4800) / SR)] * 2).astype(np.float32)
        settings = FXSettings(enabled=True, reverb=0, delay=.5, delay_ms=375,
                              feedback=0, tone_hz=18000, noise_cut_db=-90,
                              stereo_spread=1, echo_pattern='orbit')
        reference, changed = StereoEffects(settings), StereoEffects(settings)
        reference.process(samples[:SR])
        changed.process(samples[:SR])
        changed.set_settings(replace(settings, delay_ms=625))
        # Prime all taps beyond their longest history before comparing a time
        # change; an empty future tap is silence, not a pitch sweep.
        changed.reset()
        np.testing.assert_array_equal(changed.process(np.zeros((SR * 2, 2), np.float32)), 0)
        length = SR * 3
        periodic = np.column_stack([.02 * np.sin(2 * np.pi * 440 * np.arange(length) / SR)] * 2).astype(np.float32)
        reference, changed = StereoEffects(settings), StereoEffects(settings)
        reference.process(periodic)
        changed.process(periodic)
        changed.set_settings(replace(settings, delay_ms=625))
        tail = periodic[:4800]
        np.testing.assert_allclose(changed.process(tail), reference.process(tail), rtol=0, atol=4e-9)

    def test_pattern_spread_and_timing_changes_are_partition_invariant(self):
        samples = np.random.default_rng(37).uniform(-.03, .03, (SR, 2)).astype(np.float32)
        base = FXSettings(enabled=True, stereo_spread=.8, echo_pattern='cascade', feedback=.7)
        changes = ((16000, replace(base, stereo_spread=1, echo_pattern='orbit', delay_ms=80)),
                   (16123, replace(base, stereo_spread=.5, echo_pattern='pingpong', delay_ms=900)),
                   (16555, replace(base, stereo_spread=1, echo_pattern='cascade', delay_ms=625)),
                   (24000, replace(base, stereo_spread=0, echo_pattern='orbit')))

        def capture(size):
            processor, parts, start = StereoEffects(base), [], 0
            for end, change in changes + ((len(samples), None),):
                parts.append(render_chunks(processor, samples[start:end], size))
                if change is not None:
                    processor.set_settings(change)
                start = end
            result = np.concatenate(parts)
            self.assertTrue(np.isfinite(result).all())
            self.assertLessEqual(float(np.max(np.abs(result))), PEAK_CEILING)
            return result

        expected = capture(127)
        for size in (240, 480, 960):
            np.testing.assert_allclose(capture(size), expected, atol=2e-8, rtol=2e-6)

    def test_delay_time_change_crossfades_fixed_taps_without_pitch_scan(self):
        # 375 and 625 ms differ by exactly 110 cycles at 440 Hz. Their fixed
        # taps therefore agree; a moving read head would create a strong pitch
        # sweep despite the endpoint signals matching.
        samples = np.column_stack([.025 * np.sin(2 * np.pi * 440 * np.arange(SR + 4800) / SR)] * 2).astype(np.float32)
        settings = FXSettings(enabled=True, reverb=0, delay=.5, delay_ms=375,
                              feedback=0, tone_hz=18000, noise_cut_db=-90)
        reference, changed = StereoEffects(settings), StereoEffects(settings)
        reference.process(samples[:SR])
        changed.process(samples[:SR])
        changed.set_settings(replace(settings, delay_ms=625))
        actual = changed.process(samples[SR:])
        expected = reference.process(samples[SR:])
        np.testing.assert_allclose(actual, expected, rtol=0, atol=4e-9)
        self.assertLessEqual(float(np.max(np.abs(actual))), PEAK_CEILING)

    def test_rapid_delay_retargeting_finishes_latest_target_independent_of_blocks(self):
        samples = np.random.default_rng(25).uniform(-.05, .05, (SR + 6000, 2)).astype(np.float32)
        settings = FXSettings(enabled=True, delay_ms=375, feedback=.7)
        changes = ((SR, 625), (SR + 200, 80), (SR + 500, 900),
                   (SR + 1300, 210), (SR + 2400, 100))

        def capture(size):
            effect, result, position = StereoEffects(settings), [], 0
            for end, delay in changes + ((len(samples), None),):
                if end > position:
                    result.append(render_chunks(effect, samples[position:end], size))
                if delay is not None:
                    effect.set_settings(replace(settings, delay_ms=delay))
                position = end
            self.assertEqual(effect._delay_taps.remaining, 0)
            self.assertEqual(effect._delay_taps.current, round(.1 * SR))
            self.assertEqual(effect._delay_taps.pending, effect._delay_taps.current)
            output = np.concatenate(result)
            self.assertTrue(np.isfinite(output).all())
            self.assertLessEqual(float(np.max(np.abs(output))), PEAK_CEILING)
            return output

        reference = capture(127)
        for size in (240, 480, 960):
            np.testing.assert_array_equal(capture(size), reference)

    def test_reset_during_delay_crossfade_flushes_pending_taps_and_history(self):
        settings = FXSettings(enabled=True, delay_ms=80, feedback=.7)
        effect = StereoEffects(settings)
        effect.process(impulse(.2))
        effect.set_settings(replace(settings, delay_ms=625))
        effect.process(np.zeros((200, 2), np.float32))
        effect.set_settings(replace(settings, delay_ms=900))
        effect.reset()
        self.assertEqual(effect._delay_taps.current, round(.9 * SR))
        self.assertEqual(effect._delay_taps.remaining, 0)
        np.testing.assert_array_equal(effect.process(np.zeros((SR, 2), np.float32)), 0)

    def test_changes_and_disable_do_not_restore_old_tails(self):
        effect = StereoEffects(deep_sea())
        effect.process(impulse(.2))
        effect.set_settings(FXSettings(enabled=False))
        quiet = np.zeros((512, 2), np.float32)
        np.testing.assert_array_equal(effect.process(quiet), quiet)
        effect.set_settings(deep_sea())
        np.testing.assert_array_equal(effect.process(np.zeros((SR, 2), np.float32)), 0)
        effect.set_settings(replace(deep_sea(), delay_ms=80, tone_hz=18000, feedback=.7))
        output = effect.process(impulse(.3))
        self.assertTrue(np.isfinite(output).all())

    def test_extremes_are_finite_and_bounded(self):
        settings = FXSettings(enabled=True, reverb=.65, delay=.5, delay_ms=80,
                              feedback=.7, tone_hz=300, noise_cut_db=-90, decay_seconds=8)
        audio = np.full((SR*2, 2), .5, dtype=np.float32)
        output = render_chunks(StereoEffects(settings), audio)
        self.assertTrue(np.isfinite(output).all())
        self.assertLessEqual(float(np.max(np.abs(output))), PEAK_CEILING)
        self.assertEqual(output.dtype, np.float32)

    def test_stereo_patterns_stay_bounded_at_maximum_feedback_and_input(self):
        base = FXSettings(enabled=True, reverb=.65, delay=.5, delay_ms=80,
                          feedback=.7, tone_hz=18000, noise_cut_db=-90,
                          decay_seconds=8, stereo_spread=1)
        audio = np.full((SR, 2), .5, dtype=np.float32)
        for pattern in ('pingpong', 'cascade', 'orbit'):
            effect = StereoEffects(replace(base, echo_pattern=pattern))
            output = effect.process(audio)
            self.assertTrue(np.isfinite(output).all())
            self.assertLessEqual(float(np.max(np.abs(output))), PEAK_CEILING)
            self.assertTrue(effect.last_peak_limited)

    def test_invalid_settings_and_samples_are_rejected(self):
        for kwargs in ({'enabled': 1}, {'feedback': .91}, {'reverb': .7}, {'delay': -.1},
                       {'tone_hz': 299}, {'delay_ms': 2401}, {'noise_cut_db': -100},
                       {'decay_seconds': float('nan')}, {'delay_ms': True}):
            with self.assertRaises(ValueError):
                FXSettings(**kwargs)
        for kwargs in ({'stereo_spread': -1}, {'stereo_spread': 1.01},
                       {'stereo_spread': float('nan')}, {'stereo_spread': True},
                       {'echo_pattern': 'shimmer'}, {'echo_pattern': None}):
            with self.assertRaises(ValueError):
                FXSettings(**kwargs)
        effect = StereoEffects()
        for audio in (np.zeros(2), np.zeros((10, 1)), np.ones((10, 2), dtype=int),
                      np.full((10, 2), np.nan)):
            with self.assertRaises(ValueError):
                effect.process(audio)


if __name__ == '__main__':
    unittest.main(verbosity=2)
