from synth_workshop.loafian_pedals import DEFAULTS as LOAFIAN_DEFAULTS
from synth_workshop.ambient_pedals import DEFAULTS as AMBIENT_DEFAULTS
"""Growing rhythm, exact capture timing and exclusive transport ownership."""
from dataclasses import replace
from tempfile import TemporaryDirectory
from unittest import TestCase
import numpy as np
from synth_workshop.song_garden_presets import song_garden_presets
from synth_workshop.midi_runtime import MidiRuntime
from synth_workshop.pipeline import Pipeline
from synth_workshop.drums import DrumPattern
from synth_workshop.engine import SR
from synth_workshop.time_signatures import checked_meter
from synth_workshop.performance import DuetPerformance,render_performance
from synth_workshop.engine import NoteEvent
from test_live_panel import PanelFixture,message


class Hits:
    def __init__(self):self.events=[]
    def event(self,*args):self.events.append(args)


def runtime(p):
    r=MidiRuntime(p.instrument);r.set_arp(p.arp);r.set_duet(p.duet);r.set_garden_pattern(p.drums)
    hits=Hits();r.duet.backing.rhythm.bank.capture=hits
    return r,hits


def blocks(r,frames,size=480):
    return np.concatenate([r.render(min(size,frames-i)) for i in range(0,frames,size)])


class GardenRhythmTests(TestCase):
    def test_one_key_builds_and_pulls_back_in_every_garden_meter(self):
        for scene in song_garden_presets():
            p=scene.pipeline;r,hits=runtime(p)
            self.assertFalse(r.render(480).any());self.assertFalse(hits.events)
            r.submit_message(message(0x90,60,85));blocks(r,12000)
            r.submit_message(message(0x80,60))
            beat=SR*60/p.arp.bpm;eighth=round(.5*beat);ticks=sum(checked_meter(p.duet.meter).bass_groups)
            origin=480  # The player's first key is the band's downbeat.
            blocks(r,8*ticks*eighth)
            counts=[sum(origin+bar*ticks*eighth<=e[0]<origin+(bar+1)*ticks*eighth for e in hits.events) for bar in range(8)]
            self.assertLess(counts[0],min(counts[1:3]));self.assertGreater(min(counts[3:6]),max(counts[1:3]))
            self.assertLess(max(counts[6:8]),min(counts[3:6]));self.assertTrue(r.duet.continuing)
            self.assertTrue(all(e[1:4]==(4,'hit',9) and 1<=e[5]<=110 for e in hits.events))
            self.assertLessEqual(len(r.duet.backing.rhythm.bank.voices),32)

    def test_swing_audio_and_events_are_block_size_independent(self):
        p=song_garden_presets()[1].pipeline;p=replace(p,drums=replace(p.drums,swing=.31))
        result=[]
        for size in (127,480,1024):
            r,hits=runtime(p);r.submit_message(message(0x90,60,85));blocks(r,12000,size)
            r.submit_message(message(0x80,60));audio=blocks(r,7*SR,size)
            result.append((audio,hits.events))
        for audio,events in result[1:]:
            np.testing.assert_array_equal(result[0][0],audio);self.assertEqual(result[0][1],events)

    def test_muted_cleared_and_disabled_patterns_have_no_hidden_fills(self):
        p=song_garden_presets()[0].pipeline
        patterns=(replace(p.drums,muted=(True,)*7),replace(p.drums,tracks=tuple((0,)*len(row) for row in p.drums.tracks)),replace(p.drums,grow=False))
        for pattern in patterns:
            r,hits=runtime(replace(p,drums=pattern));r.submit_message(message(0x90,60,85));blocks(r,19*SR)
            self.assertFalse(hits.events)

    def test_stop_reply_limit_and_next_key_clear_and_rearm_the_same_clock(self):
        p=song_garden_presets()[0].pipeline;r,hits=runtime(p)
        r.submit_message(message(0x90,60,85));blocks(r,12000);r.submit_message(message(0x80,60));blocks(r,4*SR)
        self.assertTrue(hits.events);r.panic();self.assertFalse(r.render(480).any())
        count=len(hits.events);blocks(r,SR);self.assertEqual(len(hits.events),count)
        r.submit_message(message(0x90,67,85));blocks(r,2*SR);self.assertEqual(r.duet.backing.song_stage,'Seed')
        self.assertGreater(len(hits.events),count)
        r.set_duet(replace(p.duet,continuation='1 bar'));r.submit_message(message(0x80,67));blocks(r,5*SR)
        count=len(hits.events);blocks(r,2*SR);self.assertEqual(len(hits.events),count)
        self.assertIsNone(r.duet.backing.rhythm.next)

    def test_edits_tempo_and_meter_changes_keep_hits_ordered_and_in_range(self):
        p=song_garden_presets()[0].pipeline;r,hits=runtime(p);r.submit_message(message(0x90,60,85))
        blocks(r,4*SR);p2=song_garden_presets()[1].pipeline
        r.set_garden_pattern(p2.drums);r.set_duet(replace(p.duet,meter='3/4'));r.set_arp(replace(p.arp,bpm=132))
        blocks(r,6*SR);r.set_garden_pattern(replace(p2.drums,muted=(True,)*7));count=len(hits.events)
        blocks(r,SR);self.assertEqual(len(hits.events),count)
        self.assertEqual([e[0] for e in hits.events],sorted(e[0] for e in hits.events))

    def test_old_states_remain_quiet_and_new_state_is_strict(self):
        p=song_garden_presets()[0].pipeline
        self.assertEqual(Pipeline.from_dict(p.to_dict()),p)
        old=p.to_dict();old['schema_version']=15;old.pop('output_gain_db');old['drums'].pop('grow');old['drums'].pop('kit');old['drums']['version']=1
        for field in AMBIENT_DEFAULTS | LOAFIAN_DEFAULTS:old['effects'].pop(field)
        restored=Pipeline.from_dict(old);self.assertFalse(restored.drums.grow);self.assertEqual(restored.output_gain_db,0)
        for bad in (1,'On',None):
            value=p.drums.to_dict();value['grow']=bad
            with self.assertRaises(ValueError):DrumPattern.from_dict(value)

    def test_manual_loop_replaces_growth_and_growth_can_take_back_rhythm(self):
        with TemporaryDirectory() as folder:
            f=PanelFixture(folder);self.addCleanup(f.close);live=f.panel;p=song_garden_presets()[0].pipeline
            states=[];live.on_drums_state=states.append
            live.set_duet(p.duet);live.configure_drums(p.drums,p.sequence,p.arp.bpm)
            live.runtime.submit_message(message(0x90,60,85));live._render_audio(480)
            self.assertTrue(live.garden_drums_active)
            live.start_drums(p.drums);live._render_audio(480)
            self.assertFalse(states[-1].grow);self.assertFalse(live.garden_drums_active);self.assertTrue(live.drums.snapshot[0])
            live.configure_drums(p.drums,p.sequence,p.arp.bpm);live._render_audio(480)
            self.assertTrue(live.garden_drums_active);self.assertFalse(live.drums.snapshot[0])

    def test_offline_preview_includes_the_same_growing_drums(self):
        p=song_garden_presets()[0].pipeline
        source=DuetPerformance((NoteEvent(60,0,.25,85),),replace(p.duet,continuation='1 bar'),p.arp.bpm,drums=p.drums)
        with_drums=render_performance(p.instrument,source).audio
        without=render_performance(p.instrument,replace(source,drums=replace(p.drums,grow=False))).audio
        self.assertGreater(float(np.linalg.norm(with_drums-without)),.01)
