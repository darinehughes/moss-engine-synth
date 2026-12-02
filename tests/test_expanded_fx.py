from synth_workshop.fx_format import _LOAFIAN_DEFAULTS
from synth_workshop.fx_format import _PLAYFUL_DEFAULTS, _AMBIENT_DEFAULTS
from synth_workshop.fx_format import _DREAM_DEFAULTS
from dataclasses import asdict, replace
import unittest
import numpy as np
from synth_workshop.effects import FXSettings, StereoEffects
from synth_workshop.engine import SR
from synth_workshop.fx_format import decode_effects, _PEDAL_DEFAULTS, _COMP_DEFAULTS
from synth_workshop.awesome_blend import scale_awesome
from synth_workshop.generative import GenerativeSettings


def chunks(effect, audio, block):
    return np.concatenate([effect.process(audio[i:i+block]) for i in range(0,len(audio),block)])


class ExpandedFXTests(unittest.TestCase):
    def test_complete_pipeline_and_long_right_echo_export(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from synth_workshop.pipeline import Pipeline, save_pipeline, load_pipeline
        from synth_workshop.presets import factory
        from synth_workshop.midi_runtime import ArpSettings
        from synth_workshop.performance import EffectPerformance, render_performance
        from synth_workshop.engine import NoteEvent
        settings=FXSettings(enabled=True, fuzz_mix=.4, tremolo_depth=.6, tremolo_hz=3.2,
                            delay_ms=2400, delay_right_ratio=2, delay_crossfeed=.8, delay_duck=.7)
        sound=Pipeline('Expanded rack',factory(),settings,ArpSettings(),GenerativeSettings(),
                       {'version':1,'notes_seen':0,'counts':[]})
        with TemporaryDirectory() as folder:
            path=Path(folder)/'rack.json'
            save_pipeline(path,sound)
            self.assertEqual(load_pipeline(path),sound)
        settings=replace(settings,reverb=0,decay_seconds=.5,delay=.5,feedback=0,
                         fuzz_mix=0,tremolo_depth=0,delay_crossfeed=0,delay_duck=0)
        result=render_performance(factory().changed(room=0),
                                  EffectPerformance((NoteEvent(60,duration=.5),),settings))
        self.assertGreater(len(result.audio),5*SR)
        self.assertGreater(np.max(np.abs(result.audio[round(4.8*SR):,1])),.0001)

    def test_fuzz_creates_harmonics_and_respects_output_level(self):
        t=np.arange(round(1.1*SR))/SR
        audio=np.column_stack([.06*np.sin(2*np.pi*500*t)]*2).astype(np.float32)
        base=FXSettings(enabled=True,reverb=0,delay=0,fuzz_mix=1,fuzz_drive=1,fuzz_level_db=0)
        full=StereoEffects(base).process(audio)[-SR:,0]
        quiet=StereoEffects(replace(base,fuzz_level_db=-12)).process(audio)[-SR:,0]
        spectrum=np.abs(np.fft.rfft(full))
        self.assertGreater(spectrum[1500]/spectrum[500],.05)
        np.testing.assert_allclose(quiet,full*10**(-12/20),atol=3e-8)

    def test_tremolo_depth_rate_and_opposed_stereo_phase(self):
        audio=np.full((SR,2),.1,np.float32)
        settings=FXSettings(enabled=True,reverb=0,delay=0,tremolo_depth=1,tremolo_hz=4,tremolo_stereo=1)
        result=StereoEffects(settings).process(audio)
        np.testing.assert_allclose(result[2000:].sum(axis=1),.1,atol=2e-8)
        self.assertLess(result[2000:,0].min(),1e-6)
        self.assertGreater(result[:,0].max(),.099)
        spectrum=np.abs(np.fft.rfft(result[12000:,0]-.05))
        self.assertEqual(np.argmax(spectrum),3)  # 4 Hz in a .75-second window.

    def test_new_chain_is_block_invariant_and_reset_and_bypass_clear_tails(self):
        audio=np.random.default_rng(51).uniform(-.1,.1,(SR,2)).astype(np.float32)
        settings=FXSettings(enabled=True,fuzz_mix=.7,fuzz_drive=.8,tremolo_depth=.8,
                            tremolo_hz=6.2,tremolo_stereo=.7,delay_right_ratio=1.5,
                            delay_crossfeed=.85,delay_duck=.7,stereo_spread=.6,echo_pattern='scatter')
        a=chunks(StereoEffects(settings),audio,127)
        effect=StereoEffects(settings)
        b=chunks(effect,audio,1024)
        np.testing.assert_allclose(a,b,atol=5e-8,rtol=3e-6)
        effect.reset()
        self.assertFalse(effect.process(np.zeros((SR,2),np.float32)).any())
        effect.set_settings(replace(settings,enabled=False))
        np.testing.assert_array_equal(effect.process(audio),audio)

    def test_long_stereo_echo_and_cross_channel_feedback(self):
        settings=FXSettings(enabled=True,reverb=0,delay=.5,delay_ms=1200,feedback=.5,
                            delay_right_ratio=1.5,delay_crossfeed=1,tone_hz=18000)
        audio=np.zeros((4*SR,2),np.float32);audio[0,0]=.2
        result=chunks(StereoEffects(settings),audio,480)
        # First left arrival at 1.2 s; recirculation crosses to right after 1.8 s.
        left=round(1.2*SR)+127; right=3*SR+127
        self.assertGreater(abs(result[left,0]),.02)
        self.assertFalse(result[:3*SR,1].any())
        self.assertGreater(abs(result[right,1]),.01)

    def test_ducking_reduces_echo_while_playing(self):
        source=np.full((SR,2),.08,np.float32)
        base=FXSettings(enabled=True,reverb=0,delay=.5,delay_ms=80,feedback=0,tone_hz=18000)
        normal=StereoEffects(base).process(source)-source
        ducked=StereoEffects(replace(base,delay_duck=1)).process(source)-source
        self.assertLess(np.mean(abs(ducked[SR//2:])),.5*np.mean(abs(normal[SR//2:])))

    def test_extreme_feedback_and_live_retarget_remain_finite_and_bounded(self):
        settings=FXSettings(enabled=True,reverb=.65,delay=.5,delay_ms=40,feedback=.9,
                            delay_right_ratio=.25,delay_crossfeed=1,fuzz_mix=1,fuzz_drive=1,
                            tremolo_depth=1,tremolo_hz=20,tremolo_stereo=1,echo_pattern='dub',stereo_spread=1)
        effect=StereoEffects(settings)
        for index in range(120):
            if index==40:effect.set_settings(replace(settings,delay_ms=2400,delay_right_ratio=2))
            if index==41:effect.set_settings(replace(settings,delay_ms=1600,delay_right_ratio=.5))
            result=effect.process(np.full((480,2),.5 if index<60 else 0,np.float32))
            self.assertTrue(np.isfinite(result).all())
            self.assertLessEqual(abs(result).max(),10**(-6/20))

    def test_v3_migration_v4_recall_and_awesome_amount(self):
        old={k:v for k,v in asdict(FXSettings(enabled=True)).items() if k not in (_PEDAL_DEFAULTS | _COMP_DEFAULTS | (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)))}
        self.assertEqual(decode_effects(old,3),FXSettings(enabled=True))
        settings=FXSettings(enabled=True,fuzz_mix=.8,tremolo_depth=.7,delay_ms=2000,
                            feedback=.85,echo_pattern='dub',delay_duck=.6,delay_right_ratio=1.5)
        self.assertEqual(decode_effects(asdict(settings),9),settings)
        scaled,_=scale_awesome((settings,GenerativeSettings()),.5)
        self.assertEqual(scaled.fuzz_mix,.4)
        self.assertEqual(scaled.tremolo_depth,.35)
        self.assertEqual(scaled.delay_ms,2000)
        for field in _PEDAL_DEFAULTS:
            for invalid in (float('nan'),float('inf'),True):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    decode_effects(dict(asdict(settings),**{field:invalid}),6)
