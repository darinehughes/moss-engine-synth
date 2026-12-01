"""Remember a recently earned groove without mistaking every return for it."""
from unittest import TestCase
from dataclasses import replace
from synth_workshop.groove_memory import GrooveMemory
from synth_workshop.song_garden_presets import song_garden_presets
from synth_workshop.engine import SR
from test_song_garden import companion
from test_duet import blocks
from test_garden_rhythm import Hits


def teach(memory,pattern=(.5,),beat=24000):
    clock=0
    for index in range(32):
        memory.observe(clock,70);memory.update(clock,beat,4)
        if index<31:clock+=round(pattern[index%len(pattern)]*beat)
    return clock


class GrooveReturnTests(TestCase):
    def test_matching_return_recalls_development_after_three_gestures(self):
        m=GrooveMemory();clock=teach(m);saved=m.investment
        self.assertGreater(saved,.9)
        clock+=10*24000;m.update(clock,24000,4)
        for index in range(3):
            m.observe(clock,50);m.update(clock,24000,4);clock+=12000
            if index<2:self.assertFalse(m.returning)
        self.assertTrue(m.supporting);self.assertTrue(m.returning)
        self.assertGreaterEqual(m.investment,.6*saved)
        self.assertEqual(m.label,'Band: back in your groove')
        self.assertEqual(m.velocity,50) # Do not restore old loudness/touch.
        m.update(clock+12*24000,24000,4,held=(72,))
        self.assertTrue(m.engaged) # The recognized return can end on a held note.

    def test_new_rhythm_does_not_borrow_old_confidence(self):
        m=GrooveMemory();clock=teach(m)+10*24000;m.update(clock,24000,4)
        for index in range(3):
            m.observe(clock,110);m.update(clock,24000,4);clock+=24000
        self.assertFalse(m.returning);self.assertFalse(m.supporting)
        for index in range(8):
            m.observe(clock,110);m.update(clock,24000,4);clock+=24000
        self.assertTrue(m.supporting);self.assertFalse(m.returning)
        self.assertEqual(m.remembered,(1.,))

    def test_syncopated_return_can_start_on_either_part_of_the_pattern(self):
        for pattern in ((.5,1.),(1.,.5)):
            m=GrooveMemory();clock=teach(m,(.5,1.))+10*24000;m.update(clock,24000,4)
            for i in range(3):
                m.observe(clock,70);m.update(clock,24000,4)
                if i<2:clock+=round(pattern[i]*24000)
            self.assertTrue(m.returning)
            self.assertFalse(m.space_at(clock+round(pattern[0]*24000),24000))

    def test_chords_do_not_fake_a_return_and_memory_expires_or_resets(self):
        for reset in (False,True):
            m=GrooveMemory();clock=teach(m)
            if reset:m.reset();clock+=10*24000
            else:clock+=40*24000;m.update(clock,24000,4)
            for i in range(3):
                m.observe(clock,90);m.update(clock,24000,4);clock+=12000
            self.assertFalse(m.returning);self.assertFalse(m.remembered)
        m=GrooveMemory();clock=teach(m)+10*24000;m.update(clock,24000,4)
        for i in range(6):m.observe(clock+i*120,90)
        m.update(clock+1000,24000,4)
        self.assertFalse(m.returning);self.assertEqual(len(m.onsets),1)

    def test_memory_is_bounded_and_a_rest_is_not_learned_as_an_interval(self):
        m=GrooveMemory();clock=teach(m)+4*24000;m.update(clock,24000,4)
        m.observe(clock,70);m.update(clock,24000,4)
        self.assertEqual(len(m.onsets),1);self.assertEqual(m.remembered,(.5,))
        for i in range(80):
            clock+=12000;m.observe(clock,70);m.update(clock,24000,4)
        self.assertLessEqual(len(m.onsets),32);self.assertLessEqual(len(m.remembered),4)

    def test_real_band_returns_in_each_meter_and_events_ignore_buffer_partition(self):
        for scene in song_garden_presets():
            results=[]
            for size in (127,1024):
                p=scene.pipeline;d,events=companion(scene);beat=SR*60/p.arp.bpm
                d.backing.rhythm.configure(p.drums);hits=Hits();d.backing.rhythm.bank.capture=hits
                for i in range(24):
                    d.observe((60,64,67,64)[i%4],65,d._clock)
                    blocks(d,round(.5*beat),size,bpm=p.arp.bpm)
                blocks(d,round(10*beat),size,bpm=p.arp.bpm)
                for i in range(3):
                    d.observe((67,69,72)[i],55,d._clock)
                    blocks(d,round(.5*beat),size,bpm=p.arp.bpm)
                m=d.backing.rhythm.performance
                self.assertTrue(m.returning);self.assertGreater(m.investment,.5)
                self.assertFalse(d.backing.invitation.label)
                results.append((events,hits.events))
                d.panic();self.assertFalse(d.backing.rhythm.performance.remembered)
            self.assertEqual(*results)

    def test_continuation_deadline_still_stops_and_new_session_starts_fresh(self):
        scene=song_garden_presets()[0];d,_=companion(scene)
        d.configure(replace(d.settings,continuation='4 bars'));beat=SR*60/84
        for _ in range(24):
            d.observe(60,70,d._clock);blocks(d,round(.5*beat),bpm=84)
        blocks(d,round(18*beat),bpm=84);self.assertFalse(d.snapshot[0])
        d.observe(60,70,d._clock);blocks(d,480,bpm=84)
        self.assertFalse(d.backing.rhythm.performance.remembered)
        self.assertFalse(d.backing.rhythm.performance.returning)
