from synth_workshop.fx_format import _LOAFIAN_DEFAULTS
from synth_workshop.fx_format import _PLAYFUL_DEFAULTS, _AMBIENT_DEFAULTS
from synth_workshop.fx_format import _DREAM_DEFAULTS
"""Musical scenes: silence, actual response, sample timing, recall and recovery."""
from dataclasses import replace
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
import tkinter as tk
import numpy as np
from synth_workshop.performance_scenes import performance_scenes, shape_sound, macro_values, fit_preview, MACROS
from synth_workshop.duet import Duet, DuetSettings
from synth_workshop.engine import SR, PEAK_CEILING
from synth_workshop.pipeline import Pipeline
from synth_workshop.midi_runtime import MidiRuntime, ArpSettings
from synth_workshop.presets import factory
from synth_workshop.factory_sounds import factory_sounds
from synth_workshop.playroom import PlayRoom
from synth_workshop.performance import DuetPerformance, render_performance
from synth_workshop.sequencer import sequence_events
from test_duet import SilentSynth, blocks
from test_midi_runtime import message
from test_pipeline import WorkshopFixture
from test_live_panel import Variable


def partner(behavior, density=1):
    events=[];d=Duet(synth=SilentSynth(),on_generated=lambda *event:events.append(event))
    d.backing.bass=SilentSynth()
    d.configure(DuetSettings(enabled=True,behavior=behavior,continuation='1 bar',density=density,
                            mode='Countermelody' if behavior=='Answer me' else 'Chords & bass'))
    return d,events


class SceneTests(TestCase):
    def test_collection_filter_is_silent_and_arrows_stay_in_collection(self):
        with TemporaryDirectory() as folder:
            f=WorkshopFixture(folder)
            try:
                app=f.app;app.octave=Variable(value='C4-C5');app.note_text=Variable(value='')
                room=PlayRoom(tk.Tcl(),app);app.playroom=room
                panel=room.performance;panel.combo=Mock()
                panel.choice.set(panel.scenes[0].name);panel.load()
                before=app.pipeline_snapshot()
                panel.collection.set('Far out');panel.filter_collection()
                self.assertEqual(app.pipeline_snapshot(),before)
                names=tuple(scene.name for scene in panel.collections['Far out'])
                panel.combo.configure.assert_called_with(values=names)
                panel.browse(1);self.assertEqual(panel.choice.get(),names[0])
                panel.browse(-1);self.assertEqual(panel.choice.get(),names[-1])
                self.assertEqual(app.pipeline_snapshot(),panel.collections['Far out'][-1].pipeline)
                app.controller.submit.assert_not_called();app.player.play.assert_not_called()
                f.assert_no_hardware(self)
            finally:f.close()

    def test_preset_arrows_wrap_and_recall_complete_sounds_without_playback(self):
        with TemporaryDirectory() as folder:
            f=WorkshopFixture(folder)
            try:
                app=f.app;app.octave=Variable(value='C4-C5');app.note_text=Variable(value='')
                room=PlayRoom(tk.Tcl(),app);app.playroom=room
                panel=room.performance;panel.choice.set(panel.scenes[0].name)
                for direction in (-1,1,1):
                    index=next(i for i,s in enumerate(panel.scenes) if s.name==panel.choice.get())
                    expected=panel.scenes[(index+direction)%len(panel.scenes)]
                    panel.browse(direction)
                    self.assertEqual(app.pipeline_snapshot(),expected.pipeline)
                    self.assertEqual(panel.choice.get(),expected.name)
                app.show_error.assert_not_called();app.controller.submit.assert_not_called()
                app.player.play.assert_not_called();f.assert_no_hardware(self)
            finally:f.close()

    def test_macro_readouts_round_for_display_without_changing_the_sound(self):
        with TemporaryDirectory() as folder:
            f=WorkshopFixture(folder)
            try:
                app=f.app;app.octave=Variable(value='C4-C5');app.note_text=Variable(value='')
                room=PlayRoom(tk.Tcl(),app);app.playroom=room
                panel=room.performance;panel.choice.set(panel.scenes[0].name);panel.load()
                before=app.pipeline_snapshot();panel.refresh()
                self.assertEqual(app.pipeline_snapshot(),before)
                self.assertNotIn('Companion off',panel.status.get())
                for value in panel.values.values():self.assertEqual(value.get(),round(value.get(),1))
                panel._editing.add('Tone');panel.values['Tone'].set(31.234);panel.refresh()
                self.assertEqual(panel.values['Tone'].get(),31.234)
                self.assertEqual(app.pipeline_snapshot(),before)
                f.assert_no_hardware(self)
            finally:f.close()

    def test_explicit_demo_phrase_fits_selected_harmony_and_preserves_rhythm(self):
        from synth_workshop.engine import NoteEvent
        from synth_workshop.duet import SCALES
        events=(NoteEvent(64,0,.2,83),NoteEvent(71,.5,.3,72))
        settings=DuetSettings(scale='Minor pentatonic')
        fitted=fit_preview(events,settings)
        self.assertTrue(all(e.note%12 in SCALES[settings.scale] for e in fitted))
        self.assertEqual([(e.start,e.duration,e.velocity) for e in fitted],[(e.start,e.duration,e.velocity) for e in events])

    def test_twelve_distinct_recoverable_scenes_cover_voices_meters_and_roles(self):
        scenes=performance_scenes()
        self.assertEqual(len(scenes),12);self.assertEqual(len({s.name for s in scenes}),12)
        self.assertEqual({s.pipeline.instrument.instrument for s in scenes}, {'marimba','key','glass','pad','pluck','bass','reed'})
        self.assertTrue({'3/4','4/4','6/8'}<={s.pipeline.sequence.meter for s in scenes})
        self.assertTrue({'Answer me','Support me','Build with me'}<={s.pipeline.duet.behavior for s in scenes})
        for scene in scenes:
            p=scene.pipeline
            self.assertEqual(Pipeline.from_dict(p.to_dict()),p)
            self.assertFalse(p.arp.enabled or p.arp.latch)
            self.assertEqual(p.duet.meter,p.sequence.meter)
            self.assertLessEqual(p.instrument.output_db,-23)
            self.assertFalse(p.model['notes_seen'])
        self.assertEqual(factory_sounds()[0].pipeline.instrument,factory())

    def test_scene_load_is_silent_and_complete_restore_survives_macro_changes(self):
        with TemporaryDirectory() as folder:
            f=WorkshopFixture(folder)
            try:
                app=f.app;app.octave=Variable(value='C4-C5');app.note_text=Variable(value='')
                room=PlayRoom(tk.Tcl(),app);app.playroom=room
                for scene in room.performance.scenes:
                    before=app.pipeline_snapshot()
                    room.performance.choice.set(scene.name);room.performance.load()
                    self.assertEqual(app.pipeline_snapshot(),scene.pipeline)
                    self.assertFalse(app.live._render_audio(480).any())
                    for control in MACROS:app.set_performance_control(control,.43)
                    snapshot=app.pipeline_snapshot();app.apply_pipeline(Pipeline.from_dict(snapshot.to_dict()))
                    self.assertEqual(app.pipeline_snapshot(),snapshot)
                    app._remember_sound(before);app.restore_previous_sound()
                    self.assertEqual(app.pipeline_snapshot(),before)
                app.show_error.assert_not_called();app.controller.submit.assert_not_called()
                app.player.play.assert_not_called();f.assert_no_hardware(self)
            finally:f.close()

    def test_macro_sweep_is_valid_non_cumulative_and_does_not_raise_master_level(self):
        for scene in performance_scenes():
            p=scene.pipeline;state=(p.instrument,p.effects,p.duet)
            for control in MACROS:
                for value in (0,.1,.5,1):
                    shaped=shape_sound(*state,control,value,p.arp.bpm)
                    again=shape_sound(*shaped,control,value,p.arp.bpm)
                    self.assertEqual(shaped,again)
                    self.assertEqual(shaped[0].output_db,p.instrument.output_db)
                    self.assertEqual(shaped[2].key,p.duet.key)
                    self.assertAlmostEqual(macro_values(*shaped)[control],value)
        for bad in (False,float('nan'),float('inf'),-1,2,'1'):
            with self.assertRaises(ValueError):shape_sound(*state,'Tone',bad)

    def test_companion_zero_keeps_human_key_and_rearms_on_next_phrase(self):
        lead=SilentSynth();r=MidiRuntime(synth=lead)
        d=performance_scenes()[2].pipeline.duet;r.set_duet(d)
        r.submit_message(message(0x90,60,80));blocks(r,SR//3)
        _,_,off=shape_sound(factory(),performance_scenes()[0].pipeline.effects,d,'Companion',0)
        r.set_duet(off);r.render(480)
        self.assertIn((0,60),lead.active);self.assertFalse(r.duet.settings.enabled)
        r.set_duet(d);r.submit_message(message(0x80,60));r.render(480)
        r.submit_message(message(0x90,67,80));blocks(r,SR//4)
        r.submit_message(message(0x80,67));blocks(r,SR)
        self.assertTrue(r.duet.snapshot[0])

    def test_hear_then_your_turn_keeps_solo_scene_solo(self):
        with TemporaryDirectory() as folder:
            f=WorkshopFixture(folder)
            try:
                app=f.app;app.octave=Variable(value='C4-C5');app.note_text=Variable(value='')
                room=PlayRoom(tk.Tcl(),app);app.play_sequence=Mock()
                room.performance.choice.set('Hearth Welcome');room.performance.load();room.performance.hear()
                self.assertEqual(room.mode,'scene_demo');app.play_sequence.assert_called_once()
                room.follow_me();self.assertFalse(app.live.duet_settings.enabled)
                self.assertEqual(app.live.duet_settings.follow,'My playing')
                f.assert_no_hardware(self)
            finally:f.close()

    def test_version_12_migrates_without_changing_legacy_behavior(self):
        old=factory_sounds()[22].pipeline.to_dict();old['schema_version']=12; old.pop('output_gain_db',None)
        old['duet'].pop('behavior');old['duet'].pop('meter')
        for field in (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)):old['effects'].pop(field)
        loaded=Pipeline.from_dict(old)
        self.assertEqual(loaded.duet.behavior,'Together');self.assertEqual(loaded.duet.meter,'4/4')
        bad=loaded.to_dict();bad['duet'].pop('behavior')
        with self.assertRaises(ValueError):Pipeline.from_dict(bad)

    def test_every_scene_renders_audible_bounded_lead_and_companion(self):
        for scene in performance_scenes():
            p=scene.pipeline;r=MidiRuntime(p.instrument);r.set_arp(p.arp);r.set_duet(p.duet)
            r.submit_message(message(0x90,60,85));first=blocks(r,SR//2)
            r.submit_message(message(0x80,60));reply=blocks(r,SR)
            self.assertGreater(np.max(abs(first)),.001,scene.name)
            self.assertTrue(np.isfinite(reply).all(),scene.name)
            self.assertLessEqual(max(abs(first).max(),abs(reply).max()),PEAK_CEILING)
            r.panic();self.assertFalse(r.render(480).any())


class MusicalResponseTests(TestCase):
    def test_answer_waits_for_a_gap_and_new_input_interrupts_the_reply(self):
        d,events=partner('Answer me')
        for note in (60,64,67):
            d.observe(note,85,d._clock);blocks(d,SR//4,held=(note,),bpm=120)
        self.assertFalse(events);self.assertIn('Listening',d.activity)
        blocks(d,SR,bpm=120)
        self.assertGreater(len(events),1);self.assertTrue(all(e[1]>=3*SR//4 for e in events))
        count=len(events);d.observe(72,90,d._clock);blocks(d,SR//3,held=(72,),bpm=120)
        self.assertEqual(len(events),count)
        blocks(d,SR,bpm=120);self.assertGreater(len(events),count)

    def test_answer_uses_melodic_contour_and_phrase_spacing(self):
        d,events=partner('Answer me');d.configure(replace(d.settings,register='Above',adventure=0))
        for note in (60,64,67):
            d.observe(note,90,d._clock);blocks(d,SR//4,held=(note,),bpm=120)
        blocks(d,SR,bpm=120)
        notes=[e[0] for e in events[:3]]
        self.assertEqual(notes,[72,76,79])
        self.assertEqual(events[1][1]-events[0][1],SR//4)

    def test_answer_sample_partition_and_live_meter(self):
        results=[]
        for size in (127,480,1024):
            d,events=partner('Answer me');d.configure(replace(d.settings,meter='3/4'))
            d.observe(60,90,0);blocks(d,12000,size,held=(60,),bpm=120)
            blocks(d,2*SR,size,bpm=120)
            self.assertTrue(all(e[1]<12000+72000 for e in events))
            self.assertFalse(d.snapshot[0]);results.append(events)
        self.assertEqual(results[0],results[1]);self.assertEqual(results[1],results[2])

    def test_support_changes_harmony_with_new_input_before_next_bar(self):
        d,events=partner('Support me');d.observe(60,90,0)
        blocks(d,SR//2,bpm=120,held=(60,))
        original=d.backing.harmony_label
        d.observe(66,110,d._clock);d.observe(69,110,d._clock)
        blocks(d,SR//2,bpm=120,held=(66,69))
        self.assertNotEqual(d.backing.harmony_label,original)

    def test_build_grows_pickups_but_remains_bounded(self):
        d,events=partner('Build with me');d.observe(72,90,0)
        blocks(d,12*SR,bpm=120,held=(72,))
        bass=[e for e in events if e[0]<48]
        early=sum(e[1]<2*SR for e in bass);late=sum(8*SR<=e[1]<10*SR for e in bass)
        self.assertGreater(late,early)
        self.assertLess(len(events),120)
        d.panic();count=len(events);blocks(d,SR);self.assertEqual(len(events),count)

    def test_answer_does_not_train_generated_notes(self):
        heard=[];r=MidiRuntime(synth=SilentSynth(),on_note=lambda *e:heard.append(e))
        r.duet,_=partner('Answer me');r.submit_message(message(0x90,60,85));blocks(r,SR//4)
        r.submit_message(message(0x80,60));blocks(r,2*SR)
        self.assertEqual(len(heard),1)
        r.panic();r.submit_message(message(0x90,67,85));blocks(r,SR//4)
        self.assertEqual(len(heard),2)
