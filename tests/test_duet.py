from synth_workshop.fx_format import _LOAFIAN_DEFAULTS
from synth_workshop.fx_format import _PLAYFUL_DEFAULTS, _AMBIENT_DEFAULTS
from synth_workshop.fx_format import _DREAM_DEFAULTS
from synth_workshop.compressor import DEFAULTS as COMP_DEFAULTS
"""Direct melody, independent partner, safety and persistence without devices."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from synth_workshop.duet import Duet,DuetSettings,SCALES
from synth_workshop.midi_runtime import MidiRuntime,ArpSettings
from synth_workshop.pipeline import Pipeline,save_pipeline,load_pipeline
from synth_workshop.factory_sounds import duet_sounds
from synth_workshop.performance import DuetPerformance,render_performance
from synth_workshop.engine import SR,NoteEvent,PEAK_CEILING
from synth_workshop.presets import factory
from test_midi_runtime import FakeSynth,message
from test_pipeline import WorkshopFixture


class SilentSynth(FakeSynth):
    def render(self,frames):
        self.clock+=frames
        return np.zeros((frames,2),np.float32)


def blocks(engine,frames,size=480,**kwargs):
    return np.concatenate([engine.render(min(size,frames-i),**kwargs) for i in range(0,frames,size)])


class DuetTests(unittest.TestCase):
    def test_main_level_also_controls_companion(self):
        outputs=[]
        for level in (-18,-30):
            runtime=MidiRuntime(factory().changed(output_db=level),synth=SilentSynth())
            runtime.set_duet(DuetSettings(enabled=True,density=1))
            runtime.submit_message(message(0x90,67,90))
            outputs.append(blocks(runtime,SR))
        self.assertTrue(outputs[0].any())
        np.testing.assert_allclose(outputs[1],outputs[0]*10**(-12/20),atol=1e-7)

    def test_disabling_partner_preserves_held_melody_and_fast_tempo_releases_old_gates(self):
        lead=SilentSynth();runtime=MidiRuntime(synth=lead)
        runtime.set_duet(DuetSettings(enabled=True,density=1))
        runtime.submit_message(message(0x90,67,90));blocks(runtime,SR)
        runtime.set_duet(DuetSettings(enabled=False));runtime.render(480)
        self.assertIn((0,67),lead.active)
        runtime.submit_message(message(0x80,67));runtime.render(480)
        self.assertNotIn((0,67),lead.active)
        partner=SilentSynth();duet=Duet(synth=partner)
        duet.configure(DuetSettings(enabled=True,density=1))
        duet.observe(67,90,0)
        blocks(duet,13000,bpm=60,held=(67,))
        self.assertTrue(partner.active)
        blocks(duet,20000,bpm=160,held=(67,))
        self.assertLessEqual(len(partner.active),1)
        blocks(duet,SR,bpm=160)
        self.assertFalse(partner.active)

    def test_human_melody_stays_direct_and_partner_offs_never_release_it(self):
        lead,partner=SilentSynth(),SilentSynth()
        observed=[]
        runtime=MidiRuntime(synth=lead,on_note=lambda *args:observed.append(args))
        runtime.duet=Duet(synth=partner)
        runtime.set_duet(DuetSettings(enabled=True,density=1))
        self.assertFalse(runtime.render(480).any())
        self.assertFalse(any(e[1]=='on' for e in partner.events))
        runtime.submit_message(message(0x90,67,97))
        blocks(runtime,2*SR)
        self.assertEqual([e[3:] for e in lead.events if e[1]=='on'],[(67,97)])
        self.assertIn((0,67),lead.active)
        self.assertFalse(any(e[1]=='off' for e in lead.events))
        generated=[e[3] for e in partner.events if e[1]=='on']
        self.assertGreater(len(generated),2)
        self.assertTrue(all(36<=n<67 and n%12 in SCALES['Major pentatonic'] for n in generated))
        self.assertEqual(len(observed),1)
        runtime.submit_message(message(0x80,67))
        blocks(runtime,2*SR)
        self.assertNotIn((0,67),lead.active)
        self.assertFalse(runtime.duet.snapshot[0])
        count=len([e for e in partner.events if e[1]=='on'])
        blocks(runtime,SR)
        self.assertEqual(len([e for e in partner.events if e[1]=='on']),count)

    def test_exact_timing_is_partition_invariant_and_quiet_after_phrase(self):
        outputs=[];event_lists=[]
        settings=DuetSettings(enabled=True,density=.8,adventure=.65,register='Above')
        for size in (127,480,1024):
            events=[]
            engine=Duet(on_generated=lambda *args:events.append(args))
            engine.configure(settings);engine.observe(60,90,0)
            outputs.append(blocks(engine,4*SR,size))
            event_lists.append(events)
            self.assertFalse(engine.snapshot[0])
            self.assertTrue(events)
            self.assertEqual(events[0][1],round(SR*60/96*.25))
            self.assertTrue(all(e[1]<round(2*SR*60/96) for e in events))
        for output,events in zip(outputs[1:],event_lists[1:]):
            np.testing.assert_array_equal(output,outputs[0])
            self.assertEqual(events,event_lists[0])
        self.assertLessEqual(abs(outputs[0]).max(),PEAK_CEILING)

    def test_sustain_stop_channel_mode_and_new_note_rearm_both_voices(self):
        runtime=MidiRuntime()
        runtime.set_duet(DuetSettings(enabled=True,density=1))
        runtime.submit_message(message(0x90,60,100))
        runtime.submit_message(message(0xB0,64,127))
        runtime.submit_message(message(0x80,60))
        blocks(runtime,2*SR)
        self.assertTrue(runtime.duet.snapshot[0])
        runtime.panic()
        self.assertFalse(runtime.render(480).any())
        self.assertFalse(runtime.duet.snapshot[0])
        runtime.submit_message(message(0x90,64,100))
        self.assertTrue(blocks(runtime,SR).any())
        self.assertTrue(runtime.duet.snapshot[0])
        runtime.submit_message(message(0xB0,120,0))
        self.assertFalse(runtime.render(480).any())
        self.assertFalse(runtime.duet.snapshot[0])
        runtime.submit_message(message(0x90,67,90));blocks(runtime,SR)
        runtime.submit_message(message(0xB0,123,0));blocks(runtime,SR)
        self.assertFalse(runtime.duet.snapshot[0])

    def test_arp_and_duet_switching_has_one_owner_of_direct_notes(self):
        runtime=MidiRuntime()
        runtime.set_arp(ArpSettings(enabled=True))
        runtime.set_duet(DuetSettings(enabled=True))
        runtime.render(1)
        self.assertFalse(runtime.arp.enabled)
        self.assertTrue(runtime.duet.settings.enabled)
        runtime.set_arp(ArpSettings(enabled=True));runtime.render(1)
        self.assertFalse(runtime.duet.settings.enabled)
        self.assertTrue(runtime.arp.enabled)

    def test_strict_settings_pipeline_roundtrip_and_legacy_loads_with_duet_off(self):
        sound=duet_sounds()[0].pipeline
        with TemporaryDirectory() as folder:
            path=Path(folder)/'duet.json';save_pipeline(path,sound)
            self.assertEqual(load_pipeline(path),sound)
        legacy=sound.to_dict();legacy['schema_version']=5; legacy.pop('output_gain_db',None);legacy.pop('duet')
        legacy.pop('drums')
        for field in COMP_DEFAULTS | (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)):legacy['effects'].pop(field)
        self.assertFalse(Pipeline.from_dict(legacy).duet.enabled)
        for change in ({'key':True},{'scale':[]},{'density':float('nan')},{'output_db':0},
                       {'enabled':1},{'instrument':'unknown'},{'seed':-1}):
            with self.assertRaises(ValueError):DuetSettings.from_dict({**sound.duet.to_dict(),**change})
        with self.assertRaises(ValueError):replace(sound,arp=ArpSettings(enabled=True))
        with self.assertRaises(ValueError):DuetSettings.from_dict({**sound.duet.to_dict(),'playing':True})

    def test_ui_control_recall_silent_loading_and_export_preserve_duet(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app
                app.duet_panel.enabled.set('On');app.duet_panel.changed()
                self.assertTrue(app.live.duet_settings.enabled)
                self.assertTrue(app.generative_panel.current().predictive)
                self.assertFalse(app.live.arp_on)
                self.assertFalse(app.live._render_audio(480).any())
                self.assertIsInstance(app.snapshot()[1],DuetPerformance)
                app.live.arp_enabled.set('On');app.live.update_arp()
                self.assertFalse(app.live.duet_settings.enabled)
                self.assertEqual(app.duet_panel.enabled.get(),'Off')
                for entry in duet_sounds():
                    app.apply_pipeline(entry.pipeline)
                    self.assertEqual(app.pipeline_snapshot(),entry.pipeline)
                    self.assertEqual(app.duet_panel.current(),entry.pipeline.duet)
                    self.assertFalse(app.live._render_audio(480).any())
                app.stop();self.assertFalse(app.live._render_audio(480).any())
                app.restore_approved()
                self.assertFalse(app.live.duet_settings.enabled)
                fixture.assert_no_hardware(self)
            finally:fixture.close()

    def test_wav_preview_has_both_parts_and_midi_guide_keeps_human_notes(self):
        notes=(NoteEvent(60,0,.2,85),NoteEvent(64,.4,.3,80),NoteEvent(67,.8,.25,90))
        settings=DuetSettings(enabled=True,density=1)
        performance=DuetPerformance(notes,settings,120)
        wet=render_performance(factory(),performance)
        dry=render_performance(factory(),replace(performance,settings=replace(settings,enabled=False)))
        self.assertEqual(performance.midi_events(),notes)
        self.assertFalse(np.array_equal(wet.audio,dry.audio))
        self.assertTrue(np.isfinite(wet.audio).all())
        self.assertLessEqual(abs(wet.audio).max(),PEAK_CEILING)
        with self.assertRaises(ValueError):render_performance(factory(),replace(performance,source=()))
