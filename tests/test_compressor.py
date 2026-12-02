from synth_workshop.fx_format import _LOAFIAN_DEFAULTS
from synth_workshop.fx_format import _PLAYFUL_DEFAULTS, _AMBIENT_DEFAULTS
from synth_workshop.fx_format import _DREAM_DEFAULTS
"""Compressor transfer, time constants, stereo image, recall and silent controls."""
from dataclasses import asdict,replace
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from unittest import TestCase
from unittest.mock import Mock,patch
import numpy as np
from synth_workshop.compressor import Compressor,DEFAULTS,BOUNDS,RECIPES,reduction_curve
from synth_workshop.effects import FXSettings,StereoEffects,_Ramp
from synth_workshop.fx_format import decode_effects,FX_FORMAT_VERSION
from synth_workshop.effects_panel import EffectsPanel
from synth_workshop.pipeline import Pipeline,save_pipeline,load_pipeline
from synth_workshop.factory_sounds import factory_sounds
from synth_workshop.generative import GenerativeSettings
from synth_workshop.awesome_blend import scale_awesome
from synth_workshop.engine import SR,PEAK_CEILING


def processed(engine,audio,size=480):
    return np.concatenate([engine.process(audio[i:i+size]) for i in range(0,len(audio),size)])


class CompressorDSPTests(TestCase):
    def test_gain_curve_ratio_and_continuous_soft_knee(self):
        levels=np.array([-48.,-30.,-24.,-18.,-12.])
        np.testing.assert_array_equal(reduction_curve(levels,-24.,4.,0.),[0,0,0,4.5,9])
        self.assertEqual(reduction_curve(np.array([-24.]),-24.,4.,8.)[0],.75)
        for boundary in (-28.,-20.):
            curve=reduction_curve(np.array([boundary-1e-7,boundary,boundary+1e-7]),-24.,4.,8.)
            self.assertLess(np.ptp(curve),2e-7)

    def test_constant_level_converges_to_specified_ratio(self):
        settings=FXSettings(comp_mix=1.,comp_threshold_db=-30.,comp_ratio=4.,comp_knee_db=0.,comp_attack_ms=2.)
        source=np.full((SR//2,2),.1)
        engine=Compressor(settings,_Ramp);out=processed(engine,source)
        reduction=20*np.log10(.1/out[-1,0])
        self.assertAlmostEqual(reduction,7.5,places=10)
        self.assertAlmostEqual(engine.gain_reduction_db,7.5,places=10)

    def test_attack_release_are_time_constants_in_gain_domain(self):
        settings=FXSettings(comp_mix=1.,comp_threshold_db=-30.,comp_ratio=2.,comp_attack_ms=10.,comp_release_ms=100.,comp_knee_db=0.)
        engine=Compressor(settings,_Ramp)
        engine.process(np.full((480,2),.1))
        expected=5*(1-np.exp(-1))
        self.assertAlmostEqual(engine.envelope,expected,places=10)
        processed(engine,np.zeros((4800,2)))
        self.assertAlmostEqual(engine.envelope,expected*np.exp(-1),places=10)

    def test_stereo_link_parallel_mix_and_makeup(self):
        source=np.tile([.1,-.025],(SR//2,1))
        settings=FXSettings(comp_mix=1.,comp_threshold_db=-30.,comp_ratio=4.,comp_knee_db=0.)
        wet=processed(Compressor(settings,_Ramp),source)
        np.testing.assert_array_equal(wet[:,0],-4*wet[:,1])
        half=processed(Compressor(replace(settings,comp_mix=.5),_Ramp),source)
        np.testing.assert_allclose(half,(source+wet)*.5,atol=1e-14)
        made=processed(Compressor(replace(settings,comp_makeup_db=6),_Ramp),source)
        np.testing.assert_allclose(made[1000:],wet[1000:]*10**(.3),atol=1e-14)

    def test_bypass_unity_ratio_and_silence_have_no_latency_or_injected_signal(self):
        source=np.random.default_rng(15).uniform(-.2,.2,(3200,2))
        for settings in (FXSettings(),FXSettings(comp_mix=1,comp_ratio=1)):
            np.testing.assert_array_equal(processed(Compressor(settings,_Ramp),source),source)
        for recipe in RECIPES.values():
            engine=Compressor(FXSettings(**recipe),_Ramp)
            self.assertFalse(processed(engine,np.zeros((4800,2))).any())
        engine=Compressor(FXSettings(comp_mix=1),_Ramp)
        impulse=np.zeros((480,2));impulse[0]=.1
        self.assertNotEqual(engine.process(impulse)[0,0],0)

    def test_parameter_changes_and_bypass_are_smooth_and_partition_invariant(self):
        source=np.column_stack((.15*np.sin(np.arange(12000)*.05),.1*np.sin(np.arange(12000)*.03)))
        outputs=[]
        for size in (1,127,480,1024):
            engine=Compressor(FXSettings(comp_mix=1),_Ramp)
            first=processed(engine,source[:4000],size)
            engine.set_settings(FXSettings(**RECIPES['Bloodclaatt Comp']))
            second=processed(engine,source[4000:8000],size)
            engine.set_settings(FXSettings(comp_mix=0))
            last=processed(engine,source[8000:],size)
            np.testing.assert_array_equal(last[1000:],source[9000:])
            self.assertEqual(engine.gain_reduction_db,0)
            outputs.append(np.concatenate((first,second,last)))
        for result in outputs[1:]:np.testing.assert_allclose(result,outputs[0],atol=2e-14)

    def test_extremes_reset_and_final_guard(self):
        settings=FXSettings(enabled=True,reverb=0,delay=0,comp_mix=1,comp_threshold_db=-60,comp_ratio=20,comp_makeup_db=12,comp_attack_ms=.2,comp_release_ms=20)
        engine=StereoEffects(settings)
        source=np.full((4800,2),.4,np.float32)
        out=processed(engine,source)
        self.assertTrue(np.isfinite(out).all());self.assertLessEqual(abs(out).max(),PEAK_CEILING)
        self.assertGreater(engine.gain_reduction_db,20)
        engine.reset();self.assertEqual(engine.gain_reduction_db,0)
        self.assertFalse(engine.process(np.zeros((480,2),np.float32)).any())
        engine.set_settings(replace(settings,enabled=False))
        np.testing.assert_array_equal(engine.process(source),source)
        self.assertEqual(engine.gain_reduction_db,0)


class CompressorRecallTests(TestCase):
    def test_complete_validation_and_strict_fx_v4_migration(self):
        old={k:v for k,v in asdict(FXSettings()).items() if k not in (DEFAULTS | (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)))}
        self.assertEqual(decode_effects(old,4),FXSettings())
        self.assertEqual(set(old)&set(DEFAULTS),set())
        for name,(low,high) in BOUNDS.items():
            for value in (low-1,high+1,True,float('nan'),float('inf')):
                with self.subTest(name=name,value=value),self.assertRaises(ValueError):FXSettings(**{name:value})
            with self.assertRaises(ValueError):decode_effects(dict(old,**{name:DEFAULTS[name]}),4)
        for name in DEFAULTS:
            current=asdict(FXSettings());current.pop(name)
            with self.assertRaises(ValueError):decode_effects(current,9)

    def test_v9_sound_migration_and_new_pipeline_roundtrip(self):
        sound=factory_sounds()[0].pipeline
        old=sound.to_dict();old['schema_version']=9; old.pop('output_gain_db',None);old['duet'].pop('continuation');old['duet'].pop('behavior');old['duet'].pop('meter')
        old.pop('drums')
        for name in DEFAULTS | (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)):old['effects'].pop(name)
        self.assertEqual(Pipeline.from_dict(old),sound)
        for recipe in RECIPES.values():
            current=replace(sound,effects=replace(sound.effects,enabled=True,**recipe))
            with TemporaryDirectory() as data:
                path=Path(data)/'sound.json';save_pipeline(path,current)
                self.assertEqual(load_pipeline(path),current)
                self.assertEqual(current.to_dict()['schema_version'],18)

    def test_panel_recipe_footswitch_meter_and_fx_file_roundtrip(self):
        panel=EffectsPanel(tk.Tcl(),Mock(),Mock());panel.loading=False
        before=FXSettings(enabled=True,fuzz_mix=.25,delay=.4,reverb=.3);panel.apply(before)
        panel.compressor_recipe('Bloodclaatt Comp');chosen=panel.current()
        self.assertEqual(chosen,replace(before,**RECIPES['Bloodclaatt Comp']))
        panel.update_meter(7.24);self.assertIn('7.2 dB',panel.meter_text.get())
        panel.toggle_box(4);self.assertEqual(panel.current().comp_mix,0)
        panel.update_meter(8);self.assertIn('0.0 dB',panel.meter_text.get())
        panel.toggle_box(4);self.assertEqual(panel.current(),chosen)
        with TemporaryDirectory() as data:
            path=Path(data)/'fx.json'
            with patch('synth_workshop.effects_panel.filedialog.asksaveasfilename',return_value=str(path)):panel.save()
            panel.apply(FXSettings())
            with patch('synth_workshop.effects_panel.filedialog.askopenfilename',return_value=str(path)):panel.load()
            self.assertEqual(panel.current(),chosen)
        self.assertEqual(FX_FORMAT_VERSION,9)

    def test_awesome_blend_scales_parallel_mix_but_preserves_character(self):
        settings=FXSettings(enabled=True,**RECIPES['Bloodclaatt Comp'])
        scaled,_=scale_awesome((settings,GenerativeSettings()),.5)
        self.assertEqual(scaled.comp_mix,settings.comp_mix*.5)
        for name in DEFAULTS:
            if name!='comp_mix':self.assertEqual(getattr(settings,name),getattr(scaled,name))
