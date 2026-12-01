"""Opening presets remain editable, silent until played and velocity responsive."""
import unittest
import numpy as np
from synth_workshop.first_light import first_light_presets
from synth_workshop.pipeline import Pipeline
from synth_workshop.midi_runtime import MidiRuntime
from synth_workshop.effects import StereoEffects
from synth_workshop.presets import factory
from synth_workshop.factory_sounds import factory_sounds


def play(scene, velocity, frames=24000):
    p=scene.pipeline
    runtime=MidiRuntime(p.instrument);runtime.set_duet(p.duet);runtime.set_arp(p.arp)
    fx=StereoEffects(p.effects)
    assert not fx.process(runtime.render(512)).any()
    runtime.submit_message(0x90 | (60<<8) | (velocity<<16))
    return np.concatenate([fx.process(runtime.render(min(512,frames-i))) for i in range(0,frames,512)])


class FirstLightTests(unittest.TestCase):
    def test_recall_is_complete_and_original_marimba_survives(self):
        scenes=first_light_presets()
        self.assertEqual(len({s.name for s in scenes}),6)
        for scene in scenes:
            self.assertEqual(Pipeline.from_dict(scene.pipeline.to_dict()),scene.pipeline)
            self.assertTrue(scene.pipeline.arp.enabled or scene.pipeline.duet.enabled)
            self.assertTrue(scene.pipeline.generative.adaptive and scene.pipeline.generative.predictive_fx)
            self.assertGreater(scene.pipeline.effects.fuzz_mix,0)
            self.assertGreater(scene.pipeline.effects.tremolo_depth,0)
            self.assertGreater(scene.pipeline.effects.comp_mix,0)
            self.assertFalse(scene.pipeline.arp.latch)
        self.assertEqual(factory_sounds()[0].pipeline.instrument,factory())

    def test_first_key_is_audible_without_waiting_for_companion(self):
        for scene in first_light_presets():
            audio=play(scene,90)
            self.assertTrue(np.isfinite(audio).all(),scene.name)
            self.assertGreater(abs(audio[:4800]).max(),.0005,scene.name)
            self.assertLess(abs(audio).max(),.49,scene.name)
            soft=play(scene,40)
            self.assertLess(np.mean(soft**2),np.mean(audio**2),scene.name)

    def test_six_voice_chord_stays_bounded(self):
        for scene in first_light_presets():
            p=scene.pipeline;r=MidiRuntime(p.instrument);fx=StereoEffects(p.effects)
            for note in (48,55,60,64,67,74):r.submit_message(0x90 | note<<8 | 127<<16)
            for _ in range(94):
                block=fx.process(r.render(512))
                self.assertTrue(np.isfinite(block).all())
                self.assertLessEqual(abs(block).max(),.501188)

    def test_full_rack_is_audibly_different_from_bare_lead_and_stop_clears_it(self):
        from synth_workshop.generative import GenerativeController
        for scene in first_light_presets():
            p=scene.pipeline;gen=GenerativeController(threaded=False)
            self.addCleanup(gen.close)
            gen.import_model(p.model);gen.configure(p.generative,p.effects,p.arp.bpm,p.arp.division)
            r=MidiRuntime(p.instrument,on_note=gen.observe,on_advance=gen.advance)
            r.set_arp(p.arp);r.set_duet(p.duet)
            dry=MidiRuntime(p.instrument);fx=StereoEffects(p.effects)
            self.assertFalse(fx.process(r.render(512)).any())
            dry.render(512)
            for runtime in (r,dry):runtime.submit_message(0x90 | 60<<8 | 90<<16)
            full=[];bare=[]
            for i in range(240):
                if i%5==0:
                    state=gen.process_pending();r.set_prediction(state.plan);fx.set_settings(state.effective_fx)
                full.append(fx.process(r.render(512)));bare.append(dry.render(512))
            full=np.concatenate(full);bare=np.concatenate(bare)
            self.assertGreater(np.linalg.norm(full-bare)/np.linalg.norm(bare),.35,scene.name)
            self.assertTrue(np.isfinite(full).all())
            self.assertLessEqual(abs(full).max(),.501188)
            r.panic();fx.reset()
            self.assertFalse(fx.process(r.render(512)).any(),scene.name)
