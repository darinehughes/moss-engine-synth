"""Bounded numerical comparisons of treatments; never play or open a device.

These checks establish measurable differences, not a claim that one sounds
better. One shared six-second 48 kHz source keeps CPU work small and comparable.
"""
from dataclasses import asdict, replace
import itertools
import math
import time
import unittest

import numpy as np

from synth_workshop.effects import FXSettings, StereoEffects
from synth_workshop.engine import NoteEvent, PEAK_CEILING, SR, render
from synth_workshop.generative import GenerativeController, GenerativeSettings, make_awesome
from synth_workshop.presets import factory


def rms(audio):
    return float(np.sqrt(np.mean(np.square(audio, dtype=np.float64))))


def metrics(audio, dry):
    wet = audio.astype(np.float64)-dry
    energy = np.mean(wet*wet, axis=1)
    power = np.mean(np.abs(np.fft.rfft(wet, axis=0))**2, axis=1)
    frequencies = np.fft.rfftfreq(len(wet), 1/SR)
    return {
        'peak_dbfs': 20*math.log10(max(float(np.max(np.abs(audio))), 1e-12)),
        'wet_rms_relative_to_dry': rms(wet)/rms(dry),
        'tail_rms_after_2s': rms(audio[2*SR:]),
        'wet_energy_centroid_seconds': float(np.dot(np.arange(len(wet))/SR, energy)/energy.sum()),
        'wet_spectral_centroid_hz': float(np.dot(frequencies, power)/power.sum()),
        'wet_energy_above_1200hz_fraction': float(power[frequencies >= 1200].sum()/power.sum()),
        'wet_side_to_mid_rms': rms((wet[:, 0]-wet[:, 1])*.5)/max(rms((wet[:, 0]+wet[:, 1])*.5), 1e-12),
    }


def transition_spectrum(audio, dry, window):
    wet = (audio[window]-dry[window]).astype(np.float64)
    spectrum = np.fft.rfft(wet*np.hanning(len(wet))[:, None], axis=0)
    power = np.mean(np.abs(spectrum)**2, axis=1)
    frequency = np.fft.rfftfreq(len(wet), 1/SR)
    return {'wet_centroid_hz': float(np.dot(frequency, power)/power.sum()),
            'wet_power_above_1500_fraction': float(power[frequency >= 1500].sum()/power.sum()),
            'wet_power_above_3000_fraction': float(power[frequency >= 3000].sum()/power.sum())}


class AwesomeAudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        started = time.process_time()
        cls.base = FXSettings(enabled=True)
        cls.controls = GenerativeSettings()  # Includes the normal feedback lock.
        controller = GenerativeController(threaded=False)
        cls.snapshot = controller.snapshot()
        controller.close()
        phrase = (NoteEvent(60, 0, .32, 80), NoteEvent(67, .28, .28, 80),
                  NoteEvent(64, .59, .33, 80), NoteEvent(72, .91, .3, 80))
        original = render(factory().changed(room=0, output_db=-18), phrase).audio
        cls.dry = np.zeros((6*SR, 2), dtype=np.float32)
        cls.dry[:len(original)] = original
        cls.settings, cls.audio, cls.classic_recipes, cls.report = {}, {}, {}, {
            'sample_rate': SR, 'frames': len(cls.dry), 'channels': 2,
            'source': 'Original Python marimba, four notes, velocity 80, room 0, fixed -18 dB output',
            'default_feedback_lock': True, 'comparisons': {},
            'scope': 'Numerical checks only; no device, playback, listening judgment, or loudness normalization.',
        }
        # Exact static proposal used by the former balanced/idle Make Awesome.
        old = replace(cls.base, reverb=.38, delay=.22, tone_hz=4275)
        proposals = [('Default enabled FX', cls.base), ('Former balanced tweak', old)]
        for variation, name in enumerate(('Moss Bloom', 'Prism Pulse', 'Deep Drift', 'Orbit')):
            proposal, _, explanation = make_awesome(cls.base, cls.controls, cls.snapshot, False,
                                                     bpm=96, variation=variation)
            assert explanation.startswith(name + ':')
            proposals.append((name, proposal))
        for name, proposal in proposals:
            processor = StereoEffects(proposal)
            audio = processor.process(cls.dry)
            cls.settings[name], cls.audio[name] = proposal, audio
            cls.report['comparisons'][name] = dict(metrics(audio, cls.dry), settings=asdict(proposal),
                                                  peak_guard_used=processor.last_peak_limited)
        baseline = cls.audio['Default enabled FX']
        cls.report['former_tweak_rms_difference_relative_to_dry'] = rms(cls.audio['Former balanced tweak']-baseline)/rms(cls.dry)
        for name in ('Moss Bloom', 'Prism Pulse', 'Deep Drift', 'Orbit'):
            cls.report['comparisons'][name]['difference_from_default_relative_to_dry'] = rms(cls.audio[name]-baseline)/rms(cls.dry)
            classic = StereoEffects(replace(cls.settings[name], stereo_spread=0)).process(cls.dry)
            cls.classic_recipes[name] = classic
            cls.report['comparisons'][name]['spatial_difference_relative_to_dry'] = rms(cls.audio[name]-classic)/rms(cls.dry)

        # A live time/decay change is measured separately from recipe quality.
        split = round(.7*SR)
        changed = replace(cls.base, delay_ms=625, decay_seconds=8)
        processor = StereoEffects(cls.base)
        before = processor.process(cls.dry[:split])
        processor.set_settings(changed)
        transitioned = np.concatenate((before, processor.process(cls.dry[split:])))
        window = slice(split-1, split+round(.025*SR))
        reference_step = float(np.max(np.abs(np.diff(baseline[window], axis=0))))
        transition_step = float(np.max(np.abs(np.diff(transitioned[window], axis=0))))
        cls.transition_audio = transitioned
        cls.report['live_transition_375_to_625ms'] = {
            'comparison_window_ms': 25,
            'reference_max_adjacent_sample_change': reference_step,
            'transition_max_adjacent_sample_change': transition_step,
            'adjacent_change_ratio': transition_step/reference_step,
            'ramp_rms_difference_relative_to_dry': rms(transitioned[window]-baseline[window])/rms(cls.dry),
        }
        spectral_window = slice(split, split+round(.025*SR))
        cls.report['live_transition_spectral_check'] = {
            'reference': transition_spectrum(baseline, cls.dry, spectral_window),
            'transition': transition_spectrum(transitioned, cls.dry, spectral_window),
        }
        cls.report['cpu_seconds_for_shared_render'] = time.process_time()-started

    def test_recipes_are_distinct_and_more_than_the_former_small_tweak(self):
        names = ('Moss Bloom', 'Prism Pulse', 'Deep Drift', 'Orbit')
        old_delta = self.report['former_tweak_rms_difference_relative_to_dry']
        for name in names:
            self.assertGreater(self.report['comparisons'][name]['difference_from_default_relative_to_dry'], 2*old_delta)
        for left, right in itertools.combinations(names, 2):
            self.assertGreater(rms(self.audio[left]-self.audio[right])/rms(self.dry), .025)
        tails = [self.report['comparisons'][name]['tail_rms_after_2s'] for name in names]
        times = [self.report['comparisons'][name]['wet_energy_centroid_seconds'] for name in names]
        tones = [self.report['comparisons'][name]['wet_energy_above_1200hz_fraction'] for name in names]
        self.assertGreater(max(tails)/min(tails), 1.5)
        self.assertGreater(max(times)-min(times), .1)
        self.assertGreater(max(tones)-min(tones), .0001)

    def test_all_outputs_are_finite_conservative_and_complete_stereo_frames(self):
        for name, audio in (*self.audio.items(), ('Live transition', self.transition_audio)):
            with self.subTest(treatment=name):
                self.assertEqual(audio.shape, (6*48000, 2))
                self.assertEqual(audio.dtype, np.float32)
                self.assertEqual(audio.nbytes % 8, 0)
                self.assertTrue(np.isfinite(audio).all())
                self.assertLessEqual(float(np.max(np.abs(audio))), PEAK_CEILING)
        self.assertFalse(any(row['peak_guard_used'] for row in self.report['comparisons'].values()))

    def test_new_spatial_rhythm_is_measurable_beyond_recipe_parameter_changes(self):
        for name in ('Moss Bloom', 'Prism Pulse', 'Deep Drift', 'Orbit'):
            with self.subTest(treatment=name):
                metrics = self.report['comparisons'][name]
                self.assertGreater(metrics['spatial_difference_relative_to_dry'], .03)
                self.assertGreater(metrics['wet_side_to_mid_rms'], .15)
                # Disabling echo spread no longer makes a mono reference: the
                # full treatment also has stereo tremolo, drift and unequal taps.
                # Require audible stereo energy, not monotonically greater width.
                self.assertGreater(rms(self.audio[name][:, 0]-self.audio[name][:, 1]),
                                   .02*rms(self.dry))

    def test_live_delay_change_does_not_sweep_marimba_echo_into_high_frequencies(self):
        spectral = self.report['live_transition_spectral_check']
        self.assertLess(spectral['transition']['wet_power_above_1500_fraction'], .02)
        self.assertLess(spectral['transition']['wet_power_above_3000_fraction'], .01)
        self.assertLess(self.report['live_transition_375_to_625ms']['adjacent_change_ratio'], 1.5)

    def test_bypass_recovery_is_exact_and_flushes_strong_tails(self):
        probe = self.dry[:round(.9*SR)]
        zero = np.zeros((4096, 2), dtype=np.float32)
        for name in ('Moss Bloom', 'Prism Pulse', 'Deep Drift', 'Orbit'):
            processor = StereoEffects(self.settings[name])
            processor.process(probe)
            processor.set_settings(replace(self.settings[name], enabled=False))
            np.testing.assert_array_equal(processor.process(probe), probe)
            processor.set_settings(self.settings[name])
            np.testing.assert_array_equal(processor.process(zero), zero)

    def test_locks_preserve_complete_effect_families_for_each_variant(self):
        base = FXSettings(enabled=True, reverb=.27, decay_seconds=2.3, delay=.19,
                          delay_ms=333, tone_hz=3600, feedback=.31, noise_cut_db=-68)
        groups = {'lock_reverb': ('reverb', 'decay_seconds'),
                  'lock_delay': ('delay', 'delay_ms', 'stereo_spread', 'echo_pattern'),
                  'lock_tone': ('tone_hz',), 'lock_feedback': ('feedback',)}
        for lock, fields in groups.items():
            settings = replace(GenerativeSettings(lock_feedback=False), **{lock: True})
            for variation in range(4):
                proposed, _, _ = make_awesome(base, settings, self.snapshot, False, bpm=137, variation=variation)
                for field in fields:
                    self.assertEqual(getattr(proposed, field), getattr(base, field))
                self.assertEqual(proposed.enabled, base.enabled)
                self.assertEqual(proposed.noise_cut_db, base.noise_cut_db)


if __name__ == '__main__':
    unittest.main()
