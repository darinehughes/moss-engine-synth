from dataclasses import asdict, replace
from unittest import TestCase
import numpy as np
from synth_workshop.loafian_pedals import LoafianPedals, DEFAULTS, BOUNDS
from synth_workshop.effects import FXSettings, StereoEffects, _Ramp
from synth_workshop.fx_format import decode_effects
from synth_workshop.pipeline import Pipeline
from synth_workshop.loafian_presets import loafian_presets
from synth_workshop.song_garden_presets import song_garden_presets
from synth_workshop.awesome_blend import scale_awesome
from synth_workshop.generative import GenerativeSettings


class LoafianPedalTests(TestCase):
    def signal(self, n=24000):
        t=np.arange(n)/48000
        return np.column_stack((.12*np.sin(2*np.pi*220*t), .10*np.sin(2*np.pi*330*t)))

    def test_each_pedal_is_audible_and_independent_of_audio_block_size(self):
        x=self.signal()
        for key in ('fold_mix','crumb_mix','willies_mix'):
            s=FXSettings(**{key:1},fold_drive=.8,crumb_bits=5,willies_hz=2)
            a=LoafianPedals(s,_Ramp).process(x)
            stage=LoafianPedals(s,_Ramp)
            b=np.concatenate([stage.process(x[i:i+127]) for i in range(0,len(x),127)])
            np.testing.assert_allclose(a,b,atol=1e-10)
            self.assertGreater(np.linalg.norm(a-x),.1)
            self.assertTrue(np.isfinite(a).all())

    def test_zero_mix_and_disabled_rack_are_exact_and_silence_stays_silent(self):
        x=self.signal()
        np.testing.assert_array_equal(LoafianPedals(FXSettings(),_Ramp).process(x),x)
        s=FXSettings(fold_mix=1,crumb_mix=1,willies_mix=1)
        np.testing.assert_array_equal(StereoEffects(s).process(x),x)
        rack=StereoEffects(replace(s,enabled=True))
        self.assertFalse(rack.process(np.zeros_like(x)).any())
        rack.process(x);rack.reset()
        self.assertFalse(rack.process(np.zeros_like(x)).any())

    def test_parameter_changes_stay_finite_bounded_and_can_return_to_exact_dry(self):
        stage=LoafianPedals(FXSettings(),_Ramp)
        x=self.signal(4800)
        for extremes in (dict((k,v[1]) for k,v in BOUNDS.items()),dict((k,v[0]) for k,v in BOUNDS.items())):
            s=FXSettings(**extremes)
            stage.set_settings(s)
            y=stage.process(x)
            self.assertTrue(np.isfinite(y).all())
            self.assertLessEqual(abs(y).max(),.23)
        np.testing.assert_array_equal(stage.process(x),x)
        rack=StereoEffects(FXSettings(enabled=True,fold_mix=1,fold_drive=1,crumb_mix=1,crumb_bits=4,willies_mix=1))
        self.assertLessEqual(abs(rack.process(np.full((10000,2),.49))).max(),10**(-6/20))

    def test_wandering_alternates_sides_without_increasing_energy(self):
        x=np.full((192000,2),.1)
        y=LoafianPedals(FXSettings(willies_mix=1,willies_hz=.25),_Ramp).process(x)
        first=np.mean(y[30000:60000]**2,axis=0)
        second=np.mean(y[126000:156000]**2,axis=0)
        self.assertGreater(first[1],first[0]*4)
        self.assertGreater(second[0],second[1]*4)
        self.assertLessEqual(abs(y).max(),.1)

    def test_prior_fx8_and_pipeline17_load_neutrally_and_new_state_roundtrips(self):
        oldfx={k:v for k,v in asdict(FXSettings()).items() if k not in DEFAULTS}
        self.assertEqual(decode_effects(oldfx,8),FXSettings())
        for key in DEFAULTS:
            with self.assertRaises(ValueError):decode_effects(dict(oldfx,**{key:DEFAULTS[key]}),8)
        p=song_garden_presets()[0].pipeline
        old=p.to_dict();old['schema_version']=17
        for key in DEFAULTS:old['effects'].pop(key)
        self.assertEqual(Pipeline.from_dict(old),p)
        new=replace(p,effects=replace(p.effects,fold_mix=.8,crumb_mix=.6,willies_mix=.7))
        self.assertEqual(Pipeline.from_dict(new.to_dict()),new)
        self.assertEqual(decode_effects(asdict(new.effects),9),new.effects)
        for key,(low,high) in BOUNDS.items():
            for bad in (True,float('nan'),float('inf'),low-.01,high+.01):
                with self.assertRaises(ValueError):FXSettings(**{key:bad})

    def test_awesome_strength_scales_new_wet_amounts_without_changing_character(self):
        s=FXSettings(enabled=True,fold_mix=.8,fold_drive=.7,crumb_mix=.6,crumb_bits=5,willies_mix=.4,willies_hz=.2)
        fx,_=scale_awesome((s,GenerativeSettings()),.5)
        self.assertEqual((fx.fold_mix,fx.crumb_mix,fx.willies_mix),(.4,.3,.2))
        self.assertEqual((fx.fold_drive,fx.crumb_bits,fx.willies_hz),(.7,5,.2))

    def test_twelve_distinct_complete_performances_with_growth_and_new_pedals(self):
        scenes=loafian_presets()
        self.assertEqual(len(scenes),12)
        self.assertEqual(len({s.name for s in scenes}),12)
        self.assertGreaterEqual(len({s.pipeline.instrument.instrument for s in scenes}),6)
        self.assertGreaterEqual(len({s.pipeline.drums.meter for s in scenes}),4)
        for scene in scenes:
            p=scene.pipeline
            self.assertEqual(Pipeline.from_dict(p.to_dict()),p)
            self.assertTrue(p.duet.enabled and p.drums.grow and p.effects.enabled)
            self.assertEqual(p.duet.behavior,'Grow a song')
            self.assertGreater(p.effects.fold_mix+p.effects.crumb_mix+p.effects.willies_mix,0)
            self.assertGreater(p.effects.comp_mix,0)
            self.assertEqual(p.duet.key,scene.preview_note%12)
        self.assertEqual(song_garden_presets()[0].name,'Hearth Unfolding')
