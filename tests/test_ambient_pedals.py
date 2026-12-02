from synth_workshop.loafian_pedals import DEFAULTS as LOAFIAN_DEFAULTS
"""Device-free ambient DSP, old-state compatibility and preset contracts."""
from dataclasses import asdict,replace
import unittest
import numpy as np
from synth_workshop.ambient_pedals import AmbientPedals,DEFAULTS,BOUNDS
from synth_workshop.effects import FXSettings,StereoEffects,_Ramp,_DelayTaps
from synth_workshop.fx_format import decode_effects
from synth_workshop.pipeline import Pipeline
from synth_workshop.ambient_presets import ambient_presets
from synth_workshop.song_garden_presets import song_garden_presets
from synth_workshop.soundscapes import AMBIENT_SCENES,SOUNDSCAPES


class AmbientTests(unittest.TestCase):
    def render(self,settings,x,size):
        fx=AmbientPedals(settings,_Ramp,_DelayTaps)
        return np.concatenate([fx.process(x[i:i+size]) for i in range(0,len(x),size)])

    def test_tails_are_stereo_finite_and_independent_of_host_blocks(self):
        x=np.zeros((144000,2));t=np.arange(4800)/48000
        x[:4800,0]=.12*np.sin(2*np.pi*220*t);x[:4800,1]=.1*np.sin(2*np.pi*330*t)
        for fx in (FXSettings(cathedral_mix=1),FXSettings(lantern_mix=1),FXSettings(cathedral_mix=1,lantern_mix=1)):
            expected=self.render(fx,x,1024);actual=self.render(fx,x,127)
            np.testing.assert_allclose(actual,expected,atol=1e-10)
            self.assertTrue(np.isfinite(actual).all());self.assertLess(abs(actual).max(),.12)
            self.assertGreater(np.linalg.norm(actual[12000:]),.01)
            self.assertGreater(np.linalg.norm(actual[:,0]-actual[:,1]),.01)

    def test_silence_bypass_reset_and_decay(self):
        x=np.zeros((48000,2));x[1000:2000]=.08
        np.testing.assert_array_equal(self.render(FXSettings(),x,480),np.zeros_like(x))
        fx=FXSettings(enabled=True,cathedral_mix=1,cathedral_seconds=3,lantern_mix=1,lantern_ms=250)
        stage=StereoEffects(fx);stage.process(x);stage.reset()
        self.assertFalse(stage.process(np.zeros_like(x)).any())
        stage.process(x);stage.set_settings(replace(fx,enabled=False))
        np.testing.assert_array_equal(stage.process(x),x)
        y=self.render(fx,np.pad(x,((0,48000*8),(0,0))),1024)
        self.assertLess(np.linalg.norm(y[-48000:]),np.linalg.norm(y[24000:72000])*.01)

    def test_old_and_new_state_are_strict_and_recoverable(self):
        from synth_workshop.awesome_blend import scale_awesome
        from synth_workshop.generative import GenerativeSettings
        fx=FXSettings(enabled=True,cathedral_mix=.8,lantern_mix=.6)
        scaled,_=scale_awesome((fx,GenerativeSettings()),.5)
        self.assertEqual((scaled.cathedral_mix,scaled.lantern_mix),(.4,.3))
        self.assertEqual((scaled.cathedral_seconds,scaled.lantern_ms),(fx.cathedral_seconds,fx.lantern_ms))
        self.assertEqual(len(SOUNDSCAPES),12)
        for name,fx in AMBIENT_SCENES.items():self.assertEqual(SOUNDSCAPES[name],fx)
        old={k:v for k,v in asdict(FXSettings()).items() if k not in (DEFAULTS | LOAFIAN_DEFAULTS)}
        self.assertEqual(decode_effects(old,7),FXSettings())
        for name in DEFAULTS:
            with self.assertRaises(ValueError):decode_effects(dict(old,**{name:DEFAULTS[name]}),7)
        for name,(lo,hi) in BOUNDS.items():
            for value in (True,float('nan'),lo-.01,hi+.01):
                with self.assertRaises(ValueError):FXSettings(**{name:value})
        p=song_garden_presets()[0].pipeline;old=p.to_dict();old['schema_version']=16
        for name in DEFAULTS | LOAFIAN_DEFAULTS:old['effects'].pop(name)
        self.assertEqual(Pipeline.from_dict(old),p)
        for scene in ambient_presets():
            self.assertEqual(Pipeline.from_dict(scene.pipeline.to_dict()),scene.pipeline)
            self.assertGreater(scene.pipeline.effects.cathedral_mix,0)
            self.assertGreater(scene.pipeline.effects.lantern_mix,0)
            self.assertTrue(scene.pipeline.duet.enabled)
            self.assertFalse(scene.pipeline.arp.enabled)
        self.assertEqual(song_garden_presets()[0].name,'Hearth Unfolding')

    def test_live_parameter_changes_bypass_and_reenable_do_not_resurrect_tails(self):
        fx=FXSettings(cathedral_mix=1,lantern_mix=1)
        stage=AmbientPedals(fx,_Ramp,_DelayTaps)
        stage.process(np.full((48000,2),.05))
        stage.set_settings(replace(fx,cathedral_mix=0,lantern_mix=0))
        stage.process(np.zeros((2000,2)))
        self.assertFalse(stage.active)
        stage.set_settings(replace(fx,cathedral_seconds=18,lantern_ms=1400))
        self.assertFalse(stage.process(np.zeros((48000,2))).any())
