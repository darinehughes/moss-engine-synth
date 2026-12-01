"""Meter timing, migration, silent pattern editing and pedal state regressions."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from unittest import TestCase
from unittest.mock import Mock
import numpy as np
from synth_workshop.pattern_library import factory_patterns
from synth_workshop.time_signatures import METERS
from synth_workshop.sequencer import SequencePattern,Step,Sequencer,sequence_events,DIVISIONS
from synth_workshop.sequence_panel import SequencePanel
from synth_workshop.audio import write_midi
from synth_workshop.effects import FXSettings
from synth_workshop.effects_panel import EffectsPanel
from synth_workshop.backing import Backing
from synth_workshop.duet import DuetSettings
from synth_workshop.engine import SR
from test_sequencer import EventSynth,render_blocks
from test_duet import SilentSynth
import test_piano_roll


class MeterTests(TestCase):
    def test_library_all_meters_roundtrip_and_original_recoverable(self):
        library=factory_patterns()
        self.assertEqual(len(library),13);self.assertEqual(len({p.label for p in library}),13)
        self.assertEqual(library[0].pattern,SequencePattern())
        self.assertEqual({e.pattern.meter for e in library},set(METERS))
        self.assertEqual(sum(e.pattern.meter=='3/4' for e in library),4)
        for entry in library:
            self.assertEqual(SequencePattern.from_dict(entry.pattern.to_dict()),entry.pattern)
            self.assertTrue(entry.hint);self.assertGreater(len(sequence_events(entry.pattern,96)),0)
        old=SequencePattern().to_dict();old['version']=1;old.pop('meter')
        self.assertEqual(SequencePattern.from_dict(old),SequencePattern())
        for bad in ('8/7',[],True):
            with self.assertRaises(ValueError):SequencePattern.from_dict(dict(old,version=2,meter=bad))

    def test_beat_grid_marks_real_bars_and_compound_groups(self):
        for meter,spec in METERS.items():
            for division,beats in DIVISIONS.items():
                p=SequencePattern((Step(),)*spec.steps,division=division,meter=meter)
                lines=p.grid_lines();bars=[pos for pos,bar,_ in lines if bar]
                self.assertEqual(p.bars,spec.steps*beats/spec.quarters)
                self.assertEqual(bars,[i*spec.quarters/beats for i in range(p.bars+1)])
        jig=next(e.pattern for e in factory_patterns() if e.name=='Harbor Jig')
        self.assertEqual([x for x,_,_ in jig.grid_lines()],[0,3,6,9,12])

    def test_all_meters_have_drift_free_loop_and_one_shot_lengths(self):
        for meter,spec in METERS.items():
            pattern=SequencePattern((Step(60,83),)*spec.steps,meter=meter,swing=.22)
            for block in (127,1024):
                synth=EventSynth();seq=Sequencer(synth=synth);seq.play(pattern,113)
                render_blocks(seq,pattern.boundary(spec.steps*3,113),block)
                self.assertEqual([e[1] for e in synth.events if e[0]=='on'],[pattern.boundary(i,113) for i in range(spec.steps*3)])
                self.assertEqual(seq.playing_steps,spec.steps)
            synth=EventSynth();seq=Sequencer(synth=synth);seq.play(pattern,113,loop=False)
            render_blocks(seq,pattern.boundary(spec.steps,113)+1000)
            self.assertEqual(len([e for e in synth.events if e[0]=='on']),spec.steps)
            self.assertFalse(seq.snapshot[0])

    def test_shorter_and_longer_meter_edits_switch_at_old_loop_end(self):
        patterns=[SequencePattern(),factory_patterns()[1].pattern,factory_patterns()[-2].pattern]
        for first,second in zip(patterns,patterns[1:]):
            synth=EventSynth();seq=Sequencer(synth=synth);seq.play(first,120)
            seq.render(480);seq.configure(second,90)
            end=first.boundary(len(first.steps),120)
            render_blocks(seq,end-480)
            self.assertEqual(seq.pattern,first)
            seq.render(480)
            self.assertEqual(seq.pattern,second);self.assertFalse(seq.snapshot[2])
            self.assertIn((0,'tempo',None,0,90.,second.meter),seq.block_events)
            self.assertEqual(seq.playing_steps,len(second.steps))

    def test_midi_contains_real_time_signature_and_matching_loop_end(self):
        with TemporaryDirectory() as folder:
            for meter,spec in METERS.items():
                p=SequencePattern((Step(60),)+(Step(),)*(spec.steps-1),meter=meter)
                path=Path(folder)/'meter.mid'
                write_midi(path,sequence_events(p,120),'marimba',120,end_beats=spec.steps*.25,meter=meter)
                data=path.read_bytes()
                self.assertIn(bytes((255,88,4,spec.numerator,spec.denominator.bit_length()-1,spec.midi_clicks,8)),data)

    def test_backing_bass_pulses_follow_meter_groups(self):
        for meter,spec in METERS.items():
            chord,bass=SilentSynth(),SilentSynth()
            engine=Backing(chord,DuetSettings(enabled=True,mode='Chords & bass',density=.4),bass=bass)
            engine.render(1,0,120,(),None,meter=meter)
            engine.observe(72,90,1)
            first=engine._next;end=first+round(spec.quarters*SR*.5)
            for clock in range(1,end,127):engine.render(min(127,end-clock),clock,120,(72,),None,meter=meter)
            onsets=[e[0] for e in bass.events if e[1]=='on']
            expected=[first+round(sum(spec.bass_groups[:i])*.25*SR) for i in range(len(spec.bass_groups))]
            self.assertEqual(onsets,expected,meter)


class PatternEditorTests(TestCase):
    setUp=test_piano_roll.PianoRollTests.setUp
    point=test_piano_roll.PianoRollTests.point
    def test_library_browsing_loading_meter_resize_and_undo_are_silent(self):
        p=self.panel;before=p.current();p.select(15)
        p.pattern_choice.set('Hearth Lantern Waltz / 3/4');p.browse_pattern()
        self.assertEqual(p.current(),before)
        p.load_pattern();self.assertEqual(p.current().meter,'3/4');self.assertEqual(p.selected,11)
        self.assertEqual(len(p.current().steps),12)
        p.roll.key('Right');self.assertEqual(p.selected,11)
        p.undo();self.assertEqual(p.current(),before)
        p.redo();waltz=p.current()
        p.meter.set('5/4');p.change_meter();self.assertEqual(len(p.current().steps),20)
        self.assertTrue(all(s.note is None for s in p.current().steps[12:]))
        p.undo();self.assertEqual(p.current(),waltz)
        p.update_status((True,15,True),16);self.assertEqual(p.roll.playing,-1)
        self.assertIn('/16',p.status.get())
        p.update_status((True,2,False),12);self.assertEqual(p.roll.playing,2)
        self.play.assert_not_called();self.stop.assert_not_called()

    def test_hit_grid_and_velocity_lane_follow_twenty_steps(self):
        p=self.panel;p.pattern_choice.set("Bram's Five Footsteps / 5/4");p.load_pattern()
        p.roll.press(self.point(19,72));p.roll.release()
        self.assertEqual(p.current().steps[19].note,72)
        p.roll.press(self.point(19,velocity=100));p.roll.release()
        self.assertEqual(p.current().steps[19].velocity,100)


class BrandedPedalTests(TestCase):
    def make(self):
        root=tk.Tcl();p=EffectsPanel(root,Mock(),Mock());p.loading=False
        return p

    def test_individual_bypass_restores_wet_values_and_preserves_other_pedals(self):
        p=self.make();fx=FXSettings(enabled=True,fuzz_mix=.4,fuzz_drive=.7,tremolo_depth=.6,delay=.3,reverb=.4,bloom=.2)
        for index in range(4):
            p.apply(fx);p.toggle_box(index)
            current=p.current()
            from synth_workshop.fx_pedal import WET_FIELDS
            for name in WET_FIELDS[index]:self.assertEqual(getattr(current,name),0)
            p.toggle_box(index);self.assertEqual(p.current(),fx)
        p.bypass();p.toggle_box(0);self.assertEqual(p.current(),fx)

    def test_recipes_are_local_to_one_pedal_and_saved_state_uses_existing_schema(self):
        p=self.make();fx=FXSettings(delay=.3,reverb=.4,feedback=.55);p.apply(fx)
        p.pitgoat();result=p.current()
        self.assertTrue(result.enabled);self.assertEqual(result.delay,fx.delay);self.assertEqual(result.reverb,fx.reverb)
        self.assertEqual(result.fuzz_level_db,-10)
        p.breakfast(6.,.9);self.assertEqual(p.current(),replace(result,tremolo_hz=6.,tremolo_depth=.9))
        p.apply(FXSettings());p.toggle_box(2);self.assertGreater(p.current().delay,0)
