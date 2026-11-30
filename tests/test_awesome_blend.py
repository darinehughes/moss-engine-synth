"""Pure Awesome mix/control tests; no audio rendering, GUI, or devices."""
from dataclasses import asdict, replace
import unittest

from synth_workshop.awesome_blend import scale_awesome
from synth_workshop.effects import FXSettings
from synth_workshop.generative import GenerativeController, GenerativeSettings, make_awesome


class AwesomeBlendTests(unittest.TestCase):
    def setUp(self):
        self.effects = FXSettings(enabled=True, reverb=.62, delay=.4, delay_ms=312.5,
                                  feedback=.48, tone_hz=2800, decay_seconds=6.5,
                                  stereo_spread=.85, echo_pattern='cascade')
        self.settings = GenerativeSettings(adaptive=True, predictive=True, fx_influence=.72,
                                          arp_influence=.8, freeze_learning=True,
                                          lock_reverb=True, lock_delay=True, seed=1731)
        self.pair = (self.effects, self.settings)

    def test_full_is_the_exact_candidate_and_dry_is_explicit_bypass(self):
        self.assertIs(scale_awesome(self.pair, 1), self.pair)
        self.assertIs(scale_awesome(self.pair, 1.0), self.pair)
        effects, settings = scale_awesome(self.pair, 0)
        self.assertFalse(effects.enabled)
        self.assertEqual(effects.reverb, 0)
        self.assertEqual(effects.delay, 0)
        self.assertEqual(settings.fx_influence, 0)
        self.assertTrue(settings.predictive)
        self.assertTrue(settings.freeze_learning)
        self.assertEqual(settings.seed, self.settings.seed)

    def test_only_wet_gains_and_adaptive_fx_influence_scale(self):
        for amount in (.0001, .1, .25, .5, .9):
            effects, settings = scale_awesome(self.pair, amount)
            self.assertTrue(effects.enabled)
            self.assertEqual(effects.reverb, self.effects.reverb * amount)
            self.assertEqual(effects.delay, self.effects.delay * amount)
            self.assertEqual(settings.fx_influence, self.settings.fx_influence * amount)
            for field in asdict(self.effects):
                if field not in ('reverb', 'delay'):
                    self.assertEqual(getattr(effects, field), getattr(self.effects, field))
            for field in asdict(self.settings):
                if field != 'fx_influence':
                    self.assertEqual(getattr(settings, field), getattr(self.settings, field))
            # Overall manual mix scales wet levels despite automatic-edit locks.
            self.assertTrue(settings.lock_reverb and settings.lock_delay)

    def test_bypassed_candidates_stay_bypassed_and_inputs_are_unchanged(self):
        before = (asdict(self.effects), asdict(self.settings))
        bypassed = (replace(self.effects, enabled=False), self.settings)
        for amount in (0, .2, .8, 1):
            self.assertFalse(scale_awesome(bypassed, amount)[0].enabled)
            scale_awesome(self.pair, amount)
        self.assertEqual((asdict(self.effects), asdict(self.settings)), before)

    def test_scrubbing_fixed_candidate_is_repeatable_without_accumulating_mix(self):
        baseline = scale_awesome(self.pair, .4)
        for amount in (.1, .9, 0, .25, 1, .75):
            scale_awesome(self.pair, amount)
        self.assertEqual(scale_awesome(self.pair, .4), baseline)
        self.assertIs(scale_awesome(self.pair, 1), self.pair)

    def test_adaptive_wet_movement_tends_to_zero_with_mix(self):
        # Keep away from the upper clamps so proportionality can be checked
        # directly; these are settings/feature calculations, not audio renders.
        pair = (replace(self.effects, reverb=.25, delay=.15),
                replace(self.settings, freeze_learning=False, lock_reverb=False,
                        lock_delay=False, predictive=False))

        def effective(amount):
            effects, settings = scale_awesome(pair, amount)
            service = GenerativeController(settings, effects, threaded=False)
            service.configure(settings, effects)
            service.observe(48, 60, 0)
            result = service.process_pending().effective_fx
            service.close()
            return result

        full = effective(1)
        for amount in (0, .001, .1, .5):
            result = effective(amount)
            self.assertAlmostEqual(result.reverb, full.reverb * amount, places=12)
            self.assertAlmostEqual(result.delay, full.delay * amount, places=12)
            self.assertLessEqual(result.reverb, .65)
            self.assertLessEqual(result.delay, .5)
            if not amount:
                self.assertFalse(result.enabled)

    def test_maximum_adaptive_targets_remain_bounded_and_learning_is_preserved(self):
        service = GenerativeController(GenerativeSettings(adaptive=True, predictive=True),
                                       self.effects, threaded=False)
        for index, note in enumerate((48, 50, 52, 54, 56, 58)):
            service.observe(note, 72, index * 12000)
        snapshot = service.process_pending()
        memory = service.export_model()
        for variation in range(4):
            effects, settings, _ = make_awesome(self.effects, snapshot.settings, snapshot,
                                               True, variation=variation)
            for amount in (0, .01, .2, .8, 1):
                scaled_effects, scaled_settings = scale_awesome((effects, settings), amount)
                self.assertLessEqual(scaled_effects.reverb, effects.reverb)
                self.assertLessEqual(scaled_effects.delay, effects.delay)
                self.assertLessEqual(scaled_settings.fx_influence, settings.fx_influence)
                self.assertEqual(scaled_settings.seed, settings.seed)
                follower = GenerativeController(scaled_settings, scaled_effects, threaded=False)
                follower.observe(36, 1, 0)
                effective = follower.process_pending().effective_fx
                self.assertLessEqual(effective.reverb, .65)
                self.assertLessEqual(effective.delay, .5)
                # Even at a recipe near its ceiling, the potential adaptive
                # wet offset shrinks with the mix instead of surviving Dry.
                self.assertLessEqual(effective.reverb, amount * (effects.reverb + .135 * settings.fx_influence) + 1e-12)
                self.assertLessEqual(effective.delay, amount * (effects.delay + .09 * settings.fx_influence) + 1e-12)
                follower.close()
        self.assertEqual(service.export_model(), memory)
        self.assertEqual(service.snapshot(), snapshot)
        service.close()

    def test_invalid_pairs_and_amounts_are_rejected(self):
        for amount in (-.01, 1.01, True, False, float('nan'), float('inf'), '0.5', None):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                scale_awesome(self.pair, amount)
        for pair in (None, [], list(self.pair), (), (self.effects,),
                     (self.settings, self.effects), (self.effects, self.settings, 0)):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                scale_awesome(pair, .5)


if __name__ == '__main__':
    unittest.main()
