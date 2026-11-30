"""Curated atmosphere contracts; no GUI, device access, or audio playback."""
from dataclasses import asdict, FrozenInstanceError, replace
import unittest

import numpy as np

from synth_workshop.atmosphere_presets import SCENES, DESCRIPTIONS
from synth_workshop.effects import FXSettings, StereoEffects, deep_sea
from synth_workshop.engine import PEAK_CEILING
from synth_workshop.presets import factory


class AtmospherePresetTests(unittest.TestCase):
    def test_every_scene_is_complete_validated_fx_and_has_a_short_description(self):
        self.assertEqual(set(SCENES), set(DESCRIPTIONS))
        self.assertEqual(len(SCENES), 4)
        for name, settings in SCENES.items():
            with self.subTest(name=name):
                self.assertIsInstance(settings, FXSettings)
                self.assertTrue(settings.enabled)
                self.assertEqual(FXSettings(**asdict(settings)), settings)
                self.assertTrue(DESCRIPTIONS[name].strip())
                self.assertLess(len(DESCRIPTIONS[name]), 100)
                self.assertLessEqual(settings.feedback, .5)
                self.assertGreaterEqual(settings.tone_hz, 1000)

    def test_scenes_have_distinct_roles_instead_of_four_gain_variations(self):
        cathedral, current = SCENES['Moss Cathedral'], SCENES['Abyssal Current']
        air, orbit = SCENES['Night Air'], SCENES['Pale Orbit']
        self.assertEqual(len(set(SCENES.values())), 4)
        self.assertGreater(cathedral.bloom, max(current.bloom, air.bloom, orbit.bloom))
        self.assertGreater(cathedral.decay_seconds, max(current.decay_seconds, air.decay_seconds, orbit.decay_seconds))
        self.assertGreater(current.drift, max(cathedral.drift, air.drift, orbit.drift))
        self.assertLess(current.tone_hz, min(cathedral.tone_hz, air.tone_hz, orbit.tone_hz))
        self.assertGreater(air.mist, max(cathedral.mist, current.mist, orbit.mist))
        self.assertLess(air.delay, min(cathedral.delay, current.delay, orbit.delay))
        self.assertGreater(orbit.delay, max(cathedral.delay, current.delay, air.delay))
        self.assertEqual(orbit.echo_pattern, 'orbit')

    def test_factory_scenes_are_immutable_and_user_edits_create_independent_settings(self):
        original = SCENES['Moss Cathedral']
        edited = replace(original, reverb=.1, bloom=0)
        self.assertNotEqual(edited, original)
        self.assertEqual(SCENES['Moss Cathedral'], original)
        with self.assertRaises(FrozenInstanceError):
            original.reverb = .1
        with self.assertRaises(TypeError):
            SCENES['Moss Cathedral'] = edited
        with self.assertRaises(TypeError):
            DESCRIPTIONS['Moss Cathedral'] = 'Changed'

    def test_approved_voice_and_existing_deep_sea_remain_unchanged(self):
        voice = factory()
        existing = deep_sea()
        expected = FXSettings(enabled=True, reverb=.55, decay_seconds=6.0,
                              delay=.24, delay_ms=525, feedback=.48,
                              tone_hz=2400, noise_cut_db=-72)
        self.assertEqual(existing, expected)
        self.assertEqual((existing.bloom, existing.drift, existing.mist), (0, 0, 0))
        for settings in SCENES.values():
            # Applying a scene is just selecting FX data. It has no voice or
            # performance state to overwrite, and constructing it starts nothing.
            self.assertFalse(hasattr(settings, 'output_db'))
            self.assertFalse(hasattr(settings, 'instrument'))
            self.assertFalse(hasattr(settings, 'arp'))
        self.assertEqual(factory(), voice)
        self.assertEqual(deep_sea(), existing)

    def test_all_scenes_are_silent_without_input_including_mist(self):
        silence = np.zeros((2048, 2), dtype=np.float32)
        for name, settings in SCENES.items():
            with self.subTest(name=name):
                processor = StereoEffects(settings)
                for _ in range(3):
                    np.testing.assert_array_equal(processor.process(silence), silence)

    def test_all_scenes_render_complete_finite_stereo_frames_with_peak_guard(self):
        # In-memory synthesis only; an odd frame count catches incomplete-frame
        # assumptions without involving an output device or WAV file.
        signal = np.zeros((4801, 2), dtype=np.float32)
        signal[:48, 0] = .12
        signal[:48, 1] = -.08
        for name, settings in SCENES.items():
            with self.subTest(name=name):
                output = StereoEffects(settings).process(signal)
                self.assertEqual(output.shape, signal.shape)
                self.assertTrue(np.isfinite(output).all())
                self.assertLessEqual(float(np.max(np.abs(output))), PEAK_CEILING)


if __name__ == '__main__':
    unittest.main()
