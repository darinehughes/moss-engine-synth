"""Portable backups from synthetic temporary sources; no audio or UI devices."""
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from synth_workshop.engine import SR
from synth_workshop.moments import MomentLibrary, SongSketch, TimelineClip
from synth_workshop.song_bundle import (
    BundleCancelled, FILE_LIMITS, export_song_bundle, plan_song_bundle,
)
import synth_workshop.song_bundle as bundle


A = 'Keep-20261201-010203-1234abcd'
B = 'Keep-20261201-010204-5678abcd'
C = 'Keep-20261201-010205-9876abcd'


def write_wave(path, frames=1001, *, rate=SR, channels=2, bits=24, split_frame=False):
    """A silent PCM source; sparse writing also keeps limit checks inexpensive."""
    alignment=channels*(bits//8)
    length=frames*alignment+bool(split_frame)
    fmt=struct.pack('<HHIIHH',1,channels,rate,rate*alignment,alignment,bits)
    with path.open('wb') as stream:
        stream.write(b'RIFF'+struct.pack('<I',36+length+length%2)+b'WAVEfmt '+struct.pack('<I',16)+fmt)
        stream.write(b'data'+struct.pack('<I',length))
        if length:stream.seek(length-1,1);stream.write(b'\0')
        if length%2:stream.write(b'\0')


class SongBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name)
        self.library=MomentLibrary(self.base/'takes')
        self.destination=self.base/'My song.mesi-song.zip'
        self.take(A);self.take(B,frames=2003)
        self.sketch=SongSketch('Moonlit chorus',clips=(TimelineClip(A,11,999,3),TimelineClip(B,100,None,2),TimelineClip(A,99,500)),bpm=101.5,snap=True)
        self.library.save_sketch(SongSketch('Unchanged working song'))

    def take(self,identifier,frames=1001,optional=True):
        folder=self.library.directory/identifier;folder.mkdir(parents=True)
        write_wave(folder/'performance.wav',frames)
        if optional:
            (folder/'performance.mid').write_bytes(b'MThd'+struct.pack('>IHHH',6,0,1,960)+b'MTrk\0\0\0\4\0\xff\x2f\0')
            (folder/'sound.json').write_bytes(b'{"original":"sound bytes preserved for recovery"}\n')
            (folder/'performance.json').write_text('{"events": []}\n',encoding='utf-8')
            (folder/'moment.json').write_text('{"version":1,"name":"Quiet tide","notes":"Try the chorus twice"}\n',encoding='utf-8')
        return folder

    def original_bytes(self):
        return {path:path.read_bytes() for path in self.library.directory.rglob('*') if path.is_file()}

    def no_output(self):
        self.assertFalse(self.destination.exists())
        self.assertFalse(list(self.base.glob('.mesi-song-*.saving')))

    def test_roundtrip_deduplicates_full_originals_and_preserves_exact_arrangement_hashes(self):
        before=self.original_bytes()
        plan=plan_song_bundle(self.library,self.sketch)
        self.assertEqual([m.identifier for m in plan.moments],[A,B])
        self.assertEqual([m.frames for m in plan.moments],[1001,2003])
        self.assertFalse(plan.warnings)
        result=export_song_bundle(self.library,self.sketch,self.destination)
        self.assertEqual(result.path,self.destination)
        self.assertEqual((result.moments,result.files),(2,12))
        self.assertEqual(result.bytes,self.destination.stat().st_size)
        self.assertLessEqual(result.bytes,plan.archive_upper_bytes)
        with zipfile.ZipFile(result.path) as archive:
            manifest=json.loads(archive.read('manifest.json'))
            self.assertEqual(len(archive.infolist()),13)
            self.assertTrue(all(i.compress_type==zipfile.ZIP_STORED for i in archive.infolist()))
            self.assertEqual(manifest['kind'],'mesi-song-bundle')
            self.assertEqual((manifest['version'],manifest['sample_rate']),(1,SR))
            self.assertEqual(manifest['song'],dict(version=2,name=self.sketch.name,bpm=101.5,snap=True,clips=[
                dict(moment=c.identifier,start=c.start,end=c.end,repeats=c.repeats) for c in self.sketch.clips]))
            self.assertNotIn(str(self.base),json.dumps(manifest))
            for item in manifest['generated_files']:
                content=archive.read(item['name'])
                self.assertEqual(item['bytes'],len(content))
                self.assertEqual(item['sha256'],hashlib.sha256(content).hexdigest())
            for moment in manifest['moments']:
                for item in moment['files']:
                    payload=archive.read('takes/'+moment['id']+'/'+item['name'])
                    original=before[self.library.directory/moment['id']/item['name']]
                    self.assertEqual(payload,original)
                    self.assertEqual(item['bytes'],len(payload))
                    self.assertEqual(item['sha256'],hashlib.sha256(payload).hexdigest())
        self.assertEqual(self.original_bytes(),before)

    def test_only_referenced_allowlisted_files_are_read_or_included(self):
        unused=self.take(C);(unused/'private.txt').write_text('Unrelated idea')
        (self.library.directory/A/'unrelated.txt').write_text('Do not include')
        extra=self.library.directory/A/'private';extra.mkdir();(extra/'secret.txt').write_text('Nested unrelated data')
        (self.library.directory/'song-sketch-before-timeline.json').write_text('Not part of the backup')
        result=export_song_bundle(self.library,self.sketch,self.destination)
        with zipfile.ZipFile(result.path) as archive:
            names=set(archive.namelist())
            expected={'manifest.json','README.txt','takes/song-sketch.json'}|{'takes/'+identifier+'/'+name for identifier in (A,B) for name in FILE_LIMITS}
            self.assertEqual(names,expected)
            self.assertFalse(any(C in name or '..' in name or '\\' in name for name in names))

    def test_missing_optional_files_warn_but_missing_display_name_is_normal(self):
        self.take(C,optional=False)
        sketch=SongSketch('Earlier recording',(C,))
        plan=plan_song_bundle(self.library,sketch)
        self.assertEqual(len(plan.warnings),3)
        self.assertFalse(any('moment.json' in warning for warning in plan.warnings))
        result=export_song_bundle(self.library,sketch,self.destination)
        with zipfile.ZipFile(result.path) as archive:
            self.assertEqual(set(archive.namelist()),{'manifest.json','README.txt','takes/song-sketch.json',f'takes/{C}/performance.wav'})
            self.assertEqual(json.loads(archive.read('manifest.json'))['warnings'],list(result.warnings))

    def test_export_can_restore_directly_into_a_new_data_folder_without_editing_json(self):
        result=export_song_bundle(self.library,self.sketch,self.destination)
        restored=self.base/'new-empty-data';restored.mkdir()
        with zipfile.ZipFile(result.path) as archive:
            for entry in archive.infolist():
                path=restored/entry.filename;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(archive.read(entry))
            instructions=archive.read('README.txt').decode('utf-8')
            self.assertIn('--data-dir',instructions)
            self.assertIn('NEW, EMPTY',instructions)
            self.assertIn('Never merge into or overwrite',instructions)
        library=MomentLibrary(restored/'takes')
        self.assertEqual(library.read_sketch(),self.sketch)
        prepared=library.prepare(library.read_sketch())
        self.assertEqual(sum(len(part.audio) for part in prepared),sum(c.length({A:1001,B:2003}[c.identifier]) for c in self.sketch.clips))

    def test_large_event_report_is_preserved_without_the_small_sidecar_limit(self):
        path=self.library.directory/A/'performance.json'
        payload=json.dumps({'events':[[0,0,'on',0,60,90]]*1500},indent=2).encode()
        self.assertGreater(len(payload),16384);path.write_bytes(payload)
        result=export_song_bundle(self.library,self.sketch,self.destination)
        with zipfile.ZipFile(result.path) as archive:
            self.assertEqual(archive.read(f'takes/{A}/performance.json'),payload)

    def test_pcm16_is_preserved_without_conversion(self):
        path=self.library.directory/A/'performance.wav';write_wave(path,bits=16)
        original=path.read_bytes()
        result=export_song_bundle(self.library,SongSketch('PCM16',(A,)),self.destination)
        with zipfile.ZipFile(result.path) as archive:self.assertEqual(archive.read(f'takes/{A}/performance.wav'),original)

    def test_missing_required_recording_and_empty_song_never_publish(self):
        (self.library.directory/A/'performance.wav').unlink()
        with self.assertRaisesRegex(ValueError,'missing'):
            export_song_bundle(self.library,self.sketch,self.destination)
        with self.assertRaisesRegex(ValueError,'Add a moment'):
            export_song_bundle(self.library,SongSketch(),self.destination)
        self.no_output()

    def test_known_duration_and_trim_bounds_are_checked_before_creating_output(self):
        path=self.library.directory/A/'performance.wav';write_wave(path,frames=60*SR)
        long=SongSketch('Too long',clips=(TimelineClip(A,repeats=11),))
        with self.assertRaisesRegex(ValueError,'ten minutes'):
            export_song_bundle(self.library,long,self.destination)
        write_wave(path,frames=300)
        with self.assertRaisesRegex(ValueError,'beyond'):
            export_song_bundle(self.library,self.sketch,self.destination)
        self.no_output()

    def test_short_trims_do_not_underestimate_full_source_bytes(self):
        path=self.library.directory/A/'performance.wav';write_wave(path,frames=60*SR)
        sketch=SongSketch('Tiny cut',clips=(TimelineClip(A,0,10,16),))
        plan=plan_song_bundle(self.library,sketch)
        self.assertGreater(plan.source_bytes,60*SR*6)
        self.assertEqual(len(plan.moments),1)

    def test_wav_format_alignment_truncation_and_chunk_bounds(self):
        path=self.library.directory/A/'performance.wav'
        for options in (dict(rate=44100),dict(channels=1),dict(bits=32),dict(frames=0),dict(split_frame=True)):
            with self.subTest(options=options):
                write_wave(path,**options)
                with self.assertRaises(ValueError):export_song_bundle(self.library,self.sketch,self.destination)
        write_wave(path);original=path.read_bytes()
        for payload in (original[:-1],original+b'extra',b'not wave'):
            path.write_bytes(payload)
            with self.assertRaises(ValueError):export_song_bundle(self.library,self.sketch,self.destination)
        path.write_bytes(original)
        with patch.object(bundle,'MAX_WAV_CHUNKS',1):
            with self.assertRaisesRegex(ValueError,'chunks'):
                export_song_bundle(self.library,self.sketch,self.destination)
        self.no_output()

    def test_per_file_limits_refuse_oversized_metadata_without_reading_it(self):
        path=self.library.directory/A/'performance.json'
        with path.open('wb') as stream:stream.seek(FILE_LIMITS['performance.json']);stream.write(b'x')
        with self.assertRaisesRegex(ValueError,'size limit'):
            export_song_bundle(self.library,self.sketch,self.destination)
        self.no_output()

    def test_destinations_never_overwrite_existing_files_or_write_inside_takes(self):
        self.destination.write_bytes(b'Previous backup')
        with self.assertRaisesRegex(FileExistsError,'Choose a new filename'):
            export_song_bundle(self.library,self.sketch,self.destination)
        self.assertEqual(self.destination.read_bytes(),b'Previous backup')
        for path in (self.library.directory/'backup.zip',self.base/'missing'/'backup.zip',
                     self.base/'child'/'..'/'backup.zip',self.base/'not-a-zip.wav'):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):export_song_bundle(self.library,self.sketch,path)
                self.assertFalse(path.exists())
        self.assertFalse(list(self.base.glob('.mesi-song-*.saving')))

    def test_publication_race_preserves_newly_existing_destination(self):
        operation='rename' if os.name=='nt' else 'link'
        publish=getattr(os,operation)
        def collide(source,destination):
            Path(destination).write_bytes(b'Another completed backup')
            return publish(source,destination)
        with patch.object(bundle.os,operation,side_effect=collide):
            with self.assertRaisesRegex(FileExistsError,'not replaced'):
                export_song_bundle(self.library,self.sketch,self.destination)
        self.assertEqual(self.destination.read_bytes(),b'Another completed backup')
        self.assertFalse(list(self.base.glob('.mesi-song-*.saving')))

    def test_windows_alias_device_and_alternate_stream_destinations_are_rejected(self):
        for destination in (self.base/'takes.'/'nested-backup.zip',self.base/'takes '/'nested-backup.zip',self.base/'takes. '/'nested-backup.zip',
                            self.base/'backup.zip:private.zip',self.base/'CON.zip',self.base/'LPT1.zip',
                            self.base/'backup.zip ',self.base/'backup.zip.'):
            with self.subTest(destination=destination):
                with self.assertRaisesRegex(ValueError,'normal Windows filename'):
                    export_song_bundle(self.library,self.sketch,destination)
        self.assertFalse((self.library.directory/'nested-backup.zip').exists())
        if os.name=='nt':
            for destination in ('\\\\?\\'+str(self.destination),'\\\\.\\'+str(self.destination)):
                with self.assertRaisesRegex(ValueError,'device path'):
                    export_song_bundle(self.library,self.sketch,destination)
        self.no_output()

    def test_insufficient_space_and_write_errors_leave_no_partial_archive(self):
        before=self.original_bytes()
        with patch.object(bundle.shutil,'disk_usage',return_value=SimpleNamespace(free=0)):
            with self.assertRaisesRegex(OSError,'free space'):
                export_song_bundle(self.library,self.sketch,self.destination)
        self.no_output()
        real_copy=bundle._copy_source
        def failed_copy(*args):real_copy(*args);raise OSError('disk became full')
        with patch.object(bundle,'_copy_source',side_effect=failed_copy):
            with self.assertRaisesRegex(OSError,'disk became full'):
                export_song_bundle(self.library,self.sketch,self.destination)
        self.no_output();self.assertEqual(self.original_bytes(),before)

    def test_source_replacement_after_planning_is_detected_before_copy(self):
        real_plan=bundle.plan_song_bundle
        path=self.library.directory/A/'performance.wav'
        def changed_plan(*args):
            plan=real_plan(*args)
            path.write_bytes(path.read_bytes()+b'changed')
            return plan
        with patch.object(bundle,'plan_song_bundle',side_effect=changed_plan):
            with self.assertRaisesRegex(ValueError,'changed during backup'):
                export_song_bundle(self.library,self.sketch,self.destination)
        self.no_output()

    def test_cancel_before_start_and_between_files_cleans_only_owned_temporary(self):
        cancel=Event();cancel.set()
        unrelated=self.base/'.mesi-song-other.saving';unrelated.write_text('Keep me')
        with self.assertRaises(BundleCancelled):export_song_bundle(self.library,self.sketch,self.destination,cancel)
        cancel.clear();real_copy=bundle._copy_source
        def cancelling_copy(*args):
            result=real_copy(*args);cancel.set();return result
        with patch.object(bundle,'_copy_source',side_effect=cancelling_copy):
            with self.assertRaises(BundleCancelled):export_song_bundle(self.library,self.sketch,self.destination,cancel)
        self.assertFalse(self.destination.exists())
        self.assertEqual(list(self.base.glob('.mesi-song-*.saving')),[unrelated])
        self.assertEqual(unrelated.read_text(),'Keep me')

    def test_manifest_limit_and_checksum_failure_never_publish(self):
        with patch.object(bundle,'MAX_MANIFEST',32):
            with self.assertRaisesRegex(ValueError,'manifest exceeds'):
                export_song_bundle(self.library,self.sketch,self.destination)
        self.no_output()
        verify=bundle._verify_written_archive
        def corrupt_then_verify(stream,*args):
            stream.seek(0);header=stream.read(30)
            name_size,extra_size=struct.unpack_from('<HH',header,26)
            stream.seek(30+name_size+extra_size+44)
            stream.write(b'\xff');stream.flush();stream.seek(0)
            return verify(stream,*args)
        with patch.object(bundle,'_verify_written_archive',side_effect=corrupt_then_verify):
            with self.assertRaisesRegex(ValueError,'could not be verified'):
                export_song_bundle(self.library,self.sketch,self.destination)
        self.no_output()

    def test_reparse_files_and_source_or_destination_ancestors_are_refused(self):
        real_lstat=Path.lstat
        targets=(self.library.directory/A/'sound.json',self.library.directory/A,self.base)
        for target in targets:
            def lstat(path,*args,**kwargs):
                info=real_lstat(path,*args,**kwargs)
                if path==target:return SimpleNamespace(st_mode=info.st_mode,st_file_attributes=0x400)
                return info
            with self.subTest(target=target),patch.object(Path,'lstat',lstat):
                with self.assertRaisesRegex(ValueError,'links|reparse'):
                    export_song_bundle(self.library,self.sketch,self.destination)
        self.no_output()

    def test_symbolic_links_are_not_followed_when_privileges_allow(self):
        path=self.library.directory/A/'sound.json';path.unlink()
        outside=self.base/'outside.json';outside.write_text('Unrelated data')
        try:path.symlink_to(outside)
        except OSError:self.skipTest('Windows symbolic-link privileges unavailable.')
        with self.assertRaisesRegex(ValueError,'links'):
            export_song_bundle(self.library,self.sketch,self.destination)
        self.assertEqual(outside.read_text(),'Unrelated data');self.no_output()


if __name__=='__main__':unittest.main()
