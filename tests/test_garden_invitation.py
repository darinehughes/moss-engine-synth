"""Musical invitations, room for a reply and immediate return to supporting."""
from dataclasses import replace
from unittest import TestCase
from synth_workshop.engine import SR
from synth_workshop.backing import PARENT_SCALES
from synth_workshop.song_garden_presets import song_garden_presets
from test_song_garden import companion
from test_duet import blocks


def phrase(d,bpm,size=480,notes=(60,64,67,69)):
    for note in notes:
        d.observe(note,95,d._clock)
        blocks(d,round(SR*60/bpm*.5),size,bpm=bpm)


def listen(d,bpm,bars=14,size=480,held=()):
    from synth_workshop.time_signatures import checked_meter
    end=d._clock+round(bars*checked_meter(d.settings.meter).quarters*SR*60/bpm)
    calls=[];last=0
    while d._clock<end:
        d.render(min(size,end-d._clock),bpm=bpm,held=held)
        inv=d.backing.invitation
        if inv.number!=last:
            calls.append((inv.number,inv.variant,inv.start));last=inv.number
    return calls


class GardenInvitationTests(TestCase):
    def test_phrase_gets_new_rhythms_and_contours_with_breathing_room_in_each_meter(self):
        for scene in song_garden_presets():
            d,events=companion(scene);bpm=scene.pipeline.arp.bpm
            phrase(d,bpm);calls=listen(d,bpm)
            self.assertGreaterEqual(len(calls),3)
            self.assertEqual(len({call[1] for call in calls[:3]}),3)
            self.assertTrue(all(b[2]-a[2]>=3 for a,b in zip(calls,calls[1:])))
            self.assertTrue(all((event[0]-d.settings.key)%12 in PARENT_SCALES[d.settings.scale] for event in events))
            self.assertLessEqual(len(d.backing._song_notes),2)

    def test_one_chord_or_single_key_does_not_masquerade_as_a_phrase(self):
        for notes in ((60,),(60,64,67,72)):
            d,_=companion(song_garden_presets()[0])
            for note in notes:d.observe(note,90,0)
            self.assertFalse(listen(d,84,bars=8))

    def test_sustained_key_is_not_a_pause(self):
        d,_=companion(song_garden_presets()[0]);phrase(d,84)
        self.assertFalse(listen(d,84,bars=6,held=(69,)))

    def test_return_interrupts_invitation_and_stop_forgets_it(self):
        d,_=companion(song_garden_presets()[0]);phrase(d,84)
        while not d.backing.invitation.label:d.render(480,bpm=84)
        d.observe(72,105,d._clock)
        self.assertIsNone(d.backing.invitation.start);self.assertFalse(d.backing._song_notes)
        d.render(480,bpm=84,held=(72,));self.assertTrue(d.snapshot[0])
        d.panic();self.assertEqual(d.backing.invitation.number,0)
        self.assertFalse(d.backing.invitation.label)

    def test_question_is_followed_by_a_bar_without_upper_figures(self):
        d,_=companion(song_garden_presets()[0]);phrase(d,84)
        while d.backing.invitation.label!='Band: your turn':d.render(480,bpm=84)
        start=len(d.synth.events);bar=d.backing._index//8
        while d.backing._index//8==bar:d.render(480,bpm=84)
        # Chord change is on the boundary. No upper voice note-ons inside rest.
        ons=[event for event in d.synth.events[start:] if event[1]=='on']
        self.assertLessEqual(len(ons),4)

    def test_invitations_are_partition_invariant_and_dont_extend_reply_deadline(self):
        results=[]
        for size in (127,1024):
            d,events=companion(song_garden_presets()[1]);phrase(d,102,size)
            listen(d,102,bars=6,size=size);results.append(events)
        self.assertEqual(*results)
        d,_=companion(song_garden_presets()[0]);d.configure(replace(d.settings,continuation='4 bars'))
        phrase(d,84);listen(d,84,bars=6)
        self.assertFalse(d.snapshot[0]);self.assertFalse(d.backing.invitation.label)

    def test_human_contour_changes_the_offer_without_feeding_back_generated_notes(self):
        contours=[]
        for notes in ((60,64,67,69),(76,74,72,69)):
            d,events=companion(song_garden_presets()[0]);phrase(d,84,notes=notes)
            listen(d,84,bars=3)
            self.assertEqual(len(d.backing.phrase),4)
            contours.append(events)
        self.assertNotEqual(*contours)
