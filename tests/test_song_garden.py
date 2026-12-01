"""One-note development, human steering, bounded scheduling and recovery."""
from dataclasses import replace
from types import SimpleNamespace
import unittest
import numpy as np
from synth_workshop.duet import Duet
from synth_workshop.engine import SR,PEAK_CEILING
from synth_workshop.effects import StereoEffects
from synth_workshop.midi_runtime import MidiRuntime
from synth_workshop.pipeline import Pipeline
from synth_workshop.song_garden_presets import song_garden_presets
from synth_workshop.song_garden import STAGES,PROGRESSIONS,harmony
from synth_workshop.backing import PARENT_SCALES
from synth_workshop.time_signatures import checked_meter
from test_duet import SilentSynth,blocks
from test_midi_runtime import message


def companion(scene,size=480):
    events=[];d=Duet(synth=SilentSynth(),on_generated=lambda *e:events.append(e))
    d.backing.bass=SilentSynth();d.configure(scene.pipeline.duet)
    d._bpm=scene.pipeline.arp.bpm;d.backing._bpm=d._bpm
    return d,events


class SongGardenTests(unittest.TestCase):
    def test_three_complete_silent_presets_and_audible_soft_first_note(self):
        for scene in song_garden_presets():
            p=scene.pipeline;self.assertEqual(Pipeline.from_dict(p.to_dict()),p)
            scale=PARENT_SCALES[p.duet.scale]
            d,_=companion(scene)
            for bar,degree in enumerate(PROGRESSIONS[p.duet.seed%len(PROGRESSIONS)]):
                self.assertNotEqual((scale[(degree+4)%7]-scale[degree])%12,6)
                root,pcs,notes=harmony(d.backing,bar,(),None,False)
                self.assertTrue(all((note-root)%12!=1 for note in notes))
                self.assertTrue(all(note%12 in scale for note in notes))
            self.assertEqual(p.duet.behavior,'Grow a song');self.assertEqual(p.duet.continuation,'Until Stop')
            levels=[]
            for velocity in (40,90):
                r=MidiRuntime(p.instrument);r.set_arp(p.arp);r.set_duet(p.duet);fx=StereoEffects(p.effects)
                self.assertFalse(fx.process(r.render(480)).any())
                r.submit_message(message(0x90,60,velocity));audio=np.concatenate([fx.process(r.render(480)) for _ in range(100)])
                self.assertTrue(np.isfinite(audio).all());self.assertGreater(abs(audio[:4800]).max(),.0005)
                self.assertLessEqual(abs(audio).max(),PEAK_CEILING);levels.append(np.mean(audio**2))
            self.assertLess(levels[0],levels[1])

    def test_one_released_note_develops_harmony_bass_figures_and_all_stages(self):
        for scene in song_garden_presets():
            d,events=companion(scene);bpm=scene.pipeline.arp.bpm
            bar=round(SR*60/bpm*checked_meter(scene.pipeline.duet.meter).quarters)
            d.observe(60,90,0);stages=set();harmonies=set();counts=[]
            for number in range(9):
                before=len(events)
                blocks(d,bar,480,bpm=bpm)
                stages.add(d.backing.song_stage);harmonies.add(d.backing.harmony_label);counts.append(len(events)-before)
                self.assertLessEqual(len(d.backing._song_notes),2)
                self.assertLessEqual(len(d.synth.active),6)
                self.assertTrue(d.snapshot[0]);self.assertTrue(d.continuing)
            self.assertEqual(stages,set(STAGES));self.assertGreaterEqual(len(harmonies),3)
            self.assertGreater(sum(counts[3:6])/3,counts[0])
            self.assertTrue(d.backing.bass.events)
            self.assertLess(len(events),150);self.assertTrue(all(36<=e[0]<=96 for e in events))

    def test_event_schedule_is_sample_partition_invariant(self):
        recordings=[];scene=song_garden_presets()[1]
        for size in (127,480,1024):
            d,events=companion(scene);d.observe(60,88,0)
            blocks(d,12*SR,size,bpm=102)
            recordings.append(events)
        self.assertEqual(recordings[0],recordings[1]);self.assertEqual(recordings[0],recordings[2])

    def test_new_melody_steers_next_beat_and_prediction_changes_figures(self):
        scene=song_garden_presets()[0];d,events=companion(scene)
        d.observe(60,90,0);blocks(d,SR//2,bpm=84);before=d.backing.harmony_label
        d.observe(69,100,d._clock);blocks(d,SR,bpm=84,held=(69,))
        self.assertNotEqual(d.backing.harmony_label,before)
        answers=[]
        for interval in (-5,12):
            d,events=companion(scene);d.configure(replace(d.settings,adventure=1))
            d.observe(60,90,0);plan=SimpleNamespace(use=(True,),intervals=(interval,))
            blocks(d,10*SR,bpm=84,prediction=plan);answers.append(events)
        self.assertNotEqual(answers[0],answers[1])

    def test_four_bar_reply_and_zero_activity_release_every_generated_key(self):
        for zero in (False,True):
            d,events=companion(song_garden_presets()[0]);d.configure(replace(d.settings,continuation='4 bars'))
            d.observe(60,90,0);blocks(d,3*SR,bpm=84)
            if zero:d.configure(replace(d.settings,density=0))
            blocks(d,12*SR,bpm=84)
            self.assertFalse(d.snapshot[0]);self.assertFalse(d.synth.active or d.backing.bass.active or d.backing._song_notes)

    def test_stop_clears_song_and_new_input_restarts_without_learning_generated_notes(self):
        p=song_garden_presets()[0].pipeline;heard=[]
        r=MidiRuntime(p.instrument,on_note=lambda *e:heard.append(e));r.set_duet(p.duet);r.set_arp(p.arp)
        r.submit_message(message(0x90,60,90));blocks(r,SR//4)
        r.submit_message(message(0x80,60));audio=blocks(r,5*SR)
        self.assertTrue(audio.any());self.assertEqual(len(heard),1)
        r.panic();self.assertFalse(r.render(480).any());self.assertFalse(r.duet.backing._song_notes)
        r.submit_message(message(0x90,67,80));blocks(r,SR)
        self.assertEqual(r.duet.backing.song_stage,'Seed');self.assertEqual(len(heard),2)

    def test_real_chord_and_full_effects_stay_finite_and_conservative(self):
        for scene in song_garden_presets():
            p=scene.pipeline;r=MidiRuntime(p.instrument);r.set_duet(p.duet);r.set_arp(p.arp);fx=StereoEffects(p.effects)
            for note in (48,55,60,64,67,74):r.submit_message(message(0x90,note,127))
            for _ in range(1200):
                audio=fx.process(r.render(480))
                self.assertTrue(np.isfinite(audio).all());self.assertLessEqual(abs(audio).max(),PEAK_CEILING)
            r.panic();fx.reset();self.assertFalse(fx.process(r.render(480)).any())

    def test_real_audio_is_identical_across_block_sizes(self):
        outputs=[];p=song_garden_presets()[0].pipeline
        for size in (127,480,1024):
            r=MidiRuntime(p.instrument);r.set_duet(p.duet);r.set_arp(p.arp)
            r.submit_message(message(0x90,60,80));blocks(r,SR//4,size)
            r.submit_message(message(0x80,60));outputs.append(blocks(r,4*SR,size))
        np.testing.assert_array_equal(outputs[0],outputs[1]);np.testing.assert_array_equal(outputs[0],outputs[2])
