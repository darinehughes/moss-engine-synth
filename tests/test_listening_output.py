"""Post-effects Volume remains linear below its stereo-linked peak guard."""
from unittest import TestCase
import numpy as np
from synth_workshop.listening_output import ListeningOutput,LIMIT
from tempfile import TemporaryDirectory
from unittest.mock import patch
from test_live_panel import PanelFixture,message


class ListeningOutputTests(TestCase):
    def test_normal_listening_is_twelve_db_louder_without_changing_quiet_tone(self):
        x=np.column_stack((.025*np.sin(np.arange(4800)*.07),.01*np.cos(np.arange(4800)*.03))).astype(np.float32)
        np.testing.assert_array_equal(ListeningOutput().process(x),x)
        y=ListeningOutput(12).process(x)
        self.assertAlmostEqual(float(np.linalg.norm(y)/np.linalg.norm(x)),10**(.6),places=5)
        self.assertFalse(ListeningOutput(12).process(np.zeros((480,2),np.float32)).any())

    def test_dense_peaks_are_bounded_and_stereo_balance_is_preserved(self):
        x=np.column_stack((np.linspace(-2,2,2000),np.linspace(-1,1,2000))).astype(np.float32)
        output=ListeningOutput(18);y=output.process(x)
        self.assertTrue(output.limited);self.assertLessEqual(abs(y).max(),LIMIT)
        np.testing.assert_allclose(y[:,0],2*y[:,1],atol=1e-7)
        self.assertTrue(np.all(np.diff(y[:,0])>=0));self.assertTrue(np.isfinite(y).all())

    def test_ramped_volume_and_soft_guard_are_partition_invariant(self):
        x=np.column_stack((.2*np.sin(np.arange(3000)*.07),.1*np.cos(np.arange(3000)*.03))).astype(np.float32)
        outputs=[]
        for size in (127,480,1024):
            stage=ListeningOutput();stage.set_gain(12)
            outputs.append(np.concatenate([stage.process(x[i:i+size]) for i in range(0,len(x),size)]))
        np.testing.assert_allclose(outputs[0],outputs[1],atol=1e-7)
        np.testing.assert_allclose(outputs[0],outputs[2],atol=1e-7)

    def test_invalid_gain_and_audio_are_rejected(self):
        for db in (True,19,-49,float('nan')):
            with self.assertRaises(ValueError):ListeningOutput(db)
        with self.assertRaises(ValueError):ListeningOutput().process(np.array([[float('nan'),0]]))

    def test_live_capture_is_at_listening_level_and_replay_is_not_boosted_twice(self):
        with TemporaryDirectory() as folder:
            fixture=PanelFixture(folder);self.addCleanup(fixture.close);live=fixture.panel
            live.set_output_gain(12)
            with patch.object(live._effects,'process',side_effect=lambda x:np.full(x.shape,.01,np.float32)),patch.object(live.capture,'finish') as capture:
                live._render_audio(960);audio=live._render_audio(480)
                np.testing.assert_allclose(audio,.01*10**.6,atol=1e-8)
                np.testing.assert_array_equal(capture.call_args.args[0],audio)
                stored=np.full((480,2),.03,np.float32)
                with patch.object(live.moment_replay,'render',return_value=stored):
                    np.testing.assert_array_equal(live._render_audio(480),stored)

    def test_full_gardens_with_dense_chords_drums_and_effects_stay_bounded(self):
        from synth_workshop.song_garden_presets import song_garden_presets
        from synth_workshop.midi_runtime import MidiRuntime
        from synth_workshop.effects import StereoEffects
        for scene in song_garden_presets():
            p=scene.pipeline;r=MidiRuntime(p.instrument);r.set_duet(p.duet);r.set_arp(p.arp);r.set_garden_pattern(p.drums)
            fx=StereoEffects(p.effects);output=ListeningOutput(p.output_gain_db)
            for note in (48,55,60,64,67,74):r.submit_message(message(0x90,note,127))
            for _ in range(1200):
                audio=output.process(fx.process(r.render(480)))
                self.assertTrue(np.isfinite(audio).all());self.assertLessEqual(abs(audio).max(),LIMIT)
            r.panic();fx.reset();self.assertFalse(output.process(fx.process(r.render(480))).any())
