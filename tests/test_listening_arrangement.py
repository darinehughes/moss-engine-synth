"""Musical event expectations from the actual backing transport, device free."""
from dataclasses import replace
from unittest import TestCase
from synth_workshop.generative import PredictionPlan
from synth_workshop.jam_circles import jam_circle_presets
from synth_workshop.song_garden import harmony
from synth_workshop.song_garden_presets import song_garden_presets
from synth_workshop.time_signatures import checked_meter
from test_song_garden import companion


BEAT=24000
PLAN=PredictionPlan((7,)*64,(1.,)*64,(True,)*64)


def advance(d,frames,size=1024,bpm=120,**kwargs):
    while frames:
        length=min(size,frames)
        d.render(length,bpm=bpm,**kwargs)
        frames-=length


def play(d,notes,gap=BEAT//2,**kwargs):
    for note in notes:
        d.observe(note,92,d._clock)
        advance(d,gap,**kwargs)


class ListeningArrangementTests(TestCase):
    def test_transposed_phrase_predicts_an_unplayed_note_only_with_agreement(self):
        for middle,expected in ((72,59),(75,None)):
            d,_=companion(song_garden_presets()[0])
            play(d,(60,62,65,64,68,70,73,middle,55,57,60),BEAT,prediction=PLAN)
            self.assertFalse(d.backing.riff.following)
            if expected is None:
                self.assertIsNone(d.backing.form.estimate)
            else:
                self.assertEqual(d.backing.form.estimate,(expected,11*BEAT))
                self.assertEqual(d.backing.forecast,expected)
                self.assertEqual(d.backing.form.cue,'Answering between notes')

    def test_prediction_reserves_the_attack_and_releases_early_on_new_input(self):
        for enabled in (False,True):
            d,events=companion(song_garden_presets()[0])
            prediction=PLAN if enabled else None
            play(d,(60,64,67,69,60,64,67),BEAT,prediction=prediction)
            d.observe(69,95,d._clock)
            advance(d,BEAT//2+1,prediction=prediction)
            b=d.backing
            if not enabled:
                self.assertIsNone(b.form.pickup)
                continue
            self.assertEqual(b.forecast,60)
            note=b.form.pickup
            self.assertIn(note,b._song_notes)
            self.assertNotIn(note%12,(60%12,69%12))
            self.assertLess(b._song_notes[note],8*BEAT)
            d.observe(65,92,d._clock)
            self.assertNotIn(note,b._song_notes)
            self.assertFalse(b.form.cue)
            self.assertEqual(len(b.phrase),9)

    def test_a_missed_eighth_note_gets_one_answer_and_a_breath(self):
        results=[]
        for size in (127,1024):
            d,events=companion(song_garden_presets()[0])
            play(d,(60,64,67,69)*2,size=size,prediction=PLAN)
            b=d.backing
            advance(d,BEAT//2+1,size,prediction=PLAN)
            self.assertEqual(b.form.cue,'Answering your pause')
            self.assertIsNotNone(b.form.pickup)
            before=len(events)
            advance(d,BEAT,size,prediction=PLAN)
            self.assertFalse(b._song_notes)
            self.assertTrue(all(n<60 for n,_,_,_ in events[before:]))
            self.assertEqual(len(b.riff.gestures),8)
            results.append(events)
        self.assertEqual(*results)

    def test_form_follows_energy_and_recalls_the_actual_theme_after_a_break(self):
        for busy in (False,True):
            d,events=companion(song_garden_presets()[0])
            theme=(60,64,67,69)
            play(d,theme*2)
            bar=4*BEAT
            advance(d,7*bar+1)
            self.assertEqual(d.backing.form.section,'Chorus')
            if busy:
                play(d,theme*8)
            else:
                advance(d,4*bar)
            self.assertEqual(d.backing.form.section,'Bridge' if busy else 'Breakdown')
            advance(d,4*bar)
            self.assertEqual(d.backing.form.section,'Return')
            self.assertEqual(d.backing.form.theme,theme)
            if not busy:
                self.assertEqual(d.backing.form.cue,'Your theme returns')
                self.assertIn(d.backing.form.pickup,d.backing._song_notes)
                self.assertFalse(d.backing.riff.notes)
                self.assertEqual(len(d.backing.phrase),8)
            d.panic()
            self.assertEqual(d.backing.form.snapshot,('',''))
            self.assertFalse(d.backing.form.theme)

    def test_jazz_pair_swings_and_recovers_downbeat_with_matching_drum_grid(self):
        scene=jam_circle_presets()[0]
        results=[]
        for size in (127,1024):
            d,events=companion(scene)
            b=d.backing
            b.rhythm.configure(replace(scene.pipeline.drums,swing=.3))
            steps=[]
            real=b.rhythm.hit_step
            def record(index,*args):
                steps.append((index,b._clock))
                real(index,*args)
            b.rhythm.hit_step=record
            d.observe(60,89,0)
            advance(d,3*BEAT+1,size)
            self.assertEqual(b.next_bar_frame(),6*BEAT)
            advance(d,3*BEAT,size)
            self.assertEqual(b.last_bar_frame,6*BEAT)
            self.assertEqual(dict(steps)[14],3*BEAT+16000)
            self.assertEqual(dict(steps)[16],4*BEAT)
            self.assertEqual([n for n,_ in steps],list(range(25)))
            self.assertEqual(b.next_bar_frame(),9*BEAT)
            results.append((events,steps))
        self.assertEqual(*results)

    def test_each_circle_has_its_own_two_bar_comping_and_bass_pulse(self):
        signatures=set()
        for scene in jam_circle_presets():
            d,_=companion(scene)
            b=d.backing
            bar=round(BEAT*checked_meter(scene.pipeline.duet.meter).quarters)
            attacks=[set(),set()]
            emit=b._emit
            def record(synth,note,velocity,duration):
                if synth is b.bass or note in b._voicing:
                    attacks[int(synth is b.bass)].add(b._clock)
                emit(synth,note,velocity,duration)
            b._emit=record
            d.observe(scene.preview_note,88,0)
            advance(d,2*bar)
            first,second=({time for time in attacks[0] if time<bar},
                          {time-bar for time in attacks[0] if time>=bar})
            self.assertNotEqual(first,second,scene.name)
            signatures.add(tuple(tuple(sorted(a)) for a in attacks))
        self.assertEqual(len(signatures),8)

    def test_finish_resolves_home_in_all_circles_then_rearms_without_panic(self):
        for scene in (*song_garden_presets(),*jam_circle_presets()):
            d,events=companion(scene)
            b=d.backing
            b.rhythm.configure(scene.pipeline.drums)
            self.assertFalse(b.request_ending())
            bar=round(BEAT*checked_meter(scene.pipeline.duet.meter).quarters)
            d.observe(scene.preview_note or 60,90,0)
            advance(d,BEAT)
            self.assertTrue(b.request_ending())
            self.assertFalse(b.handoff.request(b,True))
            advance(d,bar-BEAT+1)
            self.assertEqual(b.form.section,'Outro')
            self.assertEqual(b._degree,4)
            self.assertTrue(b.request_ending())
            advance(d,bar)
            self.assertEqual(b.form.section,'Final chord')
            self.assertEqual(b._bass_note%12,d.settings.key)
            self.assertEqual({n%12 for n in b._voicing},set(b._pcs))
            before=len(events)
            advance(d,2*bar)
            self.assertEqual(len(events),before)
            self.assertFalse(b.snapshot[0] or b._song_notes or b._voicing or b.bass.active)
            self.assertIsNone(b.next_bar_frame())
            self.assertFalse(b.request_ending())
            d.observe(scene.preview_note or 60,85,d._clock)
            advance(d,1)
            self.assertEqual(b.form.section,'Intro')
            self.assertEqual(b.last_bar_frame,d._clock-1)
            self.assertEqual(len(b.phrase),1)

    def test_meter_change_and_panic_cancel_pending_ending(self):
        d,_=companion(song_garden_presets()[0])
        play(d,(60,64,67,69))
        b=d.backing
        b.request_ending()
        advance(d,1,meter='3/4')
        self.assertFalse(b.form.ending)
        self.assertEqual(b.next_bar_frame(),2*BEAT+3*BEAT)
        self.assertTrue(b.request_ending())
        d.panic()
        self.assertFalse(b.form.ending)
        self.assertIsNone(b.last_bar_frame)

    def test_personal_harmony_evidence_breaks_ties_without_overruling_live_chords(self):
        d,_=companion(song_garden_presets()[0])
        b=d.backing
        self.assertEqual(harmony(b,0,(62,),None,False)[0],2)
        b.preferred_degrees=(0,0,0,0,1,0,0)
        self.assertEqual(harmony(b,0,(62,),None,False)[0],7)
        self.assertEqual(harmony(b,0,(62,65,69),None,False)[0],2)
