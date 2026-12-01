"""Editing, persistence and shared audible/export timing, without devices."""
from dataclasses import replace
from pathlib import Path
import hashlib
import json
import tempfile
import unittest
import numpy as np
import soundfile as sf
from synth_workshop.moments import MomentLibrary, TimelineClip, SongSketch, split_part
from synth_workshop.keep_that import RollingCapture, save_capture
from synth_workshop.getting_started import starter_pipeline
from synth_workshop.moment_replay import MomentReplay
from synth_workshop.song_timeline import time_frames, time_text, song_layout


class SongTimelineTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name);self.library=MomentLibrary(self.folder/'takes')
        x=np.arange(48007,dtype=np.float64)
        self.source=np.column_stack((.08*np.sin(x*.035),.05*np.sin(x*.049))).astype(np.float32)
        capture=RollingCapture();capture.finish(self.source)
        self.path=save_capture(self.library.directory,capture.snapshot(),starter_pipeline('instrument'))
        self.identifier=self.path.name
        self.rows={r.identifier:r for r in self.library.scan()[0]}

    def test_v1_song_opens_as_full_moments_and_first_edit_keeps_recovery_copy(self):
        old=dict(version=1,name='A waltz',moments=[self.identifier,self.identifier])
        original=json.dumps(old).encode();path=self.library.directory/'song-sketch.json';path.write_bytes(original)
        song=self.library.read_sketch()
        self.assertEqual(song.moments,tuple(old['moments']))
        self.assertTrue(all(c.start==0 and c.end is None and c.repeats==1 for c in song.clips))
        edit=song.with_clips((TimelineClip(self.identifier,1001,24003,3),song.clips[1]))
        self.library.save_sketch(edit);self.assertEqual(self.library.read_sketch(),edit)
        backup=self.library.directory/'song-sketch-before-timeline.json'
        self.assertEqual(backup.read_bytes(),original)
        self.library.save_sketch(replace(edit,name='Revised waltz'))
        self.assertEqual(backup.read_bytes(),original)

    def test_v2_validates_exact_fields_and_numeric_types(self):
        self.library.save_sketch(SongSketch('Song',(self.identifier,)))
        path=self.library.directory/'song-sketch.json';base=json.loads(path.read_text())
        for field,value in (('start',True),('end',-1),('repeats',0),('repeats',17),('start',.5),('end',4800001)):
            data=json.loads(json.dumps(base));data['clips'][0][field]=value;path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):self.library.read_sketch()
        for field,value in (('snap','yes'),('bpm',True),('bpm',float('nan'))):
            data=dict(base);data[field]=value;path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):self.library.read_sketch()
        data=dict(base);data['clips'][0]['unknown']=1;path.write_text(json.dumps(data))
        with self.assertRaises(ValueError):self.library.read_sketch()

    def test_trim_repeat_reorder_preview_and_export_have_identical_frames(self):
        before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.path.iterdir()}
        song=SongSketch('Best bits',clips=(TimelineClip(self.identifier,1201,9203,3),TimelineClip(self.identifier,24011,40007,2)))
        prepared=self.library.prepare(song)
        self.assertEqual(len(prepared),5)
        self.assertIs(prepared[0],prepared[1]);self.assertEqual(len(prepared[0].audio),8002)
        self.assertEqual(len(prepared[-1].audio),15996)
        expected=np.concatenate([p.audio for p in prepared])
        export=self.library.export(song,self.folder/'song.wav');exported,rate=sf.read(export,dtype='float32')
        self.assertEqual((rate,len(exported)),(48000,55998))
        np.testing.assert_allclose(exported,expected,atol=2**-23)
        for size in (127,512,1024):
            player=MomentReplay();player.start(prepared,0);chunks=[]
            while (block:=player.render(size,0)) is not None:chunks.append(block)
            heard=np.concatenate(chunks)
            np.testing.assert_array_equal(heard[:len(expected)],expected)
            self.assertFalse(heard[len(expected):].any())
        for name,digest in before.items():self.assertEqual(hashlib.sha256((self.path/name).read_bytes()).hexdigest(),digest)

    def test_trim_reads_exact_requested_segment_before_edge_fades(self):
        original,_=sf.read(self.path/'performance.wav',dtype='float32')
        clip=TimelineClip(self.identifier,1011,9099)
        actual=self.library.prepare(SongSketch('Cut',clips=(clip,)))[0].audio
        np.testing.assert_array_equal(actual[240:-240],original[1251:8859])
        self.assertEqual(float(actual[0,0]),0);self.assertEqual(float(actual[-1,0]),0)
        self.assertFalse(actual.flags.writeable)

    def test_invalid_trim_cannot_read_beyond_recording_or_export_partial_song(self):
        song=SongSketch('Out of bounds',clips=(TimelineClip(self.identifier,1,50000),))
        target=self.folder/'existing.wav';target.write_bytes(b'keep me')
        with self.assertRaises(ValueError):self.library.export(song,target)
        self.assertEqual(target.read_bytes(),b'keep me')

    def test_repeat_duration_is_bounded_even_for_short_input(self):
        clip=TimelineClip(self.identifier,0,48000,16)
        self.assertEqual(clip.length(48007),768000)
        song=SongSketch('Repeated',clips=(clip,)*32)
        self.assertEqual(sum(c.length(48007) for c in song.clips),512*48000)
        # A 60-second source repeated 16 times exceeds ten minutes before loading it.
        with sf.SoundFile(self.path/'performance.wav','w',samplerate=48000,channels=2,subtype='PCM_24') as output:
            for _ in range(60):output.write(np.zeros((48000,2),np.float32))
        with self.assertRaisesRegex(ValueError,'ten minutes'):
            self.library.prepare(SongSketch('Too long',clips=(TimelineClip(self.identifier,repeats=16),)))

    def test_split_preserves_source_order_inside_and_between_repeats(self):
        clip=TimelineClip(self.identifier,100,2100,4)
        original=np.tile(np.arange(100,2100),4)
        for at in (1,1500,2000,2500,7999):
            pieces=split_part(clip,at,48007)
            material=np.concatenate([np.tile(np.arange(c.start,c.end),c.repeats) for c in pieces])
            np.testing.assert_array_equal(material,original)
            self.assertIn(at,np.cumsum([c.length(48007) for c in pieces]))
        for at in (0,8000,True,.5):
            with self.assertRaises(ValueError):split_part(clip,at,48007)

    def test_layout_keeps_loops_joined_and_reordering_is_deterministic(self):
        a=TimelineClip(self.identifier,0,1000,4);b=TimelineClip(self.identifier,1500,4500)
        song=SongSketch('Join',clips=(a,b))
        self.assertEqual(song_layout(song,self.rows),((0,4000),(4000,7000)))
        self.assertEqual(song_layout(song.with_clips((b,a)),self.rows),((0,3000),(3000,7000)))
        self.assertEqual(song_layout(song,{}),((0,0),(0,0)))

    def test_time_controls_accept_musician_facing_times_and_reject_nonfinite_values(self):
        for text,frames in (('0:12.500',600000),('12.5',600000),('1:00',2880000),('0',0)):
            self.assertEqual(time_frames(text),frames)
            self.assertEqual(time_frames(time_text(frames)),frames)
        self.assertEqual(time_text(60*48000-1),'1:00.000')
        self.assertEqual(time_text(120*48000-1),'2:00.000')
        for text in ('nan','inf','-1','1:60','1:2:3','1000','hello'):
            with self.assertRaises(ValueError):time_frames(text)

    def test_waveform_is_bounded_and_does_not_modify_audio(self):
        before=(self.path/'performance.wav').read_bytes()
        identifier,frames,peaks=self.library.waveform(self.identifier)
        self.assertEqual((identifier,frames,len(peaks)),(self.identifier,48007,640))
        self.assertTrue(all(low<=high and abs(low)<=.5012 and abs(high)<=.5012 for low,high in peaks))
        self.assertEqual((self.path/'performance.wav').read_bytes(),before)

    def test_repeat_field_does_not_shift_cuts_due_to_display_rounding(self):
        from unittest.mock import Mock
        from synth_workshop.song_timeline import SongTimeline
        clip=TimelineClip(self.identifier,1001,48007)
        ui=SongTimeline.__new__(SongTimeline);ui.part=lambda:clip;ui.selected=0;ui.panel=Mock()
        ui.start=Mock();ui.end=Mock();ui.repeats=Mock()
        ui.start.get.return_value=time_text(clip.start);ui.end.get.return_value=time_text(clip.end)
        ui.repeats.get.return_value='2';ui._displayed_times=(ui.start.get(),ui.end.get())
        ui.apply_times()
        ui.panel.change_part.assert_called_once_with(0,replace(clip,repeats=2))
