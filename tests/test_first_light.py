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
    runtime=MidiRuntime(p.instrument);runtime.set_duet(p.duet)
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
            self.assertFalse(scene.pipeline.arp.enabled)
        self.assertTrue(all(not s.pipeline.duet.enabled for s in scenes[:4]))
        self.assertTrue(all(s.pipeline.duet.enabled for s in scenes[4:]))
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
