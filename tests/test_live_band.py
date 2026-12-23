"""Performance-level checks with a simulated MIDI input and no audio hardware."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile
import numpy as np
import soundfile as sf
from synth_workshop.engine import SR
from synth_workshop.pulse import Pulse
from synth_workshop.band_mix import BandMix,BandSettings,FADE
from synth_workshop.jam_circles import jam_circle_presets
from synth_workshop.travelling_presets import travelling_presets
from synth_workshop.keep_that import RollingCapture,save_capture
from synth_workshop.moments import MomentLibrary,SongSketch
from synth_workshop.song_bundle import export_song_bundle
from synth_workshop.highlights import suggest
from synth_workshop.pipeline import Pipeline
from synth_workshop.player_memory import PlayerMemory
from test_live_panel import PanelFixture,message


class BandTests(unittest.TestCase):
    def test_pulse_can_find_new_time_reject_chord_flam_and_rest(self):
        for start,bpm in ((84,120),(72,115),(120,129),(116,99),(132,141)):
            pulse=Pulse();pulse.enabled=True;pulse.reset(start)
            for i in range(20):
                t=round(SR*60*i/bpm)
                pulse.observe(t);pulse.observe(t+90)
            self.assertTrue(pulse.locked)
            self.assertAlmostEqual(pulse.bpm,bpm,delta=.4)
            pulse.observe(t+4*SR)
            self.assertFalse(pulse.locked)
            self.assertAlmostEqual(pulse.bpm,bpm,delta=.4)

    def test_mixer_smooths_split_buffers_saves_dry_and_does_not_change_the_source(self):
        m=BandMix()
        m.target=(0.,)*6
        m.begin(FADE+100)
        source=np.full((FADE+100,2),.2,np.float32)
        audio=np.concatenate([m.process(1,0,source[:123]),m.process(1,123,source[123:])])
        parts=m.finish()
        self.assertTrue(np.all(np.diff(audio[:,0])<=0))
        self.assertFalse(audio[FADE:].any())
        self.assertAlmostEqual(audio[0,0],.2,delta=.001)
        np.testing.assert_array_equal(parts[1],source)
        m.begin(100);self.assertFalse(m.process(1,0,source[:100]).any())

    def test_highlights_find_disjoint_sections_even_when_center_is_strongest(self):
        for bars in range(4,13):
            grid=[i*SR*2 for i in range(bars+1)]
            notes=[(f,0,'on',0,60+i%4,120 if i in (5,6,7) else 70) for i,f in enumerate(range(0,grid[-1],SR//2))]
            a,b=suggest(notes,grid[-1],120,'4/4',grid)
            self.assertTrue(a[1]<=b[0] or b[1]<=a[0])
            self.assertTrue(all(n in grid for n in (*a,*b)))

    def test_sixty_seconds_at_small_buffer_sizes(self):
        capture=RollingCapture()
        block=np.full((128,2),.04,np.float32)
        for _ in range(60*SR//128+10):capture.finish(block)
        self.assertEqual(capture.snapshot().seconds,60)

    def test_saved_mix_and_tempo_have_strict_legacy_support(self):
        p=jam_circle_presets()[0].pipeline
        self.assertEqual(p.to_dict()['schema_version'],18)
        changed=replace(p,band=BandSettings((.8,.5,0.,1.,.7,.61),True))
        data=changed.to_dict()
        self.assertEqual(Pipeline.from_dict(data),changed)
        data['band']['levels'][0]=float('nan')
        with self.assertRaises(ValueError):Pipeline.from_dict(data)


class LiveBandTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.directory=Path(temp.name)
        f=PanelFixture(temp.name);self.addCleanup(f.close)
        self.device=f.connect();self.live=f.panel
        self.scene=jam_circle_presets()[-1]
        p=self.scene.pipeline
        self.live.set_preset(p.instrument)
        self.live.bpm.set(str(p.arp.bpm))
        self.live.set_duet(p.duet)
        self.live.runtime.set_arp(p.arp)
        self.live.runtime.set_scale_guard(True)
        self.live.runtime.set_garden_pattern(p.drums)
        self.live.set_generative(p.generative)
        self.live._render_audio(1)

    def play(self,frames):
        while frames:
            n=min(frames,4096)
            audio=self.live._render_audio(n)
            self.assertEqual(audio.shape,(n,2))
            self.assertTrue(np.isfinite(audio).all())
            frames-=n

    def test_change_at_downbeat_without_losing_held_notes_or_audio_session(self):
        panel=self.live;runtime=panel.runtime;out=panel.output
        for n in (60,63,67):self.device.send(message(0x90,n,88))
        self.play(1234)
        downbeat=runtime.duet.backing.next_bar_frame()
        self.assertTrue(panel.queue_scene(travelling_presets()[3]))
        self.play(downbeat-runtime.duet._clock-10)
        self.assertIsNone(panel.changed_scene())
        self.play(321)
        self.assertEqual(panel.changed_scene().pipeline.instrument.instrument,'handpan')
        self.assertEqual(runtime.duet.backing.last_bar_frame,downbeat)
        self.assertIs(out,panel.output)
        self.assertEqual(set(runtime._physical),{(0,60),(0,67)})
        events=panel.capture.snapshot().materialize()[1]
        self.assertEqual(sum(g==0 and k=='on' for f,g,k,*_ in events),3)
        self.assertTrue(panel.queue_scene(travelling_presets()[4]))
        panel.fade_out();self.play(2*SR)
        self.assertIsNone(panel.changed_scene())
        self.assertFalse(runtime._physical)

    def test_only_player_input_trains_profiles_and_reopening_restores_them(self):
        panel=self.live;mem=panel.memory
        mem.select(1)
        for _ in range(5):
            for n in (60,63,67):self.device.send(message(0x90,n,48))
            self.play(12000)
            for n in (60,63,67):self.device.send(message(0x80,n))
        self.play(2*SR)
        mem.save()
        self.assertEqual(mem.stats[8],15)
        self.assertGreater(mem.stats[0],0)
        model=panel.generative.export_model()
        self.assertEqual(model['notes_seen'],15)
        mem.select(2)
        self.assertEqual(panel.generative.export_model()['notes_seen'],0)
        mem.select(1)
        reopened=PlayerMemory(panel)
        self.assertEqual(reopened.stats,mem.stats)
        self.assertEqual(panel.generative.export_model(),model)
        reopened.reset()
        self.assertEqual(PlayerMemory(panel).stats,[0]*9)

    def test_retrospective_stems_are_aligned_and_backed_up_with_suggestions(self):
        for i in range(20):
            note=(60,62,63,67)[i%4]
            self.device.send(message(0x90,note,88))
            self.play(9000)
            self.device.send(message(0x80,note))
            self.play(15000)
        capture=self.live.capture.snapshot()
        library=MomentLibrary(self.directory/'takes')
        path=save_capture(library.directory,capture,self.scene.pipeline)
        rows,problems=library.scan()
        self.assertFalse(problems)
        row=rows[0]
        self.assertEqual(set(row.stems),{'Lead','Harmony','Bass','Drums'})
        self.assertEqual(len(row.ideas),2)
        for stem in row.stems:
            info=sf.info(path/(stem+'.wav'))
            self.assertEqual((info.frames,info.channels,info.samplerate),(row.frames,2,SR))
        archive=export_song_bundle(library,SongSketch(clips=row.ideas),self.directory/'song.zip')
        with zipfile.ZipFile(archive.path) as z:
            for name in ('ideas.json','Bass.wav','Lead.wav'):
                self.assertEqual(z.read('takes/'+row.identifier+'/'+name),(path/name).read_bytes())
