import copy
import tempfile
import unittest
from pathlib import Path
import numpy as np
from synth_workshop.audio import write_midi
from synth_workshop.engine import NoteEvent, render, render_voice
from synth_workshop.presets import factory
from synth_workshop.realtime import RealtimeSynth
from synth_workshop.generative import GenerativeController, GenerativeSettings, validate_model_state


class PaletteTests(unittest.TestCase):
    def test_live_offline_onsets_and_block_invariance(self):
        for name in ('pluck', 'bass', 'reed'):
            p = factory(name).changed(room=0)
            outputs = []
            for block in (127, 480):
                live = RealtimeSynth(p)
                live.note_on(60, 72)
                pieces = [live.render(min(block, 12000-start)) for start in range(0,12000,block)]
                outputs.append(np.concatenate(pieces))
                live.panic()
                self.assertFalse(live.render(100).any())
            np.testing.assert_array_equal(*outputs)
            expected = render_voice(p, NoteEvent(60, duration=1))[:12000]
            expected *= 72/127 * 10**(p.output_db/20) * np.sqrt(.5)
            np.testing.assert_allclose(outputs[0][:,0], expected, atol=2e-8)
            self.assertGreater(np.max(np.abs(expected)), .01)

    def test_extremes_exports_and_releases(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ('pluck','bass','reed'):
                p = factory(name).changed(brightness=2, mallet=2, output_db=-6)
                audio = render(p,[NoteEvent(36,duration=.5),NoteEvent(96,duration=.5)]).audio
                self.assertTrue(np.isfinite(audio).all())
                self.assertLessEqual(np.max(np.abs(audio)), 10**(-6/20)+1e-7)
                write_midi(Path(folder)/(name+'.mid'),[NoteEvent(60)],name)
                live = RealtimeSynth(p)
                live.note_on(60,100);live.render(480);live.note_off(60)
                for _ in range(50):live.render(480)
                self.assertEqual(live.active_voice_count,0)


class SequenceTests(unittest.TestCase):
    def model(self):
        result=GenerativeController(GenerativeSettings(predictive=True,surprise=0,arp_influence=1),threaded=False)
        result.configure(result.snapshot().settings,bpm=120)
        return result

    def test_alternating_phrase_continues_and_roundtrips(self):
        model=self.model()
        for i in range(20):model.observe(60 if i%2==0 else 64,72,i*12000)
        plan=model.process_pending().plan
        self.assertEqual(plan.intervals,tuple(-4 if i%2==0 else 4 for i in range(64)))
        saved=model.export_model(); restored=self.model();restored.import_model(saved)
        self.assertEqual(restored.snapshot().plan.intervals,plan.intervals)
        self.assertEqual(validate_model_state(saved),saved)
        for change in ([[4,1.,-4,1.,257]], [[4,True,-4,1.,2]], [[4,1.,-4,1.,1]]*257):
            bad=copy.deepcopy(saved);bad['motifs']=change
            with self.assertRaises(ValueError):restored.import_model(bad)
            self.assertEqual(restored.export_model(),saved)

    def test_old_models_backoff_and_memory_bounds(self):
        model=self.model()
        model.import_model({'version':1,'notes_seen':8,'counts':[{'interval':2,'rhythm':1.,'count':7}]})
        self.assertEqual(model.snapshot().plan.intervals,(2,)*64)
        for i in range(900):
            model.observe(60+i%5,72,i*12000)
            if i%50==0:model.process_pending()
        model.process_pending()
        saved=model.export_model()
        self.assertLessEqual(sum(row[4] for row in saved['motifs']),256)
        self.assertLessEqual(len(saved['motifs']),256)
        model.forget()
        self.assertEqual(model.export_model()['motifs'],[])
