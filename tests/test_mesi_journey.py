"""Musical gesture invariants and persistence; no devices or windows."""
from dataclasses import asdict, replace
from unittest import TestCase
from synth_workshop.mesi_journey import journey
from synth_workshop.effects import FXSettings
from synth_workshop.generative import GenerativeSettings
from synth_workshop.duet import DuetSettings
from synth_workshop.pipeline import Pipeline
from synth_workshop.song_garden_presets import song_garden_presets


class JourneyTests(TestCase):
    def test_every_performance_goes_home_exactly_and_saves_the_actual_result(self):
        from synth_workshop.new_instrument_presets import new_instrument_presets
        for scene in (*song_garden_presets(),*new_instrument_presets()):
            p=scene.pipeline
            base=(p.effects,p.generative,p.duet)
            for amount in (0,.01,.33,.66,1,.5,0):
                fx,gen,duet=journey(base,amount)
                result=replace(p,effects=fx,generative=gen,duet=duet)
                self.assertEqual(Pipeline.from_dict(result.to_dict()),result)
                self.assertEqual(duet.key,p.duet.key)
                self.assertEqual(duet.output_db,p.duet.output_db)
                self.assertEqual(duet.bass_db,p.duet.bass_db)
                for name in ('delay_ms','lantern_ms','delay_right_ratio','echo_pattern','feedback',
                             'tone_hz','cathedral_seconds','decay_seconds'):
                    self.assertEqual(getattr(fx,name),getattr(p.effects,name))
                for name in asdict(fx):
                    if name.startswith('comp_'):self.assertEqual(getattr(fx,name),getattr(p.effects,name))
                self.assertEqual(gen.freeze_learning,p.generative.freeze_learning)
            self.assertIs(journey(base,0),base)
            self.assertNotEqual(journey(base,1),base)

    def test_locked_groups_and_solo_are_preserved(self):
        base=(FXSettings(),GenerativeSettings(lock_reverb=True,lock_delay=True,lock_tone=True,
                                             freeze_learning=True),DuetSettings())
        result=journey(base,1)
        self.assertEqual(result[0],base[0])
        self.assertEqual(result[2],base[2])
        self.assertFalse(result[1].predictive)
        self.assertTrue(result[1].freeze_learning)

    def test_continuous_bounded_mapping_and_invalid_input(self):
        p=song_garden_presets()[0].pipeline
        base=(p.effects,p.generative,p.duet)
        previous=journey(base,0)
        for step in range(1,101):
            current=journey(base,step/100)
            for name in ('bloom','reverse','prism','chorus_mix','willies_mix','fold_mix'):
                self.assertLess(abs(getattr(current[0],name)-getattr(previous[0],name)),.04)
            previous=current
        for invalid in (-.1,1.1,True,'1',float('nan'),float('inf')):
            with self.assertRaises(ValueError):journey(base,invalid)
