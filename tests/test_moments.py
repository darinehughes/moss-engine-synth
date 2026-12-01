"""File, replay and library checks without a window or native device."""
from dataclasses import replace
from pathlib import Path
import hashlib
import json
import os
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import soundfile as sf
from synth_workshop.keep_that import RollingCapture, save_capture
from synth_workshop.moments import MomentLibrary, SongSketch, ReplayClip, MAX_CLIPS
from synth_workshop.moment_replay import MomentReplay
from synth_workshop.getting_started import starter_pipeline
from synth_workshop.effects import FXSettings
from test_live_panel import PanelFixture, message


class MomentFilesTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.library=MomentLibrary(self.base/'takes')
        self.sound=starter_pipeline('instrument')

    def take(self, value=.05, frames=3001):
        capture=RollingCapture();capture.event(0,0,'on',0,60,90)
        capture.finish(np.full((frames,2),value,np.float32))
        return save_capture(self.library.directory,capture.snapshot(),self.sound)

    def test_empty_library_has_no_side_effects(self):
        self.assertEqual(self.library.scan(),([],[]))
        self.assertEqual(self.library.read_sketch(),SongSketch())
        self.assertFalse(self.library.directory.exists())

    def test_old_keep_bundles_are_browsable_without_migration(self):
        path=self.take();rows,warnings=self.library.scan()
        self.assertEqual(warnings,[]);self.assertEqual(len(rows),1)
        self.assertEqual(rows[0].identifier,path.name)
        self.assertEqual(rows[0].frames,3001);self.assertTrue(rows[0].has_sound and rows[0].has_midi)
        self.assertFalse((path/'moment.json').exists())
        self.assertEqual(self.library.sound(path.name),self.sound)

    def test_name_notes_unicode_and_duplicate_names_preserve_original_bytes(self):
        paths=[self.take(),self.take(.08)]
        hashes={p:hashlib.sha256(p.read_bytes()).hexdigest() for folder in paths for p in folder.iterdir()}
        for folder in paths:self.library.rename(folder.name,'🌿 Moss / verse: one','Try this under the chorus')
        rows,warnings=self.library.scan()
        self.assertFalse(warnings);self.assertEqual([r.name for r in rows],['🌿 Moss / verse: one']*2)
        self.assertEqual(len({r.identifier for r in rows}),2)
        for path,digest in hashes.items():self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),digest)

    def test_invalid_names_and_traversal_do_not_write(self):
        path=self.take()
        for name in ('',' ','x'*81,'bad\nname'):
            with self.assertRaises(ValueError):self.library.rename(path.name,name,'')
        for identifier in ('../outside','Keep-../outside',str(path),'.partial.saving'):
            with self.assertRaises(ValueError):self.library.sound(identifier)
        self.assertFalse((path/'moment.json').exists())

    def test_corrupt_metadata_recovers_with_name_and_partial_takes_are_ignored(self):
        path=self.take();(path/'moment.json').write_text('{broken')
        (self.library.directory/'.unfinished.saving').mkdir()
        rows,warnings=self.library.scan()
        self.assertEqual(len(rows),1);self.assertEqual(len(warnings),1)
        self.library.rename(path.name,'Recovered','')
        self.assertEqual(self.library.scan()[1],[])
        self.assertEqual(self.library.scan()[0][0].name,'Recovered')

    def test_bad_audio_is_skipped_and_missing_optional_files_still_allow_replay(self):
        first=self.take();second=self.take()
        (first/'performance.wav').write_bytes(b'not a wave')
        (second/'sound.json').unlink();(second/'performance.mid').unlink()
        rows,warnings=self.library.scan()
        self.assertEqual(len(rows),1);self.assertEqual(len(warnings),1)
        self.assertFalse(rows[0].has_sound or rows[0].has_midi)
        self.assertEqual(len(self.library.prepare((second.name,))),1)

    def test_sketch_persists_order_repetitions_and_stable_references(self):
        a,b=self.take(),self.take(.07)
        sketch=SongSketch('Verse → chorus',(a.name,b.name,a.name))
        self.library.save_sketch(sketch);self.library.rename(a.name,'New verse title','')
        self.assertEqual(MomentLibrary(self.library.directory).read_sketch(),sketch)
        prepared=self.library.prepare(sketch.moments)
        self.assertIs(prepared[0],prepared[2]);self.assertEqual(prepared[0].name,'New verse title')
        self.assertFalse(prepared[0].audio.flags.writeable)

    def test_missing_sketch_reference_is_preserved_but_cannot_play(self):
        path=self.take();sketch=SongSketch('Recover later',(path.name,))
        self.library.save_sketch(sketch)
        path.rename(path.with_name('.moved.saving'))
        self.assertEqual(self.library.read_sketch(),sketch)
        with self.assertRaisesRegex(ValueError,'missing'):self.library.prepare(sketch.moments)

    def test_sketch_bounds_and_corrupt_formats(self):
        with self.assertRaises(ValueError):SongSketch('Song',('Keep-20261130-120000-00000000',)*(MAX_CLIPS+1))
        self.library.save_sketch(SongSketch())
        (self.library.directory/'song-sketch.json').write_text(json.dumps({'version':True,'name':'X','moments':[]}))
        with self.assertRaises(ValueError):self.library.read_sketch()
        (self.library.directory/'song-sketch.json').write_text(' '*16385)
        with self.assertRaises(ValueError):self.library.read_sketch()

    def test_long_sketch_refuses_and_each_audio_format_is_checked(self):
        path=self.take(frames=48000)
        sf.write(path/'performance.wav',np.zeros((2,2)),44100,subtype='PCM_24')
        with self.assertRaisesRegex(ValueError,'48 kHz'):self.library.prepare((path.name,))
        # Sparse file writer avoids a giant in-memory test array.
        with sf.SoundFile(path/'performance.wav',mode='w',samplerate=48000,channels=2,subtype='PCM_24') as f:
            for _ in range(60):f.write(np.full((48000,2),.01,np.float32))
        with self.assertRaisesRegex(ValueError,'ten minutes'):self.library.prepare((path.name,)*11)

    def test_export_matches_audition_order_fades_and_full_pcm_frames(self):
        a,b=self.take(.03,3001),self.take(.09,4811)
        ids=(b.name,a.name,b.name);clips=self.library.prepare(ids)
        output=self.library.export(ids,self.base/'A song.wav')
        actual,rate=sf.read(output,dtype='float32',always_2d=True)
        expected=np.concatenate([c.audio for c in clips])
        np.testing.assert_allclose(actual,expected,atol=2**-23)
        self.assertEqual((rate,len(actual),sf.info(output).subtype),(48000,12623,'PCM_24'))
        payload=output.read_bytes();data=payload.index(b'data')
        self.assertEqual(int.from_bytes(payload[data+4:data+8],'little'),len(actual)*6)
        self.assertEqual(float(actual[0,0]),0);self.assertEqual(float(actual[-1,0]),0)
        self.assertAlmostEqual(float(actual[500,0]),.09,places=6)
        with self.assertRaisesRegex(ValueError,'outside'):self.library.export(ids,a/'performance.wav')

    def test_failed_export_does_not_destroy_existing_destination(self):
        path=self.take();target=self.base/'song.wav';target.write_bytes(b'original')
        with patch('synth_workshop.moments.os.replace',side_effect=OSError('locked')):
            with self.assertRaises(OSError):self.library.export((path.name,),target)
        self.assertEqual(target.read_bytes(),b'original')
        self.assertFalse(list(self.base.glob('.mes-song-*')))

    def test_accepted_metadata_write_finishes_when_close_arrives_before_worker_start(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from synth_workshop.moments_panel import MomentsPanel
        gate=Event();panel=MomentsPanel.__new__(MomentsPanel)
        panel.executor=ThreadPoolExecutor(max_workers=1)
        panel._epoch=0;panel._kind='sketch'
        panel.executor.submit(gate.wait,3)
        sketch=SongSketch('Saved during close')
        panel.future=panel.executor.submit(self.library.save_sketch,sketch)
        try:
            panel.close();gate.set()
            self.assertEqual(panel.future.result(timeout=3),sketch)
            self.assertEqual(self.library.read_sketch(),sketch)
        finally:
            gate.set();panel.close(wait=True)

    def test_linked_take_is_not_followed(self):
        path=self.take();alias=self.library.directory/'Keep-20261130-110000-11111111'
        try:alias.symlink_to(path,target_is_directory=True)
        except OSError:self.skipTest('Symlink privileges unavailable')
        rows,warnings=self.library.scan()
        self.assertEqual(len(rows),1);self.assertTrue(warnings)
        with self.assertRaises(ValueError):self.library.rename(alias.name,'No','')


class ReplayTests(unittest.TestCase):
    def test_pending_browser_replay_cannot_restart_after_stop_or_new_input(self):
        from concurrent.futures import Future
        from unittest.mock import Mock
        from synth_workshop.moments_panel import MomentsPanel
        for epoch,serial in ((2,7),(1,8)):
            panel=MomentsPanel.__new__(MomentsPanel)
            panel.app=Mock();panel.app.silent=False
            panel.app.live._input_serial=serial
            panel.app.live.moment_replay.snapshot=(False,'',0,0)
            panel._kind='replay';panel._replay_epoch=1;panel._epoch=epoch
            panel._loading_input_serial=7;panel._refresh_pending=False
            panel.future=Future();panel.future.set_result(self.clips())
            panel.status=Mock();panel.play_status=Mock();panel.controls=Mock()
            panel.poll()
            panel.app.live.ensure_output.assert_not_called()
            panel.app.live.moment_replay.start.assert_not_called()
            self.assertIsNone(panel.future)

    def test_browser_save_finishes_before_tk_is_destroyed_on_close(self):
        from concurrent.futures import Future
        from unittest.mock import Mock
        from synth_workshop.ui import Workshop
        app=Workshop.__new__(Workshop);app.root=Mock();app.keep_status=Mock()
        app.take_writer=Mock();app.take_writer.future=None
        app.moments=Mock();app.moments.future=Future()
        app._finish_close();app.root.destroy.assert_not_called()
        app.moments.future.set_result(None);app._finish_close()
        app.moments.close.assert_called_once_with(wait=True)
        app.root.destroy.assert_called_once()

    def clips(self):
        arrays=[np.full((1501,2),.02,np.float32),np.full((2011,2),.08,np.float32)]
        for a in arrays:a.flags.writeable=False
        return tuple(ReplayClip(str(i),'Part '+str(i),a) for i,a in enumerate(arrays))

    def test_partition_independent_order_length_and_end(self):
        clips=self.clips();expected=np.concatenate([c.audio for c in clips])
        for frames in (127,512,1024):
            player=MomentReplay();player.start(clips,0);output=[]
            while True:
                block=player.render(frames,0)
                if block is None:break
                output.append(block)
            result=np.concatenate(output)
            np.testing.assert_array_equal(result[:len(expected)],expected)
            self.assertFalse(result[len(expected):].any())
            self.assertEqual(player.snapshot[2:],(3512,3512))

    def test_stop_cancels_pending_start_and_new_midi_interrupts(self):
        player=MomentReplay();player.start(self.clips(),7);player.stop()
        self.assertIsNone(player.render(512,7))
        player.start(self.clips(),7);self.assertIsNotNone(player.render(512,7))
        self.assertIsNone(player.render(512,8));self.assertFalse(player.snapshot[0])

    def test_live_integration_bypasses_fx_and_capture_and_new_key_recovers(self):
        with tempfile.TemporaryDirectory() as folder:
            fixture=PanelFixture(folder,silent=True)
            self.addCleanup(fixture.close);p=fixture.panel
            p.runtime.set_preview_notes([60],90);p._render_audio(1024);p.silence()
            p.set_effects(FXSettings(enabled=True,fuzz_mix=1,delay=.5,reverb=.65))
            p._render_audio(512)
            capture=p.capture.snapshot();before=capture.materialize()[0]
            clips=self.clips();p.moment_replay.start(clips,p._input_serial)
            result=p._render_audio(512)
            np.testing.assert_array_equal(result,clips[0].audio[:512])
            np.testing.assert_array_equal(p.capture.snapshot().materialize()[0],before)
            p.runtime.submit_message(message(0x90,67,90));new=p._render_audio(512)
            self.assertFalse(p.moment_replay.snapshot[0]);self.assertTrue(new.any())
            p.silence();self.assertFalse(p._render_audio(512).any())
