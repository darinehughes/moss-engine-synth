"""Final-mix fades, uninterrupted MIDI access and immediate emergency stop."""
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from unittest import TestCase
import numpy as np
from synth_workshop.stop_fade import StopFade
from synth_workshop.engine import SR
from synth_workshop.song_garden_presets import song_garden_presets
from test_live_panel import PanelFixture,message


class StopFadeTests(TestCase):
    def test_smooth_monotonic_sample_exact_envelope_and_repeated_stop(self):
        outputs=[]
        for size in (127,1024):
            fade=StopFade();fade.begin();parts=[];finished=0
            for frame in range(0,round(1.2*SR),size):
                count=min(size,round(1.2*SR)-frame)
                fade.begin() # repeated clicks never postpone the ending
                audio,done=fade.process(np.ones((count,2),np.float32));parts.append(audio);finished+=done
            result=np.concatenate(parts);outputs.append(result)
            self.assertEqual(finished,1);self.assertEqual(result[-1,0],0)
            self.assertGreater(result[0,0],.999);self.assertLessEqual(abs(np.diff(result[:,0])).max(),.0001)
            self.assertTrue((np.diff(result[:,0])<=0).all())
        np.testing.assert_array_equal(*outputs)

    def test_resume_ramps_from_current_level_and_does_not_finish_old_stop(self):
        fade=StopFade();fade.begin();a,_=fade.process(np.ones((SR,2),np.float32))
        fade.resume();b,done=fade.process(np.ones((960,2),np.float32))
        self.assertFalse(done);self.assertAlmostEqual(b[0,0],a[-1,0],places=5)
        self.assertEqual(b[-1,0],1.)

    def fixture(self):
        directory=TemporaryDirectory();self.addCleanup(directory.cleanup)
        f=PanelFixture(directory.name);self.addCleanup(f.close);f.connect();return f

    def test_stop_fades_live_band_effects_and_capture_then_new_midi_plays(self):
        f=self.fixture();p=f.panel;scene=song_garden_presets()[0].pipeline
        p.set_preset(scene.instrument);p.set_duet(scene.duet);p.set_effects(scene.effects)
        p.set_output_gain(scene.output_gain_db);p.runtime.set_garden_pattern(scene.drums)
        f.panel.input.send(message(0x90,60,100))
        for _ in range(100):p._render_audio(480)
        p.fade_out();parts=[p._render_audio(480) for _ in range(121)]
        self.assertTrue(parts[0].any());self.assertFalse(parts[-1].any())
        self.assertFalse(p.runtime.duet.snapshot[0]);self.assertFalse(p.runtime._physical)
        self.assertNotIn('input_close',f.calls);self.assertNotIn('output_close',f.calls)
        self.assertLessEqual(max(abs(a).max() for a in parts),.501188)
        f.panel.input.send(message(0x90,67,100))
        self.assertTrue(p._render_audio(4800).any());self.assertTrue(p.runtime.duet.snapshot[0])

    def test_midi_during_fade_returns_smoothly_and_is_not_cleared_later(self):
        f=self.fixture();p=f.panel;f.panel.input.send(message(0x90,60,95));p._render_audio(480)
        p.fade_out()
        for _ in range(40):p._render_audio(480)
        f.panel.input.send(message(0x90,67,95));p._render_audio(480)
        for _ in range(90):p._render_audio(480)
        self.assertIn((0,67),p.runtime._physical);self.assertFalse(p._stop_fade.stopping)

    def test_replay_fades_without_double_gain_or_recapture(self):
        f=self.fixture();p=f.panel;p.set_output_gain(12)
        p.moment_replay.start((SimpleNamespace(name='Saved song',audio=np.full((2*SR,2),.2,np.float32)),),p._input_serial)
        first=p._render_audio(480);self.assertAlmostEqual(first[0,0],.2)
        clock=p.capture.clock;p.fade_out()
        audio=np.concatenate([p._render_audio(480) for _ in range(120)])
        self.assertAlmostEqual(audio[0,0],.2);self.assertEqual(audio[-1,0],0.)
        self.assertEqual(p.capture.clock,clock)
        self.assertFalse(p._render_audio(480).any())

    def test_escape_is_immediate_even_mid_fade_and_doesnt_open_devices(self):
        f=self.fixture();p=f.panel;f.panel.input.send(message(0x90,60,95));p._render_audio(480)
        p.fade_out();p._render_audio(480);p.silence()
        self.assertFalse(p._render_audio(480).any());self.assertFalse(p._stop_fade.stopping)

    def test_note_queued_at_fade_completion_survives_the_worker_reset(self):
        f=self.fixture();p=f.panel;f.panel.input.send(message(0x90,60,95));p._render_audio(480)
        p.fade_out()
        for _ in range(119):p._render_audio(480)
        finish=p.capture.finish
        def incoming(audio):
            finish(audio);f.panel.input.send(message(0x90,67,100))
        p.capture.finish=incoming;p._render_audio(480);p.capture.finish=finish
        self.assertTrue(p._render_audio(4800).any());self.assertIn((0,67),p.runtime._physical)

    def test_play_requested_at_completion_cancels_stop_without_losing_transport(self):
        f=self.fixture();p=f.panel;f.panel.input.send(message(0x90,60,95));p._render_audio(480)
        p.fade_out()
        for _ in range(119):p._render_audio(480)
        finish=p.capture.finish
        def play_again(audio):
            finish(audio);p.ensure_output()
        p.capture.finish=play_again;p._render_audio(480);p.capture.finish=finish
        self.assertIn((0,60),p.runtime._physical)
        p._render_audio(960);self.assertEqual(p._stop_fade.gain,1.)
