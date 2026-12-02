from synth_workshop.fx_format import _LOAFIAN_DEFAULTS
from synth_workshop.fx_format import _PLAYFUL_DEFAULTS, _AMBIENT_DEFAULTS
from synth_workshop.fx_format import _DREAM_DEFAULTS
from synth_workshop.compressor import DEFAULTS as COMP_DEFAULTS
"""Audible Duet routing and edit responses without native devices or playback."""
from dataclasses import replace
from tempfile import TemporaryDirectory
from unittest.mock import Mock
import unittest
import numpy as np
from synth_workshop.duet import Duet,DuetSettings
from synth_workshop.duet_examples import duet_examples
from synth_workshop.midi_runtime import MidiRuntime,ArpSettings
from synth_workshop.sequencer import Sequencer,SequencePattern,Step
from synth_workshop.performance import SequencePerformance,render_performance
from synth_workshop.generative import GenerativeController
from synth_workshop.pipeline import Pipeline
from synth_workshop.presets import factory
from synth_workshop.engine import SR,PEAK_CEILING
from test_midi_runtime import message
from test_duet import SilentSynth,blocks
from test_pipeline import WorkshopFixture


def plan_for(pipeline):
    learner=GenerativeController(pipeline.generative,threaded=False)
    try:
        learner.import_model(pipeline.model)
        return learner.snapshot().plan
    finally:learner.close()


def sequence_blocks(runtime,seq,frames,size=480,**kwargs):
    return np.concatenate([runtime.render(min(size,frames-i),sequencer=seq,**kwargs) for i in range(0,frames,size)])


class DuetExplainerTests(unittest.TestCase):
    def test_sequence_drives_partner_only_when_selected_and_never_trains(self):
        for follow in ('My playing','Sequencer'):
            observed=[];runtime=MidiRuntime(on_note=lambda *e:observed.append(e))
            runtime.set_duet(DuetSettings(enabled=True,follow=follow,density=1))
            seq=Sequencer();seq.play(SequencePattern(),120)
            audio=sequence_blocks(runtime,seq,SR,audition='Partner only')
            self.assertEqual(bool(audio.any()),follow=='Sequencer')
            self.assertEqual(observed,[])
            runtime.submit_message(message(0x90,84,90));sequence_blocks(runtime,seq,480)
            self.assertEqual(len(observed),1)
            if follow=='Sequencer':self.assertNotEqual(runtime.duet.feedback[0],84)

    def test_sequence_partner_sample_alignment_and_export_match(self):
        sound=duet_examples()[1].pipeline
        pattern=replace(sound.sequence,division='1/16',swing=.31)
        outputs=[]
        frames=pattern.boundary(16,113)+5*SR
        for size in (127,480,1024):
            runtime=MidiRuntime(sound.instrument);runtime.set_duet(sound.duet)
            seq=Sequencer(sound.instrument);seq.play(pattern,113,loop=False)
            outputs.append(sequence_blocks(runtime,seq,frames,size))
        for output in outputs[1:]:np.testing.assert_array_equal(output,outputs[0])
        exported=render_performance(sound.instrument,SequencePerformance(pattern,113,sound.duet))
        np.testing.assert_array_equal(exported.audio[:-2400],outputs[0][:-2400])
        self.assertFalse(exported.audio[-1].any())

    def test_voice_key_mode_edits_resume_held_input_without_retriggering_lead(self):
        lead=SilentSynth();runtime=MidiRuntime(synth=lead)
        settings=DuetSettings(enabled=True,density=1)
        runtime.set_duet(settings);runtime.submit_message(message(0x90,72,100));blocks(runtime,SR)
        for changes in ({'key':2},{'instrument':'glass'},{'mode':'Chords & bass'},
                        {'density':0},{'density':1},{'mode':'Countermelody'}):
            settings=replace(settings,**changes);runtime.set_duet(settings);blocks(runtime,4800)
            if settings.density:self.assertTrue(runtime.duet.snapshot[0])
            self.assertIn((0,72),lead.active)
        self.assertEqual(len([e for e in lead.events if e[1]=='on']),1)
        runtime.submit_message(message(0x80,72));blocks(runtime,3*SR)
        runtime.set_duet(replace(settings,key=5));blocks(runtime,4800)
        self.assertFalse(runtime.duet.snapshot[0])

    def test_enabling_over_held_notes_works_and_prediction_toggle_does_not_enable_arp(self):
        runtime=MidiRuntime();runtime.submit_message(message(0x90,72,90));runtime.render(480)
        runtime.set_duet(DuetSettings(enabled=True));blocks(runtime,SR)
        self.assertTrue(runtime.duet.snapshot[0])
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app;app.apply_pipeline(duet_examples()[2].pipeline)
                app.duet_prediction(False);app.duet_prediction(True)
                app.live._render_audio(480)
                self.assertTrue(app.live.duet_settings.enabled);self.assertFalse(app.live.arp_on)
                self.assertTrue(app.live.runtime.duet.settings.enabled)
                fixture.assert_no_hardware(self)
            finally:fixture.close()

    def test_prediction_on_off_changes_same_held_note_harmony_promptly(self):
        sound=duet_examples()[2].pipeline;plan=plan_for(sound)
        runtime=MidiRuntime();runtime.set_duet(replace(sound.duet,follow='My playing'))
        runtime.submit_message(message(0x90,64,90));blocks(runtime,24000)
        self.assertEqual(runtime.duet.backing.harmony_label,'C')
        runtime.set_prediction(plan);blocks(runtime,24000)
        self.assertEqual(runtime.duet.backing.harmony_label,'Am')
        self.assertEqual(runtime.duet.feedback[2]%12,9)
        # Inspect before the normal beat-three fifth replaces the refreshed root.
        runtime.set_prediction(None);blocks(runtime,12000)
        self.assertEqual(runtime.duet.backing.harmony_label,'C')
        self.assertEqual(runtime.duet.feedback[2]%12,0)

    def test_example_stems_are_same_performance_and_safely_audible(self):
        for example in duet_examples():
            sound=example.pipeline;plan=plan_for(sound)
            outputs={}
            for mode in ('Lead only','Partner only','Together'):
                result=render_performance(sound.instrument,SequencePerformance(sound.sequence,sound.arp.bpm,sound.duet,plan,mode))
                self.assertTrue(np.isfinite(result.audio).all())
                self.assertGreater(abs(result.audio).max(),.003)
                self.assertLess(abs(result.audio).max(),PEAK_CEILING)
                outputs[mode]=result.audio
            np.testing.assert_allclose(outputs['Together'],outputs['Lead only']+outputs['Partner only'],atol=2e-8)
            self.assertFalse(np.array_equal(outputs['Together'],outputs['Lead only']))

    def test_listen_ramp_and_stop_restore_together_without_stopping_generator(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app;app.apply_pipeline(duet_examples()[0].pipeline)
                panel=app.live;panel.sequencer.play(app.sequence_panel.current(),96)
                for _ in range(40):panel._render_audio(480)
                app.duet_audition('Partner only');panel._render_audio(480)
                self.assertTrue(0<panel.runtime._listen_gain[0]<1)
                panel._render_audio(480);self.assertEqual(panel.runtime._listen_gain[0],0)
                self.assertTrue(panel.sequencer.snapshot[0]);self.assertTrue(panel.runtime.duet.snapshot[0])
                self.assertNotIn('audition',app.pipeline_snapshot().to_dict())
                app.stop();self.assertFalse(panel._render_audio(1024).any())
                self.assertEqual(panel.runtime.audition,'Together')
                panel.runtime.submit_message(message(0x90,72,90));self.assertTrue(panel._render_audio(480).any())
                fixture.assert_no_hardware(self)
            finally:fixture.close()

    def test_sequence_stop_follow_switch_and_pattern_edit(self):
        runtime=MidiRuntime();runtime.set_duet(DuetSettings(enabled=True,follow='Sequencer',density=1))
        seq=Sequencer();first=SequencePattern(steps=(Step(60),)*16)
        seq.play(first,120);sequence_blocks(runtime,seq,4800)
        seq.configure(replace(first,steps=(Step(76),)*16),120)
        sequence_blocks(runtime,seq,first.boundary(16,120))
        self.assertEqual(runtime.duet.feedback[0],76)
        seq.stop();sequence_blocks(runtime,seq,480)
        self.assertFalse(runtime.duet.snapshot[0])
        self.assertEqual(runtime.duet.feedback,(None,(),None,'',None))
        runtime.set_duet(DuetSettings(enabled=True));runtime.submit_message(message(0x90,67,90))
        sequence_blocks(runtime,seq,SR);self.assertTrue(runtime.duet.snapshot[0])

    def test_loop_tempo_edit_on_rest_is_also_sample_aligned(self):
        outputs=[]
        for size in (127,480,1024):
            runtime=MidiRuntime();runtime.set_duet(DuetSettings(enabled=True,follow='Sequencer',density=1))
            seq=Sequencer();pattern=SequencePattern();seq.play(pattern,96)
            first=sequence_blocks(runtime,seq,1200,size)
            seq.configure(replace(pattern,steps=(Step(),)+pattern.steps[1:],division='1/8'),137)
            outputs.append(np.concatenate((first,sequence_blocks(runtime,seq,3*SR,size))))
        for output in outputs[1:]:np.testing.assert_array_equal(output,outputs[0])

    def test_lesson_restore_and_legacy_routing(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app;before=app.pipeline_snapshot();app.play_sequence=Mock()
                app.play_duet_example(0);app.play_duet_example(2)
                self.assertEqual(app.pipeline_snapshot(),duet_examples()[2].pipeline)
                self.assertEqual(app.play_sequence.call_count,2)
                app.restore_duet_example();self.assertEqual(app.pipeline_snapshot(),before)
                self.assertIsNone(app._duet_example_undo)
                app.duet_panel.update_status((False,None),sequence_running=True)
                app.duet_panel.apply(DuetSettings(enabled=True))
                app.duet_panel.update_status((False,None),sequence_running=True)
                self.assertIn('Follow is set to My playing',app.duet_panel.status.get())
                fixture.assert_no_hardware(self)
            finally:fixture.close()
        legacy=duet_examples()[0].pipeline.to_dict();legacy['schema_version']=7; legacy.pop('output_gain_db',None);legacy['duet'].pop('follow');legacy['duet'].pop('continuation');legacy['duet'].pop('behavior');legacy['duet'].pop('meter')
        legacy.pop('drums')
        for field in COMP_DEFAULTS | (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)):legacy['effects'].pop(field)
        self.assertEqual(Pipeline.from_dict(legacy).duet.follow,'My playing')
        for example in duet_examples():self.assertEqual(Pipeline.from_dict(example.pipeline.to_dict()),example.pipeline)
        with self.assertRaises(ValueError):DuetSettings(follow='Both')
