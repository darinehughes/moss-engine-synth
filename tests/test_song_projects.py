"""Temporary-directory arrangement persistence checks; no windows or devices."""
from dataclasses import FrozenInstanceError, replace
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from synth_workshop.engine import SR
from synth_workshop.moments import SongSketch, TimelineClip
from synth_workshop.song_projects import SongProjects, IDENTIFIER, MAX_BYTES


A = 'Keep-20261201-010203-1234abcd'
B = 'Keep-20261201-010204-5678abcd'
STAMP_A = '2026-12-01T05:00:00.000001Z'
STAMP_B = '2026-12-01T05:01:00.000002Z'


class SongProjectsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.store = SongProjects(self.base / 'songs')
        self.sketch = SongSketch('Moonlit / Verse: 🌿', clips=(
            TimelineClip(A, 17, 64001, 3), TimelineClip(B, 480, None, 2),
            TimelineClip(A, 0, 24000, 1)), bpm=117.5, snap=True)

    def path(self, project):
        return self.store.directory / (project.identifier + '.json')

    def raw(self, project):
        return json.loads(self.path(project).read_text(encoding='utf-8'))

    def rewrite(self, project, data):
        self.path(project).write_text(json.dumps(data), encoding='utf-8')

    def test_empty_reads_never_create_directory(self):
        self.assertEqual(self.store.list(), ([], []))
        with self.assertRaisesRegex(ValueError, 'missing'):
            self.store.load('Song-' + 'a' * 32)
        self.assertFalse(self.store.directory.exists())

    def test_roundtrip_preserves_all_v2_fields_and_missing_sources(self):
        project = self.store.save(self.sketch)
        self.assertRegex(project.identifier, IDENTIFIER)
        self.assertEqual(project.name, self.sketch.name)
        self.assertEqual(self.store.load(project.identifier), project)
        self.assertEqual(self.store.list(), ([project], []))
        song = self.raw(project)['song']
        self.assertEqual(set(song), {'version', 'name', 'clips', 'bpm', 'snap'})
        self.assertEqual(song['version'], 2)
        self.assertEqual(song['clips'][1], dict(moment=B, start=480, end=None, repeats=2))
        self.assertEqual(project.sketch, self.sketch)
        self.assertEqual(list(self.base.iterdir()), [self.store.directory])
        self.assertEqual(list(self.store.directory.iterdir()), [self.path(project)])
        with self.assertRaises(FrozenInstanceError):
            project.identifier = 'changed'

    def test_same_name_is_distinct_and_explicit_update_keeps_identity_and_creation(self):
        with patch('synth_workshop.song_projects._now', return_value=STAMP_A):
            first = self.store.save(self.sketch)
            second = self.store.save(self.sketch)
        self.assertNotEqual(first.identifier, second.identifier)
        second_bytes = self.path(second).read_bytes()
        changed = replace(self.sketch, name='Chorus', bpm=80, snap=False)
        with patch('synth_workshop.song_projects._now', return_value=STAMP_B):
            updated = self.store.save(changed, identifier=first.identifier)
        self.assertEqual(updated.identifier, first.identifier)
        self.assertEqual(updated.created_utc, STAMP_A)
        self.assertEqual(updated.updated_utc, STAMP_B)
        self.assertEqual(updated.sketch, changed)
        self.assertEqual(self.path(second).read_bytes(), second_bytes)
        self.assertEqual(self.store.list()[0][0], updated)

    def test_rename_and_duplicate_preserve_parts_original_and_long_names(self):
        first = self.store.save(replace(self.sketch, name='x' * 80))
        before = self.path(first).read_bytes()
        copied = self.store.duplicate(first.identifier)
        self.assertEqual(copied.name, 'x' * 73 + ' (copy)')
        self.assertNotEqual(copied.identifier, first.identifier)
        self.assertEqual(copied.sketch.clips, first.sketch.clips)
        self.assertEqual(self.path(first).read_bytes(), before)
        renamed = self.store.rename(copied.identifier, '  First chorus  ')
        self.assertEqual(renamed.identifier, copied.identifier)
        self.assertEqual(renamed.name, 'First chorus')
        self.assertEqual(renamed.sketch.clips, copied.sketch.clips)
        self.assertEqual(self.path(first).read_bytes(), before)
        named_copy = self.store.duplicate(first.identifier, 'Another verse')
        self.assertEqual(named_copy.name, 'Another verse')

    def test_missing_update_and_invalid_ids_do_not_create_files(self):
        ids = ('../outside', 'Song-' + 'a' * 32 + '.json', '.', 5,
               str(self.base / 'outside.json'), 'Song-' + 'A' * 32)
        for identifier in ids:
            with self.subTest(identifier=identifier):
                for method in (self.store.load, self.store.duplicate):
                    with self.assertRaises(ValueError):
                        method(identifier)
                with self.assertRaises(ValueError):
                    self.store.save(self.sketch, identifier)
        with self.assertRaisesRegex(ValueError, 'missing'):
            self.store.save(self.sketch, 'Song-' + 'a' * 32)
        with self.assertRaises(ValueError):
            SongProjects(self.base / '..' / 'outside')
        self.assertFalse(self.store.directory.exists())

    def test_invalid_display_names_do_not_modify_existing_project(self):
        project = self.store.save(self.sketch)
        before = self.path(project).read_bytes()
        for name in ('', ' ', 'x' * 81, 'bad\nname', 42):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    self.store.rename(project.identifier, name)
                with self.assertRaises(ValueError):
                    self.store.duplicate(project.identifier, name)
        self.assertEqual(self.path(project).read_bytes(), before)
        self.assertEqual(len(list(self.store.directory.iterdir())), 1)

    def test_creation_collision_never_overwrites_existing_file(self):
        first = self.store.save(self.sketch)
        before = self.path(first).read_bytes()
        with patch('synth_workshop.song_projects.uuid4', side_effect=[
                SimpleNamespace(hex=first.identifier[5:]), SimpleNamespace(hex='b' * 32)]):
            second = self.store.save(replace(self.sketch, name='New song'))
        self.assertEqual(second.identifier, 'Song-' + 'b' * 32)
        self.assertEqual(self.path(first).read_bytes(), before)
        with patch('synth_workshop.song_projects.uuid4', return_value=SimpleNamespace(hex=first.identifier[5:])):
            with self.assertRaisesRegex(ValueError, 'unique'):
                self.store.save(self.sketch)
        self.assertEqual(self.path(first).read_bytes(), before)
        self.assertFalse(list(self.store.directory.glob('*.saving')))

    def test_failed_update_preserves_old_complete_file_and_cleans_temp(self):
        project = self.store.save(self.sketch)
        before = self.path(project).read_bytes()
        with patch('synth_workshop.song_projects.os.replace', side_effect=OSError('test failure')):
            with self.assertRaisesRegex(OSError, 'test failure'):
                self.store.rename(project.identifier, 'Changed')
        self.assertEqual(self.path(project).read_bytes(), before)
        self.assertEqual(list(self.store.directory.iterdir()), [self.path(project)])

    def test_failed_create_never_exposes_partial_metadata(self):
        operation = 'os.rename' if os.name == 'nt' else 'os.link'
        with patch('synth_workshop.song_projects.' + operation, side_effect=OSError('test failure')):
            with self.assertRaises(OSError):
                self.store.save(self.sketch)
        self.assertEqual(list(self.store.directory.iterdir()), [])

    def test_atomic_publication_refuses_a_collision_after_temporary_write(self):
        operation = 'rename' if os.name == 'nt' else 'link'
        real_publish = getattr(os, operation)
        collision = self.store.directory / ('Song-' + 'a' * 32 + '.json')
        def publish(source, target):
            if Path(target) == collision:
                collision.write_bytes(b'Other complete project')
            real_publish(source, target)
        with patch('synth_workshop.song_projects.uuid4', side_effect=[
                SimpleNamespace(hex='a' * 32), SimpleNamespace(hex='b' * 32)]), \
                patch('synth_workshop.song_projects.os.' + operation, side_effect=publish):
            project = self.store.save(self.sketch)
        self.assertEqual(project.identifier, 'Song-' + 'b' * 32)
        self.assertEqual(collision.read_bytes(), b'Other complete project')
        self.assertEqual(self.store.load(project.identifier), project)

    def test_bad_records_warn_without_hiding_valid_projects(self):
        good = self.store.save(self.sketch)
        corrupt = self.store.save(self.sketch)
        self.path(corrupt).write_bytes(b'{broken')
        (self.store.directory / 'Song-invalid.json').write_text('{}')
        (self.store.directory / 'unrelated.json').write_text('{}')
        (self.store.directory / '.unfinished.saving').write_text('{}')
        rows, warnings = self.store.list()
        self.assertEqual(rows, [good])
        self.assertEqual(len(warnings), 2)
        self.assertTrue(any(corrupt.identifier in warning for warning in warnings))
        with self.assertRaises(ValueError):
            self.store.save(self.sketch, corrupt.identifier)
        self.assertEqual(self.path(corrupt).read_bytes(), b'{broken')

    def test_strict_schema_validates_version_dates_ids_parts_and_numbers(self):
        project = self.store.save(self.sketch)
        original = self.raw(project)
        cases = [
            lambda d: d.update(version=True),
            lambda d: d.update(kind='other'),
            lambda d: d.update(extra='unknown'),
            lambda d: d.update(id='Song-' + 'f' * 32),
            lambda d: d.update(created_utc='yesterday'),
            lambda d: d.update(updated_utc='2026-02-30T05:00:00.000000Z'),
            lambda d: d['song'].update(version=1),
            lambda d: d['song'].update(version=True),
            lambda d: d['song'].update(snap=1),
            lambda d: d['song'].update(bpm=float('nan')),
            lambda d: d['song'].update(clips=d['song']['clips'] * 11),
            lambda d: d['song']['clips'][0].update(repeats=17),
            lambda d: d['song']['clips'][0].update(start=True),
            lambda d: d['song']['clips'][0].update(end=0),
            lambda d: d['song']['clips'][0].update(moment='../recording'),
            lambda d: d['song']['clips'][0].update(extra=1),
        ]
        for change in cases:
            with self.subTest(change=change):
                data = json.loads(json.dumps(original))
                change(data)
                self.rewrite(project, data)
                with self.assertRaises(ValueError):
                    self.store.load(project.identifier)
        for payload in (b' ' * (MAX_BYTES + 1), b'\xff', b'[' * 2000,
                        b'{"kind":"first","kind":"second"}'):
            self.path(project).write_bytes(payload)
            with self.assertRaises(ValueError):
                self.store.load(project.identifier)

    def test_ten_minute_limit_uses_trims_repeats_and_optional_catalog_lengths(self):
        exact = SongSketch('Ten minutes', clips=(TimelineClip(A, 0, 60 * SR, 10),))
        self.assertEqual(self.store.save(exact).sketch, exact)
        too_long = replace(exact, moments=(), clips=(TimelineClip(A, 0, 60 * SR, 11),))
        with self.assertRaisesRegex(ValueError, 'ten minutes'):
            self.store.save(too_long)
        full = SongSketch('Restore later', clips=(TimelineClip(A, repeats=11),))
        # With no source catalog, retain the references for recovery.
        self.assertEqual(self.store.save(full).sketch, full)
        with self.assertRaisesRegex(ValueError, 'ten minutes'):
            self.store.save(full, frame_counts={A: 60 * SR})
        self.assertEqual(self.store.save(full, frame_counts={A: 20 * SR}).sketch, full)
        with self.assertRaisesRegex(ValueError, 'beyond'):
            self.store.save(self.sketch, frame_counts={A: 64000})
        for counts in ([300], {A: True}, {A: 0}, {A: 60 * SR + 1}, {A: 3.5}):
            with self.assertRaises(ValueError):
                self.store.save(full, frame_counts=counts)

    def test_original_moments_and_working_sketch_are_never_changed_or_copied(self):
        takes = self.base / 'takes'
        take = takes / A
        take.mkdir(parents=True)
        originals = {
            take / 'performance.wav': b'original WAV',
            take / 'performance.mid': b'original MIDI',
            take / 'sound.json': b'original sound',
            takes / 'song-sketch.json': b'original working song',
        }
        for path, payload in originals.items():
            path.write_bytes(payload)
        project = self.store.save(self.sketch)
        self.store.rename(project.identifier, 'New display name')
        self.store.duplicate(project.identifier)
        for path, payload in originals.items():
            self.assertEqual(path.read_bytes(), payload)
        self.assertEqual(len(list(self.store.directory.iterdir())), 2)
        self.assertTrue(all(p.suffix == '.json' for p in self.store.directory.iterdir()))

    def test_scan_is_bounded(self):
        for _ in range(3):
            self.store.save(self.sketch)
        with patch('synth_workshop.song_projects.MAX_ENTRIES', 2):
            projects, warnings = self.store.list()
        self.assertEqual(len(projects), 2)
        self.assertEqual(len(warnings), 1)
        self.assertIn('stopped after 2', warnings[0])

    def test_full_shelf_rejects_new_copies_but_allows_explicit_updates(self):
        with patch('synth_workshop.song_projects.MAX_ENTRIES',2):
            first=self.store.save(self.sketch)
            second=self.store.save(self.sketch)
            before={path:path.read_bytes() for path in self.store.directory.iterdir()}
            with self.assertRaisesRegex(ValueError,'2-file limit'):
                self.store.save(replace(self.sketch,name='No hidden third song'))
            with self.assertRaisesRegex(ValueError,'2-file limit'):
                self.store.duplicate(first.identifier)
            self.assertEqual({path:path.read_bytes() for path in self.store.directory.iterdir()},before)
            updated=self.store.rename(first.identifier,'Updated while full')
            projects,warnings=self.store.list()
            self.assertFalse(warnings);self.assertEqual(len(projects),2)
            self.assertIn(updated,projects);self.assertIn(second,projects)

    def test_unrelated_files_count_toward_shelf_capacity(self):
        self.store.directory.mkdir()
        (self.store.directory/'unrelated.txt').write_text('Keep me')
        with patch('synth_workshop.song_projects.MAX_ENTRIES',1):
            with self.assertRaisesRegex(ValueError,'1-file limit'):
                self.store.save(self.sketch)
        self.assertEqual([path.name for path in self.store.directory.iterdir()],['unrelated.txt'])

    def test_regular_directory_target_is_never_loaded_or_overwritten(self):
        self.store.directory.mkdir()
        identifier = 'Song-' + 'a' * 32
        target = self.store.directory / (identifier + '.json')
        target.mkdir()
        for action in (lambda: self.store.load(identifier),
                       lambda: self.store.save(self.sketch, identifier)):
            with self.assertRaisesRegex(ValueError, 'regular'):
                action()
        self.assertTrue(target.is_dir())
        self.assertEqual(len(self.store.list()[1]), 1)

    def test_windows_reparse_attributes_reject_files_and_ancestors_without_link_privileges(self):
        project = self.store.save(self.sketch)
        target = self.path(project)
        original = target.read_bytes()
        real_lstat = Path.lstat
        marked = target
        def reparse_lstat(path, *args, **kwargs):
            result = real_lstat(path, *args, **kwargs)
            if path == marked:
                return SimpleNamespace(st_mode=result.st_mode, st_file_attributes=0x400)
            return result
        with patch.object(Path, 'lstat', reparse_lstat):
            with self.assertRaisesRegex(ValueError, 'links'):
                self.store.load(project.identifier)
            with self.assertRaisesRegex(ValueError, 'links'):
                self.store.save(self.sketch, project.identifier)
            self.assertEqual(len(self.store.list()[1]), 1)
            marked = self.base
            with self.assertRaisesRegex(ValueError, 'reparse'):
                self.store.save(self.sketch)
            self.assertEqual(len(self.store.list()[1]), 1)
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(list(self.store.directory.iterdir()), [target])

    def test_symbolic_link_project_and_directory_are_refused(self):
        outside = self.base / 'outside.json'
        outside.write_text('original')
        self.store.directory.mkdir()
        identifier = 'Song-' + 'a' * 32
        target = self.store.directory / (identifier + '.json')
        try:
            target.symlink_to(outside)
        except OSError:
            self.skipTest('Creating symbolic links requires unavailable Windows privileges.')
        with self.assertRaisesRegex(ValueError, 'links'):
            self.store.load(identifier)
        with self.assertRaisesRegex(ValueError, 'links'):
            self.store.save(self.sketch, identifier)
        self.assertEqual(outside.read_text(), 'original')
        self.assertEqual(len(self.store.list()[1]), 1)
        alias = self.base / 'linked-folder'
        alias.symlink_to(self.store.directory, target_is_directory=True)
        linked_store = SongProjects(alias / 'child')
        with self.assertRaisesRegex(ValueError, 'links|reparse'):
            linked_store.save(self.sketch)
        self.assertFalse((self.store.directory / 'child').exists())


if __name__ == '__main__':
    unittest.main()
