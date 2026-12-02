from synth_workshop.loafian_pedals import DEFAULTS as LOAFIAN_DEFAULTS
from synth_workshop.ambient_pedals import DEFAULTS as AMBIENT_DEFAULTS
from dataclasses import asdict,replace
import unittest
import numpy as np
from synth_workshop.effects import FXSettings,StereoEffects,_Ramp
from synth_workshop.playful_pedals import PlayfulPedals,DEFAULTS,BOUNDS
from synth_workshop.fx_format import decode_effects
from synth_workshop.first_light import first_light_presets
from synth_workshop.pipeline import Pipeline
from synth_workshop.compressor import Compressor,RECIPES


class PlayfulTests(unittest.TestCase):
    def test_partition_reset_bypass_and_signal_change(self):
        t=np.arange(24000)/48000;x=np.column_stack((.12*np.sin(t*220*2*np.pi),.1*np.sin(t*330*2*np.pi)))
        for settings in (FXSettings(chorus_mix=.8),FXSettings(ring_mix=.8),FXSettings(chorus_mix=1,ring_mix=1)):
            a=PlayfulPedals(settings,_Ramp);expected=a.process(x)
            b=PlayfulPedals(settings,_Ramp)
            actual=np.concatenate([b.process(x[i:i+127]) for i in range(0,len(x),127)])
            np.testing.assert_allclose(actual,expected,atol=1e-10)
            self.assertGreater(np.linalg.norm(expected-x),.1)
            self.assertLessEqual(abs(expected).max(),abs(x).max()+1e-12)
        np.testing.assert_array_equal(PlayfulPedals(FXSettings(),_Ramp).process(x),x)
        rack=StereoEffects(FXSettings(enabled=True,chorus_mix=1,ring_mix=.5))
        rack.process(x);rack.reset();self.assertFalse(rack.process(np.zeros_like(x)).any())

    def test_migration_recall_and_validation(self):
        old=asdict(FXSettings(enabled=True));old={k:v for k,v in old.items() if k not in (DEFAULTS | AMBIENT_DEFAULTS | LOAFIAN_DEFAULTS)}
        self.assertEqual(decode_effects(old,6),FXSettings(enabled=True))
        p=first_light_presets()[0].pipeline
        self.assertEqual(Pipeline.from_dict(p.to_dict()),p)
        previous=p.to_dict();previous['schema_version']=14; previous.pop('output_gain_db',None)
        for k in DEFAULTS | AMBIENT_DEFAULTS | LOAFIAN_DEFAULTS:previous['effects'].pop(k)
        loaded=Pipeline.from_dict(previous)
        self.assertEqual(loaded.effects.chorus_mix,0)
        for k,(lo,hi) in BOUNDS.items():
            for bad in (True,float('nan'),lo-.01,hi+.01):
                with self.assertRaises(ValueError):FXSettings(**{k:bad})
        for k in DEFAULTS:
            with self.assertRaises(ValueError):decode_effects(dict(old,**{k:DEFAULTS[k]}),6)

    def test_feather_touch_raises_quiet_notes_and_retains_dynamics(self):
        old=FXSettings(comp_mix=.5,comp_threshold_db=-32,comp_ratio=2.5,comp_attack_ms=18,comp_release_ms=260,comp_makeup_db=2)
        new=replace(old,**RECIPES['Feather Touch'])
        def energy(settings,level):
            t=np.arange(24000);x=np.repeat((level*np.sin(t*.04))[:,None],2,axis=1)
            c=Compressor(settings,_Ramp);y=np.concatenate([c.process(x[i:i+512]) for i in range(0,len(x),512)])
            return np.sqrt(np.mean(y[4800:]**2))
        quiet=energy(new,.01);loud=energy(new,.15)
        self.assertGreater(quiet/energy(old,.01),1.3)
        self.assertGreater(loud,quiet)
        self.assertLess(loud/quiet,energy(old,.15)/energy(old,.01))
