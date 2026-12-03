"""Explicit musical turns: source-only learning, exact clock and safe return."""
from dataclasses import replace
from unittest import TestCase
from synth_workshop.engine import SR
from synth_workshop.midi_runtime import MidiRuntime
from synth_workshop.song_garden_presets import song_garden_presets
from synth_workshop.time_signatures import METERS,checked_meter
from test_song_garden import companion
from test_duet import blocks,SilentSynth
from test_midi_runtime import message


def prepared(meter='4/4',size=480,follow='My playing'):
    scene=song_garden_presets()[0]
    d,events=companion(scene)
    d.configure(replace(d.settings,meter=meter,follow=follow))
    beat=round(SR*60/84)
    for note in (60,64,67,62)*2:
        d.observe(note,95,d._clock)
        blocks(d,round(.5*beat),size,bpm=84)
    return d,events


def enter(d,size=480):
    h=d.backing.handoff
    assert h.request(d.backing,True)
    deadline=d._clock+SR*8
    while h.phase=='queued' and d._clock<deadline:d.render(size,bpm=84)
    assert h.phase=='leading'
    return h


class BandHandoffTests(TestCase):
    def test_idle_chord_and_unsupported_roles_never_arm_audio(self):
        d,_=companion(song_garden_presets()[0]);h=d.backing.handoff
        self.assertFalse(h.request(d.backing,True))
        for n in (60,64,67):d.observe(n,90,0)
        d.render(480,bpm=84)
        self.assertFalse(h.request(d.backing,True))
        d,_=prepared();d.configure(replace(d.settings,behavior='Support me'))
        self.assertFalse(d.backing.handoff.request(d.backing,True))

    def test_two_bar_turn_uses_meter_and_is_partition_independent(self):
        for meter in METERS:
            results=[]
            for size in (127,1024):
                d,events=prepared(meter,size)
                h=enter(d,size)
                start=h.start
                ticks=sum(checked_meter(meter).bass_groups)
                self.assertEqual(h.snapshot,('leading',2))
                self.assertGreater(len(h.slots),1)
                self.assertLessEqual(len(h.slots),8)
                notes_seen=len(d.backing.riff.gestures)
                while h.phase!='following':d.render(size,bpm=84)
                self.assertEqual(d.backing._index//ticks,start+2)
                self.assertEqual(h.label,'Band: your lead again')
                self.assertEqual(len(d.backing.riff.gestures),notes_seen)
                self.assertLessEqual(len(d.backing._song_notes),2)
                results.append(events)
            self.assertEqual(*results,meter)

    def test_manual_follow_releases_only_the_figure_and_keeps_the_groove(self):
        d,_=prepared();h=enter(d)
        chord=d.backing._voicing
        self.assertTrue(d.backing._song_notes)
        self.assertTrue(h.request(d.backing,False))
        self.assertFalse(d.backing._song_notes)
        self.assertEqual(chord,d.backing._voicing)
        self.assertIsNotNone(d.backing._next)
        self.assertEqual(h.snapshot,('following',0))

    def test_explicit_request_can_use_last_phrase_after_a_long_listening_gap(self):
        d,_=prepared()
        blocks(d,20*SR,bpm=84)
        self.assertFalse(d.backing.riff.available(d._clock))
        h=enter(d)
        self.assertEqual(h.phase,'leading')
        self.assertGreaterEqual(len(h.notes),2)

    def test_play_over_solo_then_repeated_riff_reclaims_lead(self):
        d,_=prepared('5/4');h=enter(d)
        # Isolated accents do not steal the band's turn.
        for note in (72,76):
            d.observe(note,100,d._clock);blocks(d,12000,bpm=84)
        self.assertEqual(h.phase,'leading')
        for note in (65,69,72,67)*2:
            d.observe(note,100,d._clock);blocks(d,round(SR*60/84*.25),bpm=84)
        self.assertEqual(h.phase,'following')
        self.assertIn('new riff',h.label)

    def test_running_sequencer_cannot_reclaim_the_turn_as_if_it_were_new_human_input(self):
        d,_=prepared('5/4',follow='Sequencer');h=enter(d)
        for note in (60,64,67,62)*2:
            d.observe(note,100,d._clock);blocks(d,round(SR*60/84*.25),bpm=84)
        self.assertEqual(h.phase,'leading')
        self.assertFalse(h.return_riff.gestures)

    def test_repeated_clicks_do_not_extend_and_tempo_changes_preserve_bar_turn(self):
        d,_=prepared();h=enter(d)
        start=h.start
        self.assertTrue(h.request(d.backing,True));self.assertEqual(h.start,start)
        while h.phase!='following':d.render(480,bpm=132)
        self.assertEqual(d.backing._index//8,start+2)

    def test_meter_change_zero_amount_and_deadline_cancel_turn(self):
        for change in ('meter','amount','deadline'):
            d,_=prepared();h=enter(d)
            settings={'meter':'3/4'} if change=='meter' else {'density':0} if change=='amount' else {'continuation':'Short reply'}
            d.configure(replace(d.settings,**settings))
            blocks(d,2*SR,bpm=84)
            self.assertEqual(h.phase,'following',change)

    def test_band_turn_keeps_the_foundation_in_breathe_and_respects_mutes(self):
        from synth_workshop.garden_rhythm import GardenRhythm
        from test_garden_rhythm import Hits
        p=song_garden_presets()[0].pipeline
        rhythm=GardenRhythm();rhythm.configure(p.drums)
        hits=Hits();rhythm.bank.capture=hits
        rhythm.band_leading=True
        rhythm.hit_step(7*16,7,0,16,False,90,.8,0,24000)
        self.assertTrue(any(e[4]==36 for e in hits.events))
        hits.events.clear()
        rhythm.configure(replace(p.drums,muted=(True,)*7))
        rhythm.hit_step(7*16,7,0,16,False,90,.8,0,24000)
        self.assertFalse(hits.events)

    def test_queued_handoff_is_discarded_by_stop_and_midi_remains_ready(self):
        p=song_garden_presets()[0].pipeline
        r=MidiRuntime(p.instrument,synth=SilentSynth())
        r.set_arp(p.arp);r.set_duet(p.duet)
        for note in (60,64,67,62):
            r.submit_message(message(0x90,note,90));r.render(480)
            r.submit_message(message(0x80,note));r.render(4800)
        r.set_band_lead(True);r.panic();r.render(480)
        self.assertEqual(r.duet.backing.handoff.phase,'following')
        self.assertFalse(r.duet.snapshot[0])
        r.submit_message(message(0x90,67,100));r.render(480)
        self.assertTrue(r.duet.snapshot[0])
        self.assertIn((0,67),r.synth.active)
        for invalid in (1,None,'On'):
            with self.assertRaises(ValueError):r.set_band_lead(invalid)

    def test_panic_clears_active_and_pending_turns(self):
        for start in (False,True):
            d,_=prepared()
            h=enter(d) if start else d.backing.handoff
            if not start:h.request(d.backing,True)
            d.panic()
            self.assertEqual(h.snapshot,('following',0))
            self.assertFalse(h.notes or h.return_riff.gestures)
            self.assertFalse(d.render(480,bpm=84).any())
