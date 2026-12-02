from synth_workshop.fx_format import _LOAFIAN_DEFAULTS
from synth_workshop.fx_format import _PLAYFUL_DEFAULTS, _AMBIENT_DEFAULTS
from synth_workshop.fx_format import _DREAM_DEFAULTS
"""Long replies keep generating after release, with deterministic Stop/rearm."""
from dataclasses import replace
from tempfile import TemporaryDirectory
from unittest import TestCase
import numpy as np
from synth_workshop.continuation import reply_beats,CONTINUATIONS
from synth_workshop.duet import Duet,DuetSettings
from synth_workshop.engine import SR,NoteEvent,PEAK_CEILING
from synth_workshop.midi_runtime import MidiRuntime,ArpSettings
from synth_workshop.pipeline import Pipeline
from synth_workshop.factory_sounds import duet_sounds
from synth_workshop.performance import DuetPerformance,SequencePerformance,DrumPerformance,render_performance
from synth_workshop.presets import factory
from synth_workshop.sequencer import SequencePattern
from test_duet import SilentSynth,blocks
from test_midi_runtime import message
from test_pipeline import WorkshopFixture


def quiet_duet(mode,continuation):
    generated=[];d=Duet(synth=SilentSynth(),on_generated=lambda *e:generated.append(e))
    d.backing.bass=SilentSynth()
    d.configure(DuetSettings(enabled=True,mode=mode,continuation=continuation,density=1))
    return d,generated


class ContinuationTests(TestCase):
    def test_choices_validate_and_meter_lengths_are_musical(self):
        self.assertEqual(reply_beats('1 bar','3/4'),3)
        self.assertEqual(reply_beats('4 bars','7/8'),14)
        self.assertIsNone(reply_beats('Until Stop'))
        self.assertEqual(reply_beats('Until Stop','6/8',export=True),12)
        for value in (False,None,[],1,'forever'):
            with self.assertRaises(ValueError):DuetSettings(continuation=value)

    def test_loading_or_extending_idle_settings_never_starts_notes(self):
        for mode in ('Countermelody','Chords & bass'):
            d,events=quiet_duet(mode,'Until Stop');blocks(d,2*SR)
            self.assertFalse(events);self.assertFalse(d.snapshot[0] or d.continuing)
            d.configure(replace(d.settings,continuation='1 bar'));d.observe(67,90,d._clock)
            blocks(d,4*SR);self.assertFalse(d.snapshot[0]);count=len(events)
            d.configure(replace(d.settings,continuation='Until Stop'));blocks(d,SR)
            self.assertEqual(len(events),count)

    def test_finite_reply_starts_at_release_after_a_long_hold(self):
        for mode in ('Countermelody','Chords & bass'):
            for meter,quarters in (('4/4',4),('3/4',3),('7/8',3.5)):
                d,events=quiet_duet(mode,'1 bar');d.observe(72,90,0)
                blocks(d,3*SR,bpm=120,held=(72,),meter=meter)
                release=d._clock;deadline=release+round(quarters*.5*SR)
                blocks(d,deadline-release+480,bpm=120,meter=meter)
                self.assertTrue(any(e[1]>release+SR for e in events))
                self.assertTrue(all(e[1]<deadline for e in events))
                self.assertFalse(d.snapshot[0] or d.continuing)

    def test_until_stop_and_new_input_rearm_without_generated_learning(self):
        for mode in ('Countermelody','Chords & bass'):
            heard=[];runtime=MidiRuntime(synth=SilentSynth(),on_note=lambda *e:heard.append(e))
            runtime.duet,generated=quiet_duet(mode,'Until Stop')
            runtime.submit_message(message(0x90,60,90));blocks(runtime,SR//4)
            runtime.submit_message(message(0x80,60));blocks(runtime,5*SR)
            self.assertTrue(runtime.duet.snapshot[0] and runtime.duet.continuing)
            self.assertEqual(len(heard),1);self.assertGreater(len(generated),4)
            runtime.submit_message(message(0x90,72,88));blocks(runtime,SR//2)
            self.assertEqual(runtime.duet._input[0],72);self.assertFalse(runtime.duet.continuing)
            self.assertEqual(len(heard),2)
            runtime.panic();runtime.render(480);count=len(generated);blocks(runtime,SR)
            self.assertEqual(len(generated),count);self.assertFalse(runtime.duet.continuing)
            runtime.submit_message(message(0x90,67,85));blocks(runtime,SR)
            self.assertEqual(runtime.duet._input[0],67);self.assertTrue(runtime.duet.snapshot[0])
            self.assertEqual(len(heard),3)

    def test_voice_or_key_change_preserves_the_release_deadline(self):
        for mode in ('Countermelody','Chords & bass'):
            d,events=quiet_duet(mode,'1 bar');d.observe(72,90,0)
            blocks(d,3*SR,bpm=120,held=(72,));blocks(d,SR,bpm=120)
            d.configure(replace(d.settings,key=2,instrument='glass'))
            blocks(d,SR+480,bpm=120)
            self.assertFalse(d.snapshot[0]);self.assertTrue(all(e[1]<5*SR for e in events))

    def test_sustain_release_starts_reply_and_shortening_can_stop_it(self):
        runtime=MidiRuntime(synth=SilentSynth());runtime.duet,_=quiet_duet('Countermelody','4 bars')
        runtime.submit_message(message(0x90,64,90));runtime.submit_message(message(0xB0,64,127))
        runtime.submit_message(message(0x80,64));blocks(runtime,3*SR)
        self.assertTrue(runtime.duet.snapshot[0]);self.assertFalse(runtime.duet.continuing)
        runtime.submit_message(message(0xB0,64,0));blocks(runtime,2*SR)
        self.assertTrue(runtime.duet.continuing)
        runtime.set_duet(replace(runtime.duet.settings,continuation='Short reply'));runtime.render(480)
        self.assertFalse(runtime.duet.snapshot[0] or runtime.duet.continuing)

    def test_long_reply_audio_and_onsets_are_partition_invariant(self):
        for mode in ('Countermelody','Chords & bass'):
            results=[];event_lists=[]
            for size in (127,480,1024):
                generated=[];d=Duet(on_generated=lambda *e:generated.append(e))
                d.configure(DuetSettings(enabled=True,mode=mode,continuation='1 bar',density=.85))
                d.observe(72,90,0)
                audio=np.concatenate((blocks(d,12283,size,held=(72,)),blocks(d,4*SR,size)))
                self.assertTrue(np.isfinite(audio).all());self.assertLessEqual(abs(audio).max(),PEAK_CEILING)
                results.append(audio);event_lists.append(generated)
            for audio,events in zip(results[1:],event_lists[1:]):
                np.testing.assert_array_equal(audio,results[0]);self.assertEqual(events,event_lists[0])

    def test_v11_migration_keeps_short_reply_and_current_sound_recall_is_silent(self):
        base=duet_sounds()[0].pipeline;old=base.to_dict();old['schema_version']=11; old.pop('output_gain_db',None);old['duet'].pop('continuation');old['duet'].pop('behavior');old['duet'].pop('meter')
        for field in (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)):old['effects'].pop(field)
        self.assertEqual(Pipeline.from_dict(old),base)
        bad=base.to_dict();bad['duet'].pop('continuation')
        with self.assertRaises(ValueError):Pipeline.from_dict(bad)
        with TemporaryDirectory() as folder:
            f=WorkshopFixture(folder)
            try:
                for choice in CONTINUATIONS:
                    p=replace(base,duet=replace(base.duet,continuation=choice))
                    f.app.apply_pipeline(Pipeline.from_dict(p.to_dict()))
                    self.assertEqual(f.app.duet_panel.continuation.get(),choice)
                    self.assertEqual(f.app.pipeline_snapshot(),p)
                    self.assertFalse(f.app.live._render_audio(480).any())
                f.app.controller.submit.assert_not_called();f.assert_no_hardware(self)
            finally:f.close()

    def test_until_stop_exports_are_finite_and_cancelable(self):
        from synth_workshop.engine import RenderCancelled
        settings=DuetSettings(enabled=True,density=1,continuation='Until Stop')
        performance=DuetPerformance((NoteEvent(60,0,.25,90),),settings,120)
        audio=render_performance(factory(),performance).audio
        self.assertEqual(len(audio),round((.25+8+5)*SR))
        self.assertGreater(abs(audio[4*SR:5*SR]).max(),.0001)
        self.assertTrue(np.isfinite(audio).all());self.assertLessEqual(abs(audio).max(),PEAK_CEILING)
        self.assertLess(abs(audio[-100:]).max(),1e-5)
        from threading import Event
        cancel=Event();cancel.set()
        with self.assertRaises(RenderCancelled):render_performance(factory(),performance,cancel)
        from synth_workshop.pattern_library import factory_patterns
        sequence=SequencePerformance(next(p.pattern for p in factory_patterns() if p.name=='Lantern Waltz'),120,replace(settings,follow='Sequencer'))
        audio=render_performance(factory(),sequence).audio
        music=sequence.pattern.boundary(len(sequence.pattern.steps),120)
        self.assertEqual(len(audio),music+11*SR)  # Four 3/4 bars (6 s), then 5 s of release.

    def test_combined_drum_export_has_a_bounded_companion_reply(self):
        from synth_workshop.drums import drum_patterns
        from synth_workshop.pattern_library import factory_patterns
        melody=next(p.pattern for p in factory_patterns() if p.name=='Lantern Waltz')
        settings=DuetSettings(enabled=True,mode='Chords & bass',follow='Sequencer',continuation='Until Stop',density=1)
        performance=DrumPerformance(drum_patterns()["Bram's Table / 3/4"],120,SequencePerformance(melody,120,settings))
        audio=render_performance(factory(),performance).audio
        music=melody.boundary(len(melody.steps),120)
        self.assertEqual(len(audio),music+11*SR)
        self.assertGreater(abs(audio[music+4*SR:music+5*SR]).max(),.0001)
        self.assertTrue(np.isfinite(audio).all());self.assertLessEqual(abs(audio).max(),PEAK_CEILING)
