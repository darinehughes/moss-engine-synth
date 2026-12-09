"""Audible identity is in the clock and arrangement, not just preset names."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock
from synth_workshop.jam_circles import jam_circle_presets, jam_patterns
from synth_workshop.jam_styles import JAM_STYLES
from synth_workshop.jam_spaces import JAM_SPACES
from synth_workshop.pipeline import Pipeline
from synth_workshop.engine import SR
from synth_workshop.garden_rhythm import GardenRhythm
from synth_workshop.midi_runtime import MidiRuntime
from synth_workshop.time_signatures import checked_meter
from test_song_garden import companion
from test_duet import blocks


class JamCircleTests(TestCase):
    def test_eight_complete_distinct_circles_save_without_hidden_state(self):
        scenes=jam_circle_presets()
        self.assertEqual(len(scenes),8)
        self.assertEqual({s.pipeline.duet.behavior for s in scenes},set(JAM_STYLES))
        self.assertEqual(len({s.pipeline.instrument.instrument for s in scenes}),7)
        self.assertEqual(len({s.pipeline.drums.tracks for s in scenes}),8)
        self.assertEqual(len(set(JAM_SPACES.values())),8)
        for s in scenes:
            p=s.pipeline
            self.assertEqual(Pipeline.from_dict(p.to_dict()),p)
            self.assertEqual(p.duet.meter,p.drums.meter)
            self.assertTrue(p.drums.grow and p.duet.enabled)
            self.assertEqual(p.model['notes_seen'],0)
            self.assertFalse(p.generative.adaptive or p.generative.predictive_fx)

    def test_first_bar_chord_and_bass_attacks_follow_each_style_at_any_buffer_size(self):
        for scene in jam_circle_presets():
            style=JAM_STYLES[scene.pipeline.duet.behavior]
            results=[]
            for size in (127,1024):
                d,_=companion(scene);b=d.backing
                events=[];original=b._emit
                def emit(synth,note,velocity,duration):
                    kind='bass' if synth is b.bass else 'chord' if note in b._voicing else 'reply'
                    events.append((kind,b._clock,note,velocity,duration))
                    original(synth,note,velocity,duration)
                b._emit=emit
                beat=SR*60/scene.pipeline.arp.bpm;eighth=round(.5*beat)
                ticks=sum(checked_meter(scene.pipeline.duet.meter).bass_groups)
                blocks(d,480,size,bpm=scene.pipeline.arp.bpm)
                self.assertFalse(events)
                d.observe(scene.preview_note,88,d._clock)
                blocks(d,ticks*eighth,size,bpm=scene.pipeline.arp.bpm,held=(scene.preview_note,))
                for kind,slots in (('chord',style.chords),('bass',style.bass)):
                    self.assertEqual(sorted({e[1] for e in events if e[0]==kind}),[480+n*eighth for n in slots],scene.name)
                results.append(events)
            self.assertEqual(*results)

    def test_dub_one_drop_and_house_floor_survive_all_growth_stages(self):
        scenes={s.pipeline.duet.behavior:s for s in jam_circle_presets()}
        for role,expected in (('Dub yard',{8}),('House circle',{0,4,8,12})):
            p=scenes[role].pipeline
            rhythm=GardenRhythm();rhythm.configure(p.drums);rhythm.style=JAM_STYLES[role]
            hits=[];real_hit=rhythm.bank.hit
            rhythm.bank.hit=lambda lane,velocity:hits.append((rhythm.step,lane,velocity))
            for bar in range(8):
                hits.clear()
                for step in range(16):rhythm.hit_step(bar*16+step,bar,step,16,True,110,.8,bar*SR+step*6000,24000)
                self.assertEqual({step for step,lane,v in hits if lane==0},expected)
            rhythm.bank.hit=real_hit
            rhythm.configure(replace(p.drums,muted=(True,)*7))
            for step in range(16):rhythm.hit_step(step,5,step,16,False,110,.8,step*6000,24000)
            self.assertFalse(rhythm.bank.voices)

    def test_turn_handoff_stop_and_rearming_work_in_each_circle(self):
        for scene in jam_circle_presets():
            d,_=companion(scene);b=d.backing;beat=SR*60/scene.pipeline.arp.bpm
            for note in (scene.preview_note,scene.preview_note+7):
                d.observe(note,90,d._clock);blocks(d,round(.5*beat),bpm=scene.pipeline.arp.bpm)
            self.assertTrue(b.handoff.request(b,True))
            ticks=sum(checked_meter(d.settings.meter).bass_groups)
            blocks(d,round((ticks*2+.5)*beat),bpm=scene.pipeline.arp.bpm)
            self.assertEqual(b.handoff.phase,'following')
            d.panic();self.assertIsNone(b._next)
            d.observe(scene.preview_note,80,d._clock);blocks(d,480,bpm=scene.pipeline.arp.bpm)
            self.assertIsNotNone(b._next)

    def test_live_style_change_keeps_physical_key_and_stop_accepts_next_key(self):
        scenes=jam_circle_presets();r=MidiRuntime(scenes[0].pipeline.instrument)
        r.submit_message(0x90|(60<<8)|(90<<16));blocks(r,480)
        for scene in scenes:
            p=scene.pipeline;r.set_duet(p.duet);r.set_arp(p.arp);r.set_garden_pattern(p.drums)
            blocks(r,2400)
            self.assertIn((0,60),r._physical)
            self.assertEqual(r.duet.settings.behavior,p.duet.behavior)
        r.panic();blocks(r,1);self.assertFalse(r._physical)
        r.submit_message(0x90|(67<<8)|(90<<16));blocks(r,2400)
        self.assertIn((0,67),r._physical)

    def test_meter_adaptation_stays_in_range_and_authored_patterns_are_valid(self):
        from synth_workshop.time_signatures import METERS
        from synth_workshop.drums import DrumPattern
        for style in JAM_STYLES.values():
            for meter in METERS.values():
                for kind in ('chords','bass'):
                    self.assertTrue(all(0<=n<sum(meter.bass_groups) for n in style.slots(kind,sum(meter.bass_groups))))
        for p in jam_patterns().values():self.assertEqual(DrumPattern.from_dict(p.to_dict()),p)

    def test_a_short_note_between_chord_stabs_is_remembered_until_the_next_attack(self):
        scene=jam_circle_presets()[1];d,_=companion(scene);b=d.backing
        beat=round(SR*60/scene.pipeline.arp.bpm)
        d.observe(60,90,0);blocks(d,beat,bpm=scene.pipeline.arp.bpm)
        d.observe(68,90,d._clock);blocks(d,1,bpm=scene.pipeline.arp.bpm)
        self.assertNotEqual(b._source_revision,b._voiced_revision)
        blocks(d,beat//2,bpm=scene.pipeline.arp.bpm)
        self.assertEqual(b._source_revision,b._voiced_revision)
        self.assertIn(8,{n%12 for n in b._voicing})

    def test_repeated_comping_does_not_cut_the_same_harmonys_upper_reply(self):
        scene=jam_circle_presets()[1];d,_=companion(scene);b=d.backing
        beat=round(SR*60/scene.pipeline.arp.bpm)
        d.observe(60,90,0);blocks(d,beat,bpm=scene.pipeline.arp.bpm)
        # A held upper answer should survive the next unchanged chord attack.
        b._song_notes[84]=d._clock+4*beat
        b.synth.note_on(84,75)
        blocks(d,beat//2+1,bpm=scene.pipeline.arp.bpm)
        self.assertIn(84,b._song_notes)
