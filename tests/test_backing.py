from synth_workshop.fx_format import _LOAFIAN_DEFAULTS
from synth_workshop.fx_format import _PLAYFUL_DEFAULTS, _AMBIENT_DEFAULTS
from synth_workshop.fx_format import _DREAM_DEFAULTS
from synth_workshop.compressor import DEFAULTS as COMP_DEFAULTS
"""Chord/bass behavior, sample timing, control isolation and project migration."""
from dataclasses import replace
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from synth_workshop.duet import Duet,DuetSettings
from synth_workshop.backing import Backing,PARENT_SCALES
from synth_workshop.engine import SR,PEAK_CEILING
from synth_workshop.midi_runtime import MidiRuntime
from synth_workshop.factory_sounds import backing_sounds,duet_sounds
from synth_workshop.pipeline import Pipeline
from test_duet import SilentSynth,blocks
from test_midi_runtime import message
from test_pipeline import WorkshopFixture


class BackingTests(unittest.TestCase):
    def make(self,**changes):
        settings=DuetSettings(enabled=True,mode='Chords & bass',**changes)
        chord,bass=SilentSynth(),SilentSynth()
        backing=Backing(chord,settings,bass=bass)
        return backing,chord,bass

    def test_triads_and_bass_are_independent_follow_key_and_stop_after_phrase(self):
        backing,chord,bass=self.make(key=2,scale='Minor',density=.8)
        self.assertFalse(backing.render(480,0,96,(),None).any())
        self.assertFalse(chord.active or bass.active)
        backing.observe(74,100,480)
        for clock in range(480,4*SR,480):backing.render(480,clock,96,(74,),None)
        onsets=[e for e in chord.events if e[1]=='on']
        self.assertGreaterEqual(len(onsets),6)
        self.assertEqual(len({e[3]%12 for e in onsets[:3]}),3)
        self.assertEqual(len({e[0] for e in onsets[:3]}),1)
        self.assertTrue(all((e[3]-2)%12 in PARENT_SCALES['Minor'] for e in onsets))
        low=[e for e in bass.events if e[1]=='on']
        self.assertGreater(len(low),2)
        self.assertTrue(all(36<=e[3]<=60 for e in low))
        self.assertLessEqual(len(chord.active),3);self.assertLessEqual(len(bass.active),1)
        backing.render(480,4*SR,160,(),None)
        self.assertFalse(chord.active or bass.active or backing.snapshot[0])

    def test_harmony_responds_to_recent_phrase_and_forecast(self):
        labels=[]
        for interval in (3,5):
            backing,_,_=self.make(adventure=1)
            backing.observe(64,90,0)
            plan=SimpleNamespace(use=(True,),intervals=(interval,))
            backing.render(12000,0,96,(),plan)
            labels.append(backing.harmony_label)
        self.assertEqual(labels,['C','Am'])
        backing,_,_=self.make()
        for note in (60,64,67):backing.observe(note,90,0)
        backing.render(12000,0,96,(),None)
        self.assertEqual(backing.harmony_label,'C')
        # A later phrase can change harmony; stale evidence has expired.
        for clock in range(12000,5*SR,480):backing.render(480,clock,96,(),None)
        for note in (62,65,69):backing.observe(note,90,5*SR)
        for clock in range(5*SR,6*SR,480):backing.render(480,clock,96,(62,65,69),None)
        self.assertEqual(backing.harmony_label,'Dm')

    def test_real_dsp_partition_invariance_peak_and_master_gain(self):
        results=[];events=[]
        for size in (127,480,1024):
            generated=[];duet=Duet(on_generated=lambda *e:generated.append(e))
            duet.configure(backing_sounds()[0].pipeline.duet);duet.observe(72,95,0)
            audio=blocks(duet,3*SR,size,held=(72,))
            self.assertTrue(np.isfinite(audio).all());self.assertGreater(abs(audio).max(),.001)
            self.assertLess(abs(audio).max(),PEAK_CEILING)
            results.append(audio);events.append(generated)
        for audio,event in zip(results[1:],events[1:]):
            np.testing.assert_array_equal(audio,results[0]);self.assertEqual(event,events[0])
        duet=Duet();duet.configure(backing_sounds()[0].pipeline.duet);duet.observe(72,95,0)
        quiet=blocks(duet,3*SR,480,held=(72,),master_db=-30)
        np.testing.assert_allclose(quiet,results[0]*10**(-12/20),atol=1e-7)

    def test_runtime_stop_sustain_restart_and_no_generated_learning(self):
        observed=[];lead=SilentSynth();runtime=MidiRuntime(synth=lead,on_note=lambda *e:observed.append(e))
        settings=backing_sounds()[0].pipeline.duet
        runtime.set_duet(settings);runtime.submit_message(message(0x90,72,95))
        runtime.submit_message(message(0xB0,64,127));runtime.submit_message(message(0x80,72))
        blocks(runtime,2*SR)
        self.assertTrue(runtime.duet.snapshot[0]);self.assertEqual(len(observed),1)
        runtime.panic();self.assertFalse(runtime.render(480).any())
        runtime.submit_message(message(0x90,76,90));self.assertTrue(blocks(runtime,SR).any())
        runtime.set_duet(replace(settings,enabled=False));runtime.render(480)
        self.assertIn((0,76),lead.active)
        runtime.set_duet(settings);runtime.submit_message(message(0x90,79,85));blocks(runtime,SR)
        runtime.submit_message(message(0xB0,120,0));self.assertFalse(runtime.render(480).any())
        runtime.submit_message(message(0x90,72,95));blocks(runtime,SR)
        runtime.submit_message(message(0xB0,123,0));blocks(runtime,2*SR)
        self.assertFalse(runtime.duet.snapshot[0])

    def test_zero_density_tempo_changes_and_bounded_phrase(self):
        backing,chord,bass=self.make(density=1)
        for i in range(100):backing.observe(60+i%12,80,i)
        self.assertEqual(len(backing.phrase),32)
        backing.render(13000,0,60,(72,),None)
        for clock in range(13000,2*SR,480):
            backing.render(480,clock,160,(72,),None)
            self.assertLessEqual(len(chord.active),3);self.assertLessEqual(len(bass.active),1)
        backing.configure(replace(backing.settings,density=0))
        backing.render(480,2*SR,160,(72,),None)
        self.assertFalse(chord.active or bass.active or backing.snapshot[0])

    def test_pipeline_v6_upgrade_strictness_and_new_ui_recall(self):
        old=duet_sounds()[0].pipeline.to_dict();old['schema_version']=6; old.pop('output_gain_db',None)
        old.pop('drums')
        for field in COMP_DEFAULTS | (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)):old['effects'].pop(field)
        old['duet'].pop('continuation');old['duet'].pop('behavior');old['duet'].pop('meter');old['duet'].pop('mode');old['duet'].pop('bass_db');old['duet'].pop('follow')
        migrated=Pipeline.from_dict(old)
        self.assertEqual(migrated.duet.mode,'Countermelody');self.assertEqual(migrated.duet.bass_db,-29)
        self.assertEqual(migrated.to_dict()['schema_version'],18)
        old['duet']['mode']='Chords & bass'
        with self.assertRaises(ValueError):Pipeline.from_dict(old)
        for change in ({'mode':[]},{'mode':'other'},{'bass_db':float('nan')},{'bass_db':0}):
            with self.assertRaises(ValueError):DuetSettings(**change)
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app
                for sound in backing_sounds():
                    app.apply_pipeline(sound.pipeline)
                    self.assertEqual(app.pipeline_snapshot(),sound.pipeline)
                    self.assertEqual(app.duet_panel.mode.get(),'Chords & bass')
                    self.assertFalse(app.live._render_audio(480).any())
                app.duet_panel.values['bass_db'].set(-32);app.duet_panel.changed()
                self.assertEqual(app.pipeline_snapshot().duet.bass_db,-32)
                fixture.assert_no_hardware(self)
            finally:fixture.close()
