"""Performance confidence must support the player, not punish more notes."""
from dataclasses import replace
from unittest import TestCase
from synth_workshop.groove_memory import GrooveMemory
from synth_workshop.song_garden_presets import song_garden_presets
from synth_workshop.duet import Duet
from synth_workshop.generative import PredictionPlan
from synth_workshop.engine import SR
from synth_workshop.time_signatures import checked_meter
from test_duet import SilentSynth
from test_garden_rhythm import Hits


def perform(scene,*,bars=9,dense=True,predictive=False,velocity=110,size=480):
    p=scene.pipeline;beat=SR*60/p.arp.bpm
    d=Duet(synth=SilentSynth());d.backing.bass=SilentSynth();d.configure(p.duet)
    d.backing.rhythm.configure(p.drums);hits=Hits();d.backing.rhythm.bank.capture=hits
    plan=PredictionPlan((0,)*64,(1.,)*64,(True,)*64) if predictive else None
    count=round(bars*checked_meter(p.duet.meter).quarters*beat)
    interval=round(beat*(.25 if dense else .5));next_note=0;clock=0
    while clock<count:
        if clock==next_note:d.observe(60,velocity,clock);next_note+=interval
        end=min(clock+size,count,next_note)
        d.render(end-clock,bpm=p.arp.bpm,prediction=plan);clock=end
    return d,hits.events


class GrooveMemoryTests(TestCase):
    def test_a_chord_is_one_gesture_not_busy_six_note_playing(self):
        memory=GrooveMemory();beat=24000
        for note in range(6):memory.observe(note*120,80+note)
        memory.update(3000,beat,4)
        self.assertEqual(len(memory.onsets),1);self.assertFalse(memory.supporting)
        for step in range(1,9):
            for tone in range(4):memory.observe(step*beat+tone*120,90)
            memory.update(step*beat,beat,4)
        self.assertEqual(len(memory.onsets),9);self.assertTrue(memory.supporting)

    def test_steady_riff_builds_confidence_and_faster_stronger_playing_builds_energy(self):
        m=GrooveMemory();beat=24000;clock=0
        for _ in range(24):
            m.observe(clock,70);m.update(clock,beat,4);clock+=beat//2
        before=m.energy;self.assertTrue(m.supporting)
        for _ in range(48):
            m.observe(clock,115);m.update(clock,beat,4);clock+=beat//4
        self.assertGreater(m.energy,before+.15);self.assertEqual(m.label,'Band: leaning in')
        m.update(clock+beat,beat,4);self.assertTrue(m.supporting)
        m.update(clock+9*beat,beat,4);self.assertFalse(m.supporting);self.assertLess(m.energy,.2)
        m.observe(clock+9*beat,80);m.update(clock+9*beat,beat,4)
        self.assertFalse(m.supporting);self.assertEqual(len(m.onsets),1)
        m.reset();self.assertEqual((m.confidence,m.energy),(0.,0.));self.assertFalse(m.onsets)

    def test_repeated_syncopation_predicts_openings_without_a_fixed_spacing(self):
        m=GrooveMemory();beat=24000;clock=0
        for index in range(17):
            m.observe(clock,90);m.update(clock,beat,4)
            if index<16:clock+=int(beat*(.5 if index%2==0 else 1.))
        self.assertGreaterEqual(m.confidence,.8);self.assertEqual(len(m.cycle),2)
        self.assertFalse(m.space_at(clock+beat*.5,beat))
        self.assertTrue(m.space_at(clock+beat,beat))

    def test_irregular_flurry_does_not_claim_a_locked_groove(self):
        m=GrooveMemory();clock=0;beat=24000
        for interval in (.13,.91,.38,1.7,.21,.64,1.1,.47,.18,1.9,.72,.27):
            clock+=round(interval*beat);m.observe(clock,127);m.update(clock,beat,4)
        self.assertFalse(m.supporting)

    def test_loose_playing_still_engages_band_without_claiming_timing_confidence(self):
        m=GrooveMemory();clock=0;beat=24000
        for interval in (.13,.91,.38,1.7,.21,.64,1.1,.47,.18,1.9,.72,.27):
            clock+=round(interval*beat);m.observe(clock,110);m.update(clock,beat,4)
        self.assertFalse(m.supporting);self.assertTrue(m.engaged);self.assertGreater(m.energy,.3)
        m.update(clock+12*beat,beat,4,held=(67,));self.assertTrue(m.engaged)
        m.update(clock+12*beat,beat,4);self.assertFalse(m.engaged)

    def test_loose_riff_does_not_lose_drum_hits_or_level_at_breathe(self):
        scene=song_garden_presets()[0];p=scene.pipeline;beat=SR*60/p.arp.bpm
        d=Duet(synth=SilentSynth());d.backing.bass=SilentSynth();d.configure(p.duet)
        d.backing.rhythm.configure(p.drums);hits=Hits();d.backing.rhythm.bank.capture=hits
        intervals=(.13,.91,.38,1.7,.21,.64,1.1,.47,.18,1.9,.72,.27)
        clock=next_note=index=0;end=round(9*4*beat)
        while clock<end:
            if clock==next_note:
                d.observe((60,64,67)[index%3],110,clock)
                next_note+=round(intervals[index%len(intervals)]*beat);index+=1
            count=min(480,end-clock,next_note-clock);d.render(count,bpm=p.arp.bpm);clock+=count
        eighth=round(beat*.5);bar=8*eighth
        for number in (6,7,8):
            for lane,midi in ((0,36),(1,38),(3,42)):
                for step,value in enumerate(p.drums.tracks[lane]):
                    if not value:continue
                    frame=number*bar+(step//2)*eighth+round((step%2)*.25*beat*(1+p.drums.swing))
                    found=[event for event in hits.events if event[4]==midi and abs(event[0]-frame)<=1]
                    self.assertTrue(found,(number,lane,step))
                    self.assertGreaterEqual(found[0][5],round(value*.95*(.65+.35*110/127)*(.65+.35*p.duet.density)))

    def test_busy_riff_keeps_the_whole_backbeat_and_hats_even_in_six_eight(self):
        for scene in song_garden_presets():
            d,events=perform(scene)
            p=scene.pipeline;beat=SR*60/p.arp.bpm;eighth=round(beat*.5)
            ticks=sum(checked_meter(p.duet.meter).bass_groups);bar=ticks*eighth
            for bar_index in (6,7,8):
                for lane in (0,1,3):
                    from synth_workshop.drums import kit_voices
                    midi=kit_voices(p.drums.kit)[lane][2]
                    for step,v in enumerate(p.drums.tracks[lane]):
                        if v:
                            target=bar_index*bar+(step//2)*eighth+round((step%2)*.25*beat*(1+p.drums.swing))
                            self.assertTrue(any(e[4]==midi and abs(e[0]-target)<=1 for e in events),(scene.name,bar_index,lane,step))
            self.assertTrue(d.backing.rhythm.performance.supporting)

    def test_prediction_changes_only_optional_drums_and_respects_expected_notes(self):
        scene=song_garden_presets()[0]
        off,base=perform(scene,dense=False,predictive=False,velocity=127)
        on,predicted=perform(scene,dense=False,predictive=True,velocity=127)
        self.assertNotEqual(base,predicted)
        # Kick and hat foundations are unaffected by the prediction switch.
        for note in (36,42):self.assertEqual([e for e in base if e[4]==note],[e for e in predicted if e[4]==note])
        on.panic();self.assertFalse(on.backing.rhythm.performance.onsets)

    def test_response_and_events_are_partition_invariant(self):
        scene=song_garden_presets()[1]
        a,events=perform(scene,size=127,predictive=True)
        b,other=perform(scene,size=1024,predictive=True)
        self.assertEqual(events,other)
        self.assertAlmostEqual(a.backing.rhythm.performance.energy,b.backing.rhythm.performance.energy)

    def test_first_key_is_the_downbeat_at_each_garden_tempo(self):
        for scene in song_garden_presets():
            events=[];d=Duet(synth=SilentSynth(),on_generated=lambda *event:events.append(event))
            d.backing.bass=SilentSynth();d.configure(scene.pipeline.duet);d.observe(60,85,0)
            d.render(480,bpm=scene.pipeline.arp.bpm)
            self.assertEqual(events[0][1],0)

    def test_band_entrance_adds_chords_and_bass_before_next_authored_stage(self):
        scene=song_garden_presets()[0];p=scene.pipeline;beat=SR*60/p.arp.bpm
        events=[];d=Duet(synth=SilentSynth(),on_generated=lambda *e:events.append(e))
        d.backing.bass=SilentSynth();d.configure(p.duet)
        for index in range(4):
            d.observe((60,64,67,64)[index],100,d._clock)
            remaining=round(beat*.5)
            while remaining:
                size=min(480,remaining);d.render(size,bpm=p.arp.bpm);remaining-=size
        self.assertEqual(d.backing.song_stage,'Seed')
        self.assertTrue(d.backing._band_joined)
        self.assertEqual(d.backing.rhythm.performance.label,'Band: joining your theme')
        self.assertTrue(d.backing.bass.events)
        self.assertGreaterEqual(len(events),9) # opening chord + entry chord/bass

    def test_faster_riff_at_same_touch_strengthens_the_actual_band_accents(self):
        scene=song_garden_presets()[0]
        slow,soft_hits=perform(scene,dense=False,velocity=90)
        fast,strong_hits=perform(scene,dense=True,velocity=90)
        self.assertGreater(fast.backing.rhythm.performance.energy,slow.backing.rhythm.performance.energy)
        for a,b in ((slow.synth,fast.synth),(slow.backing.bass,fast.backing.bass)):
            self.assertGreater(max(e[4] for e in b.events if e[1]=='on'),max(e[4] for e in a.events if e[1]=='on'))
        self.assertGreater(max(e[5] for e in strong_hits),max(e[5] for e in soft_hits))

    def test_excited_live_mix_stays_bounded_and_generated_notes_do_not_train_it(self):
        import numpy as np
        from synth_workshop.midi_runtime import MidiRuntime
        from synth_workshop.effects import StereoEffects
        from synth_workshop.listening_output import ListeningOutput,LIMIT
        from test_live_panel import message
        p=song_garden_presets()[0].pipeline;heard=[]
        r=MidiRuntime(p.instrument,on_note=lambda *e:heard.append(e));r.set_arp(p.arp);r.set_duet(p.duet);r.set_garden_pattern(p.drums)
        fx=StereoEffects(p.effects);output=ListeningOutput(p.output_gain_db)
        interval=round(SR*60/p.arp.bpm*.25);clock=0;end=12*SR;submitted=0
        while clock<end:
            if clock%interval==0:
                note=(60,64,67,64)[submitted%4];r.submit_message(message(0x90,note,115));submitted+=1
            if clock%interval==interval//2:r.submit_message(message(0x80,note))
            next_edge=(clock//interval)*interval+(interval//2 if clock%interval<interval//2 else interval)
            count=min(480,end-clock,next_edge-clock)
            audio=output.process(fx.process(r.render(count)));clock+=count
            self.assertTrue(np.isfinite(audio).all());self.assertLessEqual(abs(audio).max(),LIMIT)
        self.assertEqual(len(heard),submitted)
        self.assertGreater(r.duet.backing.rhythm.performance.energy,.75)
        r.panic();fx.reset();self.assertFalse(output.process(fx.process(r.render(480))).any())
