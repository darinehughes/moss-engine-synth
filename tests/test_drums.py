from synth_workshop.fx_format import _LOAFIAN_DEFAULTS
from synth_workshop.fx_format import _PLAYFUL_DEFAULTS, _AMBIENT_DEFAULTS
from synth_workshop.fx_format import _DREAM_DEFAULTS
"""Silent drum DSP, clock, transport, persistence, grid and export checks."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock,MagicMock
import tkinter as tk
import numpy as np
from synth_workshop.drums import DrumPattern,DrumMachine,DrumBank,VOICES,make_samples,drum_patterns
from synth_workshop.drum_panel import DrumPanel
from synth_workshop.drum_midi import write_drum_midi
from synth_workshop.performance import DrumPerformance,SequencePerformance,render_performance
from synth_workshop.sequencer import SequencePattern,Sequencer
from synth_workshop.pipeline import Pipeline,save_pipeline,load_pipeline
from synth_workshop.factory_sounds import factory_sounds
from synth_workshop.presets import factory
from synth_workshop.engine import SR,PEAK_CEILING
from test_pipeline import WorkshopFixture


def blocks(engine,frames,size=480):
    return np.concatenate([engine.render(min(size,frames-i)) for i in range(0,frames,size)])


class DrumTests(TestCase):
    def test_original_samples_are_finite_immutable_distinct_and_end_at_zero(self):
        samples=make_samples();self.assertEqual(len(samples),7)
        self.assertEqual(len({a.tobytes() for a in samples}),7)
        for sample in samples:
            self.assertEqual(sample.dtype,np.float32);self.assertFalse(sample.flags.writeable)
            self.assertTrue(np.isfinite(sample).all());self.assertEqual(sample[0],0);self.assertEqual(sample[-1],0)
            self.assertLessEqual(abs(sample).max(),.551)
        bank=DrumBank()
        for lane in range(7):bank.panic();bank.hit(lane,110);self.assertTrue(abs(bank.render(480)).max()>0)

    def test_clock_is_partition_invariant_for_all_meters_and_pending_edits(self):
        for pattern in drum_patterns().values():
            outputs=[]
            for size in (127,512):
                machine=DrumMachine();machine.play(pattern,113,loop=False)
                frames=pattern.clock_pattern().boundary(len(pattern.tracks[0]),113)+6000
                outputs.append(blocks(machine,frames,size))
                self.assertFalse(machine.snapshot[0]);self.assertLessEqual(len(machine.bank.voices),32)
            np.testing.assert_allclose(*outputs,atol=1e-8)
        machine=DrumMachine();before=DrumPattern();after=drum_patterns()["Bram's Table / 3/4"]
        machine.play(before,120);machine.render(480);machine.configure(after,120)
        end=before.clock_pattern().boundary(16,120)
        blocks(machine,end-480)
        self.assertEqual(machine.bank.pattern,before)
        machine.render(480);self.assertEqual(machine.bank.pattern,after)

    def test_configure_never_autoplays_stop_cancels_pending_and_pads_resume(self):
        machine=DrumMachine();machine.configure(DrumPattern(),120)
        self.assertFalse(machine.render(480).any())
        machine.play(DrumPattern(),120);machine.stop();self.assertFalse(machine.render(480).any())
        machine.hit(0);self.assertTrue(machine.render(480).any());self.assertFalse(machine.snapshot[0])
        machine.stop();self.assertFalse(machine.render(480).any())
        machine.hit(1);self.assertTrue(machine.render(480).any())
        for _ in range(90):machine.hit(6)
        self.assertEqual(len(machine._hits),32);machine.render(480);self.assertLessEqual(len(machine.bank.voices),32)

    def test_velocity_mute_choke_and_mix_gain(self):
        outputs=[]
        for velocity in (48,96):
            bank=DrumBank();bank.hit(0,velocity);outputs.append(bank.render(480))
        np.testing.assert_allclose(outputs[0],outputs[1]*(.5**1.3),atol=1e-8)
        bank=DrumBank();bank.hit(4,100);self.assertTrue(any(v[0]==4 for v in bank.voices))
        bank.hit(3,100);self.assertFalse(any(v[0]==4 for v in bank.voices))
        bank.panic();bank.configure_mix(replace(DrumPattern(),muted=(True,)*7))
        for lane in range(7):bank.hit(lane,127)
        self.assertFalse(bank.render(480).any())
        machine=DrumMachine();machine.play(replace(DrumPattern(),level_db=-6),120)
        out=blocks(machine,24000);self.assertTrue(np.isfinite(out).all());self.assertLessEqual(abs(out).max(),PEAK_CEILING)

    def test_edit_between_start_request_and_first_audio_block_coalesces_safely(self):
        machine=DrumMachine();machine.play(DrumPattern(),120)
        changed=drum_patterns()["Bram's Table / 3/4"]
        machine.configure(changed,90)
        blocks(machine,changed.clock_pattern().boundary(24,90))
        self.assertEqual(machine.bank.pattern,changed)
        self.assertEqual(machine.clock.playing_steps,12)
        self.assertEqual(machine.clock.bpm,90)

    def test_state_strictness_and_legacy_pipeline_recall(self):
        sound=factory_sounds()[0].pipeline
        old=sound.to_dict();old['schema_version']=10; old.pop('output_gain_db',None);old.pop('drums');old['duet'].pop('continuation');old['duet'].pop('behavior');old['duet'].pop('meter')
        for field in (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)):old['effects'].pop(field)
        self.assertEqual(Pipeline.from_dict(old).drums,DrumPattern())
        for pattern in drum_patterns().values():
            self.assertEqual(DrumPattern.from_dict(pattern.to_dict()),pattern)
            with TemporaryDirectory() as folder:
                path=Path(folder)/'song.json';updated=replace(sound,drums=pattern)
                save_pipeline(path,updated);self.assertEqual(load_pipeline(path),updated)
        for change in ({'tracks':[]},{'muted':[True]*6},{'meter':'2/3'},{'level_db':0},{'swing':True},{'version':True}):
            with self.assertRaises(ValueError):DrumPattern.from_dict(dict(DrumPattern().to_dict(),**change))

    def test_drums_and_together_exports_are_bounded_and_complete(self):
        pattern=drum_patterns()["Bram's Table / 3/4"]
        dry=render_performance(factory(),DrumPerformance(pattern,120)).audio
        expected=pattern.clock_pattern().boundary(12,120)+5*SR
        self.assertEqual(len(dry),expected);self.assertTrue(dry.any())
        melody=SequencePerformance(SequencePattern(),120)
        together=render_performance(factory(),DrumPerformance(pattern,120,melody)).audio
        self.assertEqual(len(together),melody.pattern.boundary(16,120)+5*SR)
        self.assertTrue(np.isfinite(together).all());self.assertLessEqual(abs(together).max(),PEAK_CEILING)
        self.assertFalse(together[-2400:].any())

    def test_midi_channel_ten_velocity_meter_and_muted_tracks(self):
        pattern=drum_patterns()["Bram's Table / 3/4"]
        with TemporaryDirectory() as folder:
            path=Path(folder)/'choir.mid';write_drum_midi(path,pattern,120);data=path.read_bytes()
            self.assertTrue(data.startswith(b'MThd'))
            self.assertIn(bytes((255,88,4,3,2,24,8)),data)
            self.assertIn(bytes((0x99,36,108)),data)
            self.assertIn(bytes((0x89,36,0)),data)
            write_drum_midi(path,replace(pattern,muted=(True,)*7),120)
            self.assertNotIn(bytes((0x99,36,108)),path.read_bytes())


class DrumUIAndTransportTests(TestCase):
    def test_graphical_edits_meter_undo_and_pads_have_distinct_actions(self):
        root=tk.Tcl();changed=Mock();hit=Mock();play=Mock()
        panel=DrumPanel(root,changed,play,hit,Mock(),Mock(),Mock())
        panel.canvas=MagicMock(spec=tk.Canvas);panel.canvas.winfo_width.return_value=940
        original=panel.current();panel.choice.set("Bram's Table / 3/4");panel.load()
        self.assertEqual(panel.current().meter,'3/4');panel.undo();self.assertEqual(panel.current(),original)
        panel.redo();panel.meter.set('5/4');panel.change_meter();self.assertEqual(len(panel.current().tracks[0]),20)
        panel.edit(6,19,cycle=True);self.assertEqual(panel.current().tracks[6][19],48)
        panel.key('space');self.assertEqual(panel.current().tracks[6][19],0)
        panel.click(SimpleNamespace(x=30,y=panel.TOP+3*panel.ROW+5),False);hit.assert_called_once_with(3)
        panel.click(SimpleNamespace(x=165,y=panel.TOP+3*panel.ROW+5),False);self.assertTrue(panel.current().muted[3])
        play.assert_not_called()
        panel.apply(DrumPattern());self.assertFalse(panel.history)

    def test_atomic_together_start_tempo_restart_stop_and_midi_resume(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app;live=app.live
                live.ensure_output=Mock();live.schedule_auto_connect=Mock()
                drums=DrumPattern();melody=SequencePattern()
                live.bpm.set('120');live.start_drums(drums,melody)
                live._render_audio(480)
                self.assertEqual(live.drums.clock._clock,live.sequencer._clock)
                self.assertTrue(live.drums.snapshot[0] and live.sequencer.snapshot[0])
                live.configure_drums(drums,melody,90);live._render_audio(480)
                self.assertEqual(live.drums.clock._clock,live.sequencer._clock)
                self.assertEqual(live.sequencer.bpm,90)
                live.bpm.set('90');live.start_sequence(melody);live._render_audio(480)
                self.assertEqual(live.drums.clock._clock,live.sequencer._clock)
                self.assertTrue(live._together)
                live.start_drums(drums,melody);live.silence()
                self.assertFalse(live._render_audio(480).any())
                self.assertIsNone(live._rhythm_start);self.assertFalse(live._together)
                live.runtime.submit_message(0x90|(60<<8)|(90<<16))
                self.assertTrue(live._render_audio(480).any())
                fixture.assert_no_hardware(self)
            finally:fixture.close()
