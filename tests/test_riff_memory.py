"""Riff recognition must affect music without inventing evidence or feedback."""
from unittest import TestCase
from synth_workshop.riff_memory import RiffMemory
from synth_workshop.song_garden_presets import song_garden_presets
from test_song_garden import companion
from test_duet import blocks
from synth_workshop.engine import SR


class RiffTests(TestCase):
    def test_repeated_transposed_shape_and_syncopation(self):
        m=RiffMemory();beat=24000;clock=0
        for repeat in range(3):
            for note,duration in zip((60,64,67,62),(.5,1,.5,1)):
                m.observe(note+repeat*2,clock)
                m.update(clock,beat)
                clock+=round(duration*beat)
        self.assertTrue(m.following)
        self.assertEqual(m.shape,(0,4,7,2))
        self.assertEqual(m.notes,(64,68,71,66))
        self.assertEqual(m.spacing,(.5,1.,.5,1.))
        m.update(clock+17*beat,beat)
        self.assertFalse(m.following or m.available(clock+17*beat))

    def test_regular_timing_is_not_automatically_a_learned_melody(self):
        for notes in ((60,)*16,(60,64,62,67,69,65,71,62,60,67,65,64)):
            m=RiffMemory()
            for i,note in enumerate(notes):
                m.observe(note,i*12000);m.update(i*12000,24000)
            self.assertFalse(m.following)
        m=RiffMemory()
        for note in (60,64,67,72):m.observe(note,0)
        m.update(0,24000)
        self.assertEqual(len(m.gestures),1)
        self.assertFalse(m.following)

    def test_different_timing_does_not_match_and_new_phrase_loses_following(self):
        m=RiffMemory();clock=0
        for i,note in enumerate((60,64,67,62)*2):
            m.observe(note,clock);m.update(clock,24000)
            clock+=12000 if i<4 else 24000
        self.assertFalse(m.following)
        for i,note in enumerate((60,64,67,62)*3):
            m.observe(note,clock);m.update(clock,24000);clock+=12000
        self.assertTrue(m.following)
        m.observe(73,clock);m.update(clock,24000)
        self.assertFalse(m.following)
        m.reset()
        self.assertFalse(m.gestures or m.shape)

    def test_live_response_is_partition_invariant_and_stops_cleanly(self):
        results=[]
        for size in (127,1024):
            scene=song_garden_presets()[1];d,events=companion(scene)
            beat=SR*60/scene.pipeline.arp.bpm
            for note in (60,64,67,62)*4:
                d.observe(note,100,d._clock)
                blocks(d,round(beat*.5),size,bpm=scene.pipeline.arp.bpm)
            self.assertTrue(d.backing.riff.following)
            self.assertIn('riff',d.backing.rhythm.performance.label)
            # Generated chords/bass/figures never train the riff recognizer.
            self.assertEqual(len(d.backing.riff.gestures),16)
            blocks(d,round(beat*12),size,bpm=scene.pipeline.arp.bpm)
            results.append(events)
            d.panic()
            self.assertFalse(d.backing.riff.gestures or d.backing.riff.shape)
            self.assertFalse(d.render(480,bpm=scene.pipeline.arp.bpm).any())
        self.assertEqual(*results)

    def test_recognized_motif_influences_harmony_not_just_a_label(self):
        from synth_workshop.song_garden import harmony
        scene=song_garden_presets()[0]
        d,_=companion(scene);b=d.backing
        b._melody=60
        b.riff.following=True
        b.riff.notes=(65,69,72,60)
        first=harmony(b,0,(),None,False)[0]
        b.riff.notes=(60,64,67,60)
        second=harmony(b,0,(),None,False)[0]
        self.assertNotEqual(first,second)
