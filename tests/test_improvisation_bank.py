"""Musical variation and predictive routing, with no devices or audible output."""
from dataclasses import replace
from tempfile import TemporaryDirectory
import unittest
import numpy as np

from synth_workshop.factory_sounds import improvisation_sounds
from synth_workshop.generative import GenerativeController, GenerativeSettings
from synth_workshop.effects import FXSettings
from synth_workshop.midi_runtime import make_arp_events, arp_pattern
from test_pipeline import WorkshopFixture
from test_live_panel import message


class ImprovisationBankTests(unittest.TestCase):
    def test_distinct_seeded_partners_change_pitch_and_rhythm_within_supplied_harmony(self):
        signatures=set()
        for entry in improvisation_sounds():
            sound=entry.pipeline
            if not sound.arp.enabled:continue
            learner=GenerativeController(sound.generative,sound.effects,threaded=False)
            try:
                learner.configure(sound.generative,sound.effects,sound.arp.bpm,sound.arp.division)
                learner.import_model(sound.model)
                plan=learner.snapshot().plan
                signatures.add((plan.intervals,plan.rhythms,plan.use))
                notes=(48,52,55,59)
                improvised=make_arp_events(notes,sound.arp,bars=2,prediction=plan)
                plain=make_arp_events(notes,sound.arp,bars=2)
                self.assertNotEqual([(e.note,e.start) for e in improvised],[(e.note,e.start) for e in plain])
                self.assertGreater(len({round(e.duration,5) for e in improvised}),1)
                self.assertTrue({e.note for e in improvised}<=set(arp_pattern(notes,sound.arp)))
                before=learner.export_model()
                for i,note in enumerate((60,62,64,66,68,70,72,74)):
                    learner.observe(note,80,i*round(sound.arp.step_frames))
                learner.process_pending()
                self.assertNotEqual(learner.export_model(),before)
                self.assertNotEqual(learner.snapshot().plan,plan)
            finally:learner.close()
        self.assertEqual(len(signatures),6)

    def test_predictive_fx_follows_repeated_motif_when_global_counts_are_ambiguous(self):
        base=FXSettings(enabled=True,reverb=.5,delay=.35,bloom=.5)
        settings=GenerativeSettings(predictive_fx=True,fx_influence=1)
        learner=GenerativeController(settings,base,threaded=False)
        self.addCleanup(learner.close)
        learner.configure(settings,base,bpm=120)
        learner.import_model({'version':2,'notes_seen':25,'context':None,
            'counts':[{'interval':n,'rhythm':r,'count':8} for n,r in ((4,1.),(3,.5),(-7,2.))],
            'motifs':[[4,1.,3,.5,8],[3,.5,-7,2.,8],[-7,2.,4,1.,8]]})
        learner.observe(60,80,0);learner.observe(64,80,12000)
        learner.advance(16800)
        result=learner.process_pending()
        counts=learner.export_model()['counts']
        self.assertLess(max(r['count'] for r in counts)/sum(r['count'] for r in counts),.5)
        self.assertIn('Likely G4',result.forecast)
        self.assertLess(result.effective_fx.reverb,base.reverb)
        self.assertLess(result.effective_fx.delay,base.delay)
        learner.advance(48000)
        self.assertEqual(learner.process_pending().effective_fx,base)

    def test_predictive_fx_reaches_live_processor_with_adaptive_disabled(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app
                sound=next(e.pipeline for e in improvisation_sounds() if e.pipeline.name=='Listening Room')
                app.apply_pipeline(sound)
                step=round(sound.arp.step_frames)
                for i,note in enumerate((60,62,60,62,60,62)):
                    app.live.generative.observe(note,80,i*step)
                app.live.generative.advance(6*step-1200)
                forecast=app.live.generative.process_pending()
                self.assertFalse(app.live.generative_settings.adaptive)
                self.assertLess(forecast.effective_fx.reverb,sound.effects.reverb)
                app.live.sync_generative()
                self.assertEqual(app.live.effective_effects,forecast.effective_fx)
                app.live._render_audio(480)
                self.assertEqual(app.live._effects.settings,forecast.effective_fx)
                app.live.set_generative(replace(sound.generative,predictive_fx=False))
                app.live.sync_generative()
                self.assertEqual(app.live.effective_effects,sound.effects)
                fixture.assert_no_hardware(self)
            finally:fixture.close()

    def test_latched_partners_wait_for_input_continue_after_release_and_stop_cleanly(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app
                for entry in improvisation_sounds():
                    sound=entry.pipeline
                    if not sound.arp.latch:continue
                    app.apply_pipeline(sound)
                    self.assertFalse(app.live._render_audio(480).any())
                    for note in (48,52,55):app.live.runtime.submit_message(message(0x90,note,90))
                    app.live._render_audio(480)
                    app.live.generative.process_pending()
                    before=app.live.generative.export_model()
                    for note in (48,52,55):app.live.runtime.submit_message(message(0x80,note))
                    audio=np.concatenate([app.live._render_audio(480) for _ in range(160)])
                    self.assertTrue(audio[-4800:].any())
                    app.live.generative.process_pending()
                    self.assertEqual(app.live.generative.export_model(),before)
                    app.stop()
                    self.assertFalse(app.live._render_audio(480).any())
                    app.live.runtime.submit_message(message(0x90,60,90))
                    resumed=np.concatenate([app.live._render_audio(480) for _ in range(50)])
                    self.assertTrue(resumed.any())
                fixture.assert_no_hardware(self)
            finally:fixture.close()
