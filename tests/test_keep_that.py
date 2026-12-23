"""Real synth/clock/file integration; fake native devices, no playback."""
from dataclasses import replace
from pathlib import Path
import json
import struct
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import soundfile as sf
from synth_workshop.keep_that import RollingCapture, CapturedVoice, TakeWriter, save_capture, captured_midi
from synth_workshop.realtime import RealtimeSynth
from synth_workshop.engine import SR
from synth_workshop.midi_runtime import ArpSettings
from synth_workshop.duet import DuetSettings
from synth_workshop.sequencer import SequencePattern
from synth_workshop.drums import DrumPattern
from synth_workshop.effects import FXSettings
from synth_workshop.getting_started import starter_pipeline
from synth_workshop.pipeline import load_pipeline
from test_live_panel import PanelFixture, message


def midi_messages(payload):
    """Independent small SMF reader: verify every delta, channel message and end."""
    magic, size, fmt, tracks, ppq = struct.unpack('>4sIHHH', payload[:14])
    assert (magic,size,fmt,ppq)==(b'MThd',6,1,960)
    cursor=14; result=[]
    def number(data, pos):
        value=0
        for _ in range(4):
            byte=data[pos];pos+=1;value=(value<<7)|(byte&127)
            if byte<128:return value,pos
        raise AssertionError('Bad MIDI variable length value')
    for _ in range(tracks):
        assert payload[cursor:cursor+4]==b'MTrk'
        count=int.from_bytes(payload[cursor+4:cursor+8],'big');cursor+=8
        data=payload[cursor:cursor+count];cursor+=count;pos=0;tick=0;rows=[]
        while pos<len(data):
            delta,pos=number(data,pos);tick+=delta;status=data[pos];pos+=1
            if status==255:
                kind=data[pos];pos+=1;length,pos=number(data,pos)
                value=data[pos:pos+length];pos+=length;rows.append((tick,status,kind,value))
            else:
                assert status&0xf0 in (0x80,0x90,0xb0,0xe0)
                rows.append((tick,status,*data[pos:pos+2]));pos+=2
        assert rows[-1][1:3]==(255,47)
        result.append(rows)
    assert cursor==len(payload)
    return result


class CaptureTests(unittest.TestCase):
    def test_close_keeps_tk_owner_alive_until_save_finishes(self):
        from concurrent.futures import Future
        from unittest.mock import Mock
        from synth_workshop.ui import Workshop
        app=Workshop.__new__(Workshop)
        app.root=Mock();app.keep_status=Mock();app.take_writer=Mock()
        app.take_writer.future=Future()
        app._finish_close()
        app.root.withdraw.assert_called_once()
        app.root.destroy.assert_not_called()
        app.take_writer.close.assert_not_called()
        app.take_writer.future.set_result(Path('saved'))
        app._finish_close()
        app.take_writer.close.assert_called_once_with(wait=True)
        app.root.destroy.assert_called_once()

    def test_empty_capture_and_no_device_access(self):
        capture=RollingCapture()
        capture.finish(np.zeros((512,2),np.float32))
        with self.assertRaisesRegex(ValueError,'Play something'):capture.snapshot()

    def test_audio_is_immutable_exact_and_frame_aligned(self):
        capture=RollingCapture()
        source=np.full((517,2),.04,np.float32)
        capture.finish(source);frozen=capture.snapshot();source[:]=.3
        capture.finish(source)
        audio,events,gaps=frozen.materialize()
        np.testing.assert_array_equal(audio,np.full((517,2),.04,np.float32))
        self.assertEqual((len(audio),gaps,events),(517,0,[]))

    def test_silence_after_stop_does_not_erase_moment(self):
        capture=RollingCapture(seconds=5)
        capture.finish(np.full((480,2),.1,np.float32))
        for _ in range(700):capture.finish(np.zeros((4800,2),np.float32))
        audio,_,_=capture.snapshot().materialize()
        self.assertLessEqual(len(audio),5*SR)
        self.assertEqual(float(audio[0,0]),float(np.float32(.1)))
        capture.finish(np.full((480,2),.2,np.float32))
        audio,_,_=capture.snapshot().materialize()
        self.assertEqual(len(audio),480)
        self.assertEqual(float(audio[0,0]),float(np.float32(.2)))

    def test_window_boundary_reconstructs_sustained_note_and_pedal(self):
        capture=RollingCapture(seconds=1)
        capture.event(0,0,'on',2,60,83)
        capture.event(80,0,'pedal',2,64,127)
        capture.event(120,0,'off',2,60,0)
        for _ in range(120):capture.finish(np.full((1000,2),.03,np.float32))
        frozen=capture.snapshot();audio,events,_=frozen.materialize()
        self.assertEqual(len(audio),SR)
        self.assertEqual(events[:3],[(0,0,'pedal',2,64,127),(0,0,'on',2,60,83),(0,0,'off',2,60,0)])
        rows=midi_messages(captured_midi(events,len(audio)))[1]
        self.assertIn((0,0xb2,64,127),rows)
        self.assertIn((0,0x92,60,83),rows)
        self.assertIn((1920*96//120,0xb2,64,0),rows)

    def test_snapshot_contention_drops_capture_not_playback(self):
        capture=RollingCapture()
        source=np.full((1000,2),.05,np.float32)
        capture.finish(source)
        with capture._lock:capture.finish(source)  # Would deadlock with a blocking producer.
        capture.finish(source)
        audio,_,missing=capture.snapshot().materialize()
        self.assertEqual((len(audio),missing,capture.dropped_blocks),(3000,1000,1))
        np.testing.assert_array_equal(audio[1000:2000],0)

    def test_tiny_callbacks_and_event_flood_are_bounded(self):
        capture=RollingCapture()
        for _ in range(25000):capture.finish(np.full((1,2),.01,np.float32))
        self.assertLessEqual(len(capture._chunks),24576)
        for _ in range(4100):capture.event(capture.clock,0,'on',0,60,90)
        self.assertEqual(len(capture._pending),4096)
        self.assertEqual(capture.dropped_events,4)

    def test_observer_preserves_synthesis_exactly(self):
        original=RealtimeSynth();captured=CapturedVoice(RealtimeSynth(),RollingCapture(),0)
        for synth in (original,captured):synth.note_on(60,80,3);synth.sustain(3,True)
        np.testing.assert_array_equal(original.render(513),captured.render(513))
        for synth in (original,captured):synth.note_off(60,3);synth.sustain(3,False)
        np.testing.assert_array_equal(original.render(4096),captured.render(4096))
        self.assertEqual(captured.recorder._pending[-1],(513,0,'pedal',3,64,0))

    def test_drum_retrigger_does_not_receive_previous_hits_note_off(self):
        events=[(0,4,'hit',9,42,90),(480,4,'hit',9,42,80)]
        rows=midi_messages(captured_midi(events,SR))[-1]
        note_rows=[r for r in rows if r[1] in (0x89,0x99)]
        self.assertEqual([r[1] for r in note_rows],[0x99,0x89,0x99,0x89])
        self.assertEqual(note_rows[1][0],note_rows[2][0])

    def test_save_bundle_roundtrips_frames_sound_and_midi(self):
        capture=RollingCapture();capture.event(31,0,'on',0,67,82)
        capture.finish(np.full((3001,2),.01,np.float32));sound=starter_pipeline('instrument')
        with tempfile.TemporaryDirectory() as folder:
            path=save_capture(folder,capture.snapshot(),sound)
            info=sf.info(path/'performance.wav')
            self.assertEqual((info.frames,info.samplerate,info.channels,info.subtype),(3001,48000,2,'PCM_24'))
            self.assertEqual(load_pipeline(path/'sound.json'),sound)
            self.assertEqual(len(midi_messages((path/'performance.mid').read_bytes())),6)
            report=json.loads((path/'performance.json').read_text())
            self.assertEqual(report['events'][0],[31,0,'on',0,67,82])
            second=save_capture(folder,capture.snapshot(),sound)
            self.assertNotEqual(path,second)

    def test_failed_save_is_retryable_and_does_not_discard_snapshot(self):
        capture=RollingCapture();capture.finish(np.full((120,2),.1,np.float32))
        writer=TakeWriter();self.addCleanup(writer.close)
        with tempfile.TemporaryDirectory() as folder:
            with patch('synth_workshop.keep_that.save_capture',side_effect=OSError('disk full')):
                writer.submit(folder,capture.snapshot(),starter_pipeline('instrument'))
                with self.assertRaises(OSError):writer.future.result(timeout=2)
                path,error=writer.poll()
                self.assertIsNone(path);self.assertIn('disk full',str(error))
                self.assertIsNotNone(writer.pending)
            writer.submit(*writer.pending);writer.future.result(timeout=3)
            path,error=writer.poll()
            self.assertIsNone(error);self.assertTrue(path.is_dir());self.assertIsNone(writer.pending)


class LiveCaptureTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
        self.fixture=PanelFixture(folder.name,silent=True);self.addCleanup(self.fixture.close)
        self.panel=self.fixture.panel

    def render(self,frames):
        chunks=[]
        while frames:
            count=min(1024,frames);chunks.append(self.panel._render_audio(count));frames-=count
        return np.concatenate(chunks)

    def test_post_effect_audio_and_human_notes_are_captured(self):
        p=self.panel;p.set_effects(FXSettings(enabled=True,bloom=.4,delay=.35))
        p.runtime.submit_message(message(0x92,60,87))
        a=self.render(7341);p.runtime.submit_message(message(0x82,60))
        b=self.render(4211)
        audio,events,missing=p.capture.snapshot().materialize()
        np.testing.assert_array_equal(audio,np.concatenate((a,b)))
        self.assertEqual(missing,0)
        self.assertIn((0,0,'on',2,60,87),events)
        self.assertIn((7341,0,'off',2,60,0),events)

    def test_arp_captures_emitted_notes_at_gate_and_step_boundaries(self):
        p=self.panel;p.runtime.set_arp(ArpSettings(enabled=True,bpm=120))
        p.runtime.set_preview_notes([60,64,67],90);self.render(SR)
        _,events,_=p.capture.snapshot().materialize()
        ons=[e for e in events if e[1:3]==(0,'on')]
        self.assertEqual([e[4] for e in ons[:4]],[60,64,67,60])
        self.assertEqual([e[0] for e in ons[:4]],[0,12000,24000,36000])
        offs=[e for e in events if e[1:3]==(0,'off')]
        self.assertIn(7800,[e[0] for e in offs])

    def test_sequence_companion_bass_drums_are_separate_parts(self):
        p=self.panel;p.runtime.set_duet(DuetSettings(enabled=True,mode='Chords & bass',follow='Sequencer',density=.8))
        p.sequencer.play(SequencePattern(),96);p.drums.play(DrumPattern(),96)
        self.render(3*SR)
        audio,events,_=p.capture.snapshot().materialize()
        groups={e[1] for e in events if e[2] in ('on','hit')}
        self.assertTrue({1,2,3,4}.issubset(groups),groups)
        rows=midi_messages(captured_midi(events,len(audio)))
        for group in (1,2,3,4):
            self.assertTrue(any(r[1]&0xf0==0x90 for r in rows[group+1]))
        self.assertTrue(all(e[3]==9 for e in events if e[2]=='hit'))

    def test_stop_preserves_last_take_and_next_key_still_works(self):
        p=self.panel;p.runtime.set_preview_notes([60],80);self.render(3000)
        p.silence();self.render(1024)
        first=p.capture.snapshot();self.assertGreater(first.seconds,0)
        p.runtime.set_preview_notes([67],80);self.render(3000)
        _,events,_=p.capture.snapshot().materialize()
        self.assertTrue(any(e[2]=='on' and e[4]==67 for e in events))
        np.testing.assert_array_equal(first.materialize()[0],first.materialize()[0])
