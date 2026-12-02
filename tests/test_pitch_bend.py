"""Pitch, phase continuity, channel routing and saved gestures; no devices."""
from unittest import TestCase
from unittest.mock import Mock
from tempfile import TemporaryDirectory
import numpy as np
from synth_workshop.realtime import RealtimeSynth
from synth_workshop.presets import factory,INSTRUMENTS
from synth_workshop.engine import SR
from synth_workshop.pitch_bend import CENTER,RAMP_FRAMES,PitchWheel
from synth_workshop.midi_runtime import MidiRuntime,ArpSettings
from synth_workshop.keep_that import RollingCapture,CapturedVoice,captured_midi,_state_event
from test_midi_runtime import message
from test_realtime import render_length
from test_keep_that import midi_messages


def bend(channel,value):return message(0xe0+channel,value&127,value>>7)

def frequency(audio):
    wave=audio[:,0];indices=np.flatnonzero((wave[:-1]<=0)&(wave[1:]>0))
    crossings=indices-wave[indices]/(wave[indices+1]-wave[indices])
    return SR/np.mean(np.diff(crossings))


class PitchBendTests(TestCase):
    def test_live_panel_capture_adapter_receives_pitch_without_device_access(self):
        from test_live_panel import PanelFixture
        with TemporaryDirectory() as directory:
            fixture=PanelFixture(directory,silent=True)
            try:
                panel=fixture.panel
                panel.runtime.submit_message(message(0x90,60,100))
                panel.runtime.submit_message(bend(0,14000))
                audio=panel._render_audio(1024)
                self.assertTrue(audio.any())
                self.assertEqual(panel.runtime.synth.synth._pitch[0].value,14000)
                _,events,_=panel.capture.snapshot().materialize()
                self.assertTrue(any(e[2]=='bend' and e[5]==14000 for e in events))
                fixture.create_input.assert_not_called();fixture.create_output.assert_not_called()
                fixture.create_winmm_output.assert_not_called()
            finally:fixture.close()

    def test_endpoints_and_center_have_the_expected_a4_frequency(self):
        for value,semitones in ((0,-2),(CENTER,0),(16383,2)):
            synth=RealtimeSynth(factory('bass').changed(room=0,brightness=0,decay=2.5,attack_ms=1))
            synth.pitch_bend(value);synth.note_on(69,100)
            render_length(synth,4800)
            self.assertAlmostEqual(frequency(render_length(synth,24000)),440*2**(semitones/12),delta=.02)

    def test_bending_a_held_voice_does_not_restart_phase_or_envelope(self):
        for kind in INSTRUMENTS:
            a,b=RealtimeSynth(factory(kind)),RealtimeSynth(factory(kind))
            a.note_on(69,90);b.note_on(69,90)
            np.testing.assert_array_equal(a.render(8191),b.render(8191))
            a.pitch_bend(16383)
            # A new target starts at the existing frequency and oscillator phase.
            np.testing.assert_allclose(a.render(1),b.render(1),atol=3e-6,rtol=1e-5,err_msg=kind)
            self.assertEqual(a._voices[0].age,8192)
            self.assertEqual(a._voices[0].serial,1)

    def test_glides_retargets_and_releases_are_block_partition_invariant(self):
        for kind in INSTRUMENTS:
            def performance(block):
                synth=RealtimeSynth(factory(kind));synth.note_on(67,90)
                output=[];clock=0
                for at,value in ((811,16383),(1499,4000),(1777,8192),(2013,0),(6000,8192),(9000,None)):
                    output.append(render_length(synth,at-clock,block));clock=at
                    if value is not None:synth.pitch_bend(value)
                synth.note_off(67);output.append(render_length(synth,24000,block))
                return np.concatenate(output)
            np.testing.assert_allclose(performance(127),performance(1024),atol=2e-7,rtol=2e-6,err_msg=kind)

    def test_center_and_other_channels_preserve_unbent_audio_exactly(self):
        for kind in INSTRUMENTS:
            a,b=RealtimeSynth(factory(kind)),RealtimeSynth(factory(kind))
            a.pitch_bend(CENTER,1);a.pitch_bend(16383,0)
            a.note_on(60,80,1);b.note_on(60,80,1)
            np.testing.assert_array_equal(render_length(a,4800),render_length(b,4800))

    def test_14_bit_messages_are_applied_only_on_render_and_respect_channel_selection(self):
        runtime=MidiRuntime();runtime._on_note=Mock();runtime.set_channel(2)
        runtime.submit_message(bend(1,16383));runtime.submit_message(bend(2,12345))
        self.assertEqual(runtime.synth._pitch[2].value,CENTER)
        runtime.render(1)
        self.assertEqual(runtime.synth._pitch[1].value,CENTER)
        self.assertEqual(runtime.synth._pitch[2].value,12345)
        runtime.submit_message(message(0xe2,128,30));runtime.render(1)
        self.assertEqual(runtime.synth._pitch[2].value,12345)
        runtime._on_note.assert_not_called()
        self.assertTrue(all(w.value==CENTER for w in runtime.duet.synth._pitch))

    def test_safe_keys_and_arp_allow_expression_without_moving_the_backing_band(self):
        runtime=MidiRuntime();runtime.set_scale_guard(True);runtime.set_arp(ArpSettings(enabled=True))
        runtime.submit_message(message(0x92,60,100));runtime.submit_message(bend(2,16383))
        runtime.render(1024)
        self.assertTrue(runtime.synth._voices)
        self.assertEqual(runtime.synth._voices[0].channel,2)
        self.assertEqual(runtime.synth._pitch[2].value,16383)
        self.assertTrue(all(w.value==CENTER for w in runtime.duet.synth._pitch))

    def test_arp_changes_preserve_the_held_wheel_position(self):
        runtime=MidiRuntime();runtime.submit_message(bend(0,12000))
        runtime.submit_message(message(0x90,60,90));runtime.render(512)
        for settings in (ArpSettings(enabled=True),ArpSettings(enabled=True,bpm=120),ArpSettings(enabled=False)):
            runtime.set_arp(settings);runtime.render(512)
            self.assertEqual(runtime.synth._pitch[0].value,12000)
            self.assertTrue(runtime.synth.active_voice_count)

    def test_controller_reset_and_stop_return_pitch_to_center(self):
        runtime=MidiRuntime(factory('pad'));runtime.submit_message(message(0x90,60,90))
        runtime.submit_message(bend(0,0));runtime.render(1024)
        runtime.submit_message(message(0xb0,121,0));runtime.render(1024)
        self.assertEqual(runtime.synth._pitch[0].value,CENTER)
        self.assertTrue(runtime.synth._voices[0].key_down)
        runtime.submit_message(bend(0,16383));runtime.render(1);runtime.panic();runtime.render(1)
        self.assertFalse(runtime.synth._voices)
        self.assertTrue(all(w.value==CENTER and not w.active for w in runtime.synth._pitch))

    def test_sustain_and_pending_stolen_voices_use_their_own_channels(self):
        synth=RealtimeSynth(factory('bass'),max_voices=1)
        synth.note_on(60,90,0);synth.render(500)
        synth.pitch_bend(0,1);synth.note_on(64,90,1);synth.render(1000)
        self.assertEqual(synth._voices[0].channel,1);self.assertIsNotNone(synth._voices[0].pitch_origin)
        synth.sustain(1,True);synth.note_off(64,1);synth.pitch_bend(16383,1);synth.render(1024)
        self.assertTrue(synth._voices)
        synth.sustain(1,False);render_length(synth,SR)
        self.assertFalse(synth._voices)

    def test_invalid_bends_are_ignored_and_no_voice_is_created(self):
        synth=RealtimeSynth()
        for value,channel in ((True,0),(-1,0),(16384,0),(1.5,0),(0,16),(0,True)):
            synth.pitch_bend(value,channel)
        self.assertTrue(all(w.value==CENTER for w in synth._pitch))
        self.assertFalse(synth.render(512).any());self.assertFalse(synth._voices)

    def test_capture_restores_bend_at_a_trimmed_start_and_exports_range_and_reset(self):
        recorder=RollingCapture(seconds=1);voice=CapturedVoice(RealtimeSynth(factory('bass')),recorder,0)
        voice.pitch_bend(12345,2);voice.note_on(60,100,2)
        for _ in range(120):recorder.finish(voice.render(512))
        capture=recorder.snapshot();audio,events,missing=capture.materialize()
        self.assertEqual(missing,0)
        self.assertIn((0,0,'bend',2,0,12345),events)
        rows=midi_messages(captured_midi(events,len(audio)))[1]
        bends=[r for r in rows if r[1]==0xe2]
        self.assertEqual(bends[0],(0,0xe2,12345&127,12345>>7))
        self.assertEqual(bends[-1][1:],(0xe2,0,64))
        self.assertIn((0,0xb2,6,2),rows)
        self.assertLess(rows.index(bends[0]),next(i for i,r in enumerate(rows) if r[1]==0x92))

    def test_all_notes_off_preserves_bend_but_panic_records_a_center_reset(self):
        recorder=RollingCapture();voice=CapturedVoice(RealtimeSynth(),recorder,0)
        voice.pitch_bend(0,0);voice.note_on(60,90);voice.all_notes_off()
        state={}
        for event in recorder._pending:_state_event(state,event)
        self.assertEqual(state[(0,0,-2)],0)
        voice.panic()
        self.assertEqual(recorder._pending[-1],(0,0,'bend',0,0,CENTER))
