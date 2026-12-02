from synth_workshop.fx_format import _LOAFIAN_DEFAULTS
from synth_workshop.fx_format import _PLAYFUL_DEFAULTS, _AMBIENT_DEFAULTS
from synth_workshop.fx_format import _DREAM_DEFAULTS
from synth_workshop.compressor import DEFAULTS as COMP_DEFAULTS
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import copy
import unittest
import numpy as np
from synth_workshop.sequencer import SequencePattern,Step,Sequencer,sequence_events,DIVISIONS
from synth_workshop.audio import write_midi
from synth_workshop.presets import factory
from synth_workshop.pipeline import Pipeline,save_pipeline,load_pipeline
from synth_workshop.performance import SequencePerformance,EffectPerformance,render_performance
from synth_workshop.effects import FXSettings
from synth_workshop.midi_runtime import ArpSettings
from synth_workshop.generative import GenerativeSettings
from synth_workshop.engine import SR


class EventSynth:
    def __init__(self):
        self.clock=0;self.events=[];self.preset=factory()
    def note_on(self,note,velocity):self.events.append(('on',self.clock,note,velocity))
    def note_off(self,note):self.events.append(('off',self.clock,note))
    def panic(self):self.events.append(('panic',self.clock))
    def render(self,frames):
        self.clock+=frames
        return np.zeros((frames,2),np.float32)


def render_blocks(engine,frames,block=127):
    return np.concatenate([engine.render(min(block,frames-i)) for i in range(0,frames,block)])


class SequencerTests(unittest.TestCase):
    def test_midi_export_preserves_trailing_rests_for_complete_loop(self):
        def read_vlq(data, cursor):
            value=0
            while True:
                byte=data[cursor];cursor+=1;value=(value<<7)|(byte&127)
                if byte<128:return value,cursor
        with TemporaryDirectory() as folder:
            for division,beats in DIVISIONS.items():
                pattern=SequencePattern(steps=(Step(60,91),)+(Step(),)*15,division=division,swing=.3)
                path=Path(folder)/'sequence.mid'
                write_midi(path,sequence_events(pattern,113),'marimba',113,end_beats=16*beats)
                data=path.read_bytes();cursor=14;ends=[]
                while cursor<len(data):
                    self.assertEqual(data[cursor:cursor+4],b'MTrk')
                    size=int.from_bytes(data[cursor+4:cursor+8],'big')
                    track=data[cursor+8:cursor+8+size];cursor+=8+size
                    tick=0;position=0
                    while position<len(track):
                        delta,position=read_vlq(track,position);tick+=delta
                        status=track[position];position+=1
                        if status==255:
                            kind=track[position];position+=1
                            length,position=read_vlq(track,position);position+=length
                            if kind==47:ends.append(tick)
                        else:position+=1 if status&240 in (192,208) else 2
                self.assertEqual(ends,[round(16*beats*960)]*2)

    def test_swing_gate_velocity_rests_and_no_clock_drift(self):
        pattern=SequencePattern(swing=.31,gate=.57)
        for block in (127,480,1024):
            synth=EventSynth();seq=Sequencer(synth=synth)
            seq.play(pattern,113)
            end=pattern.boundary(64,113)
            render_blocks(seq,end,block)
            expected=[]
            for i in range(64):
                step=pattern.steps[i%16]
                if step.note is not None:
                    start=pattern.boundary(i,113)
                    duration=pattern.boundary(i+1,113)-start
                    expected.extend([('on',start,step.note,step.velocity),
                                     ('off',start+round(duration*pattern.gate),step.note)])
            self.assertEqual([e for e in synth.events if e[0]!='panic'],expected)

    def test_configuration_never_autoplays_and_stop_cancels_pending_start(self):
        seq=Sequencer()
        seq.configure(SequencePattern(),120)
        self.assertFalse(seq.render(480).any())
        seq.play(SequencePattern(),120);seq.stop()
        self.assertFalse(seq.render(480).any())
        seq.play(SequencePattern(),120)
        self.assertTrue(seq.render(480).any())
        seq.stop()
        self.assertFalse(seq.render(480).any())
        self.assertFalse(seq.snapshot[0])
        self.assertFalse(seq.render(480).any())

    def test_edits_wait_for_loop_boundary_and_one_shot_does_not_repeat(self):
        synth=EventSynth();seq=Sequencer(synth=synth)
        first=SequencePattern(steps=(Step(60),)*16)
        second=replace(first,steps=(Step(72,100),)*16)
        seq.play(first,120)
        seq.render(480);seq.configure(second,120)
        cycle=first.boundary(16,120)
        render_blocks(seq,cycle-480)
        self.assertTrue(all(e[2]==60 for e in synth.events if e[0]=='on'))
        seq.render(480)
        self.assertEqual(synth.events[-1],('on',cycle,72,100))
        self.assertFalse(seq.snapshot[2])
        synth=EventSynth();seq=Sequencer(synth=synth);seq.play(first,120,loop=False)
        render_blocks(seq,cycle+SR)
        self.assertEqual(len([e for e in synth.events if e[0]=='on']),16)
        self.assertFalse(seq.snapshot[0])

    def test_audio_is_partition_invariant_and_matches_export(self):
        pattern=SequencePattern(swing=.2)
        frames=pattern.boundary(16,120)+5*SR
        outputs=[]
        for block in (127,512):
            seq=Sequencer(factory());seq.play(pattern,120,loop=False)
            outputs.append(render_blocks(seq,frames,block))
        np.testing.assert_array_equal(*outputs)
        result=render_performance(factory(),SequencePerformance(pattern,120))
        np.testing.assert_array_equal(result.audio[:-2400],outputs[0][:-2400])
        self.assertLessEqual(abs(result.audio).max(),10**(-6/20))
        wrapped=EffectPerformance(SequencePerformance(pattern,120),FXSettings(enabled=True))
        self.assertEqual(wrapped.midi_events(),sequence_events(pattern,120))

    def test_strict_data_migration_and_sound_recall(self):
        pattern=SequencePattern(steps=(Step(None),Step(72,99))*8,swing=.35,gate=.8)
        self.assertEqual(SequencePattern.from_dict(pattern.to_dict()),pattern)
        sound=Pipeline('Sequence',factory(),FXSettings(),ArpSettings(),GenerativeSettings(),
                       {'version':1,'notes_seen':0,'counts':[]},pattern)
        with TemporaryDirectory() as folder:
            path=Path(folder)/'sound.json';save_pipeline(path,sound)
            self.assertEqual(load_pipeline(path),sound)
        old=sound.to_dict();old['schema_version']=4; old.pop('output_gain_db',None);old.pop('sequence');old.pop('duet')
        old.pop('drums')
        for field in COMP_DEFAULTS | (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)):old['effects'].pop(field)
        self.assertEqual(Pipeline.from_dict(old).sequence,SequencePattern())
        for mutation in (lambda d:d['steps'].pop(),lambda d:d.update(playing=True),
                         lambda d:d['steps'][0].update(note=True),lambda d:d.update(swing=float('nan')),
                         lambda d:d.update(division=[]),lambda d:d.update(version=True)):
            value=copy.deepcopy(pattern.to_dict());mutation(value)
            with self.assertRaises(ValueError):SequencePattern.from_dict(value)
