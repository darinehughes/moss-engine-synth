"""Quiet commitment, musical development, expressive gaps, and user control."""
from dataclasses import replace
from tempfile import TemporaryDirectory
from unittest import TestCase
from synth_workshop.band_exploration import explore
from synth_workshop.groove_memory import GrooveMemory
from synth_workshop.song_garden_presets import song_garden_presets
from synth_workshop.generative import GenerativeSettings
from synth_workshop.engine import SR
from test_groove_memory import perform
from test_song_garden import companion
from test_garden_invitation import phrase,listen
from test_duet import blocks
from test_live_panel import PanelFixture,message


class ResponsiveJamTests(TestCase):
    def test_soft_repetition_builds_commitment_without_requiring_hard_velocity(self):
        memories=[]
        for velocity in (45,115):
            m=GrooveMemory()
            for index in range(40):
                m.observe(index*12000,velocity);m.update(index*12000,24000,4)
            self.assertGreater(m.investment,.95);memories.append(m)
        self.assertEqual(memories[0].investment,memories[1].investment)
        memories[0].update(40*12000+16*24000,24000,4)
        self.assertLess(memories[0].investment,.2)

    def test_groove_adds_real_hats_and_pickups_in_all_meters(self):
        for scene in song_garden_presets():
            d,hits=perform(scene,velocity=50,dense=False)
            p=scene.pipeline;eighth=round(SR*60/p.arp.bpm*.5)
            from synth_workshop.time_signatures import checked_meter
            bar=sum(checked_meter(p.duet.meter).bass_groups)*eighth
            late=[e for e in hits if 7*bar<=e[0]<8*bar]
            from synth_workshop.drums import kit_voices
            for lane in (3,0,1):
                midi=kit_voices(p.drums.kit)[lane][2]
                self.assertGreater(sum(e[4]==midi for e in late),sum(v>0 for v in p.drums.tracks[lane]),(scene.name,lane))

    def test_added_hits_obey_cleared_and_muted_lanes(self):
        scene=song_garden_presets()[0]
        for empty in (False,True):
            drums=replace(scene.pipeline.drums,muted=(True,)*7) if not empty else replace(scene.pipeline.drums,tracks=tuple((0,)*16 for _ in range(7)))
            scene=replace(scene,pipeline=replace(scene.pipeline,drums=drums))
            d,hits=perform(scene,velocity=90)
            self.assertFalse(hits)

    def test_exploration_is_gradual_bounded_and_does_not_touch_gain_or_tempo(self):
        p=song_garden_presets()[0].pipeline;base=p.effects;settings=p.generative
        active=[explore(base,base,settings,(.95,.2,t,16,False)) for t in (12,12.1,16,20)]
        self.assertNotEqual(active[0],base);self.assertNotEqual(active[0],active[-1])
        self.assertLess(abs(active[0].prism-active[1].prism),.003)
        allowed={'prism','reverse','bloom','chorus_mix','delay'}
        for target in active:
            self.assertTrue(all(getattr(target,k)==getattr(base,k) for k in base.__dataclass_fields__ if k not in allowed))
        gap=explore(base,base,settings,(.2,8,12,16,False))
        self.assertGreater(sum(getattr(gap,k)-getattr(base,k) for k in allowed),sum(getattr(active[0],k)-getattr(base,k) for k in allowed))
        self.assertEqual(explore(base,base,settings,(0,60,100,16,False)),base)

    def test_locks_off_and_bypassed_pedals_win_and_no_effect_before_a_phrase(self):
        p=song_garden_presets()[0].pipeline;base=p.effects;context=(1,8,12,16,False)
        for settings in (GenerativeSettings(),replace(p.generative,fx_influence=0),replace(p.generative,lock_reverb=True,lock_tone=True,lock_delay=True)):
            self.assertEqual(explore(base,base,settings,context),base)
        self.assertEqual(explore(base,base,p.generative,(1,8,12,1,False)),base)
        dry=replace(base,prism=0,reverse=0,bloom=0,chorus_mix=0,delay=0)
        self.assertEqual(explore(dry,dry,p.generative,context),dry)
        self.assertEqual(explore(replace(base,enabled=False),replace(base,enabled=False),p.generative,context),replace(base,enabled=False))

    def test_invitations_reuse_human_spacing_and_contour_and_do_not_nag_forever(self):
        results=[]
        for spacing,notes in (((.5,.5,.5),(60,64,67,69)),((.25,.75,.5),(60,67,62,69))):
            d,_=companion(song_garden_presets()[0])
            for i,note in enumerate(notes):
                d.observe(note,90,d._clock)
                blocks(d,round((spacing[i] if i<3 else .5)*SR*60/84),bpm=84)
            while not d.backing.invitation.number:d.render(480,bpm=84)
            inv=d.backing.invitation;results.append((inv.slots,inv.shapes))
            listen(d,84,bars=30)
            self.assertEqual(inv.number,3)
        self.assertNotEqual(results[0][0],results[1][0]);self.assertNotEqual(results[0][1],results[1][1])

    def test_live_effects_follow_the_groove_and_off_restores_authored_controls(self):
        with TemporaryDirectory() as directory:
            f=PanelFixture(directory)
            try:
                f.connect();live=f.panel;p=song_garden_presets()[0].pipeline
                live.bpm.set(str(p.arp.bpm));live.set_preset(p.instrument);live.set_duet(p.duet);live.set_effects(p.effects);live.set_generative(p.generative)
                for i in range(16):
                    live.input.send(message(0x90,(60,64,67,64)[i%4],60))
                    live._render_audio(12000);live.generative.process_pending();live.sync_generative()
                self.assertGreater(live.runtime.duet.backing.rhythm.motion[0],.5)
                self.assertNotEqual(live.effective_effects,live.generative.snapshot().effective_fx)
                live.set_generative(GenerativeSettings());live.sync_generative()
                self.assertEqual(live.effective_effects,p.effects)
            finally:f.close()
