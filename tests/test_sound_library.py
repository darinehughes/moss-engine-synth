"""Complete-sound storage tests using temporary files only, with no UI/devices."""
from dataclasses import replace
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from synth_workshop import sound_library as library_module
from synth_workshop.effects import FXSettings
from synth_workshop.generative import GenerativeController, GenerativeSettings
from synth_workshop.midi_runtime import ArpSettings
from synth_workshop.pipeline import MAX_BYTES, Pipeline, load_pipeline, save_pipeline
from synth_workshop.presets import factory
from synth_workshop.sound_library import SoundLibrary


def complete_sound(name='Moss after midnight'):
    model = GenerativeController(GenerativeSettings(predictive=True), threaded=False)
    try:
        for index, note in enumerate((60, 62, 64, 65, 67, 69)):
            model.observe(note, 72, index * 12000)
        model.process_pending()
        return Pipeline(name,
            factory('pad').changed(attack_ms=2100, brightness=.83, output_db=-25),
            FXSettings(enabled=True, reverb=.42, decay_seconds=5.4, delay=.33,
                       delay_ms=412, feedback=.48, tone_hz=3400,
                       stereo_spread=.73, echo_pattern='orbit'),
            ArpSettings(enabled=True, bpm=117, direction='As played', octaves=3,
                        division='1/16', gate=.43, latch=True),
            GenerativeSettings(adaptive=True, predictive=True, seed=813, freeze_learning=True),
            model.export_model())
    finally:
        model.close()


class SoundLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.directory = self.root / 'user_presets' / 'sounds'
        self.library = SoundLibrary(self.directory)
        self.sound = complete_sound()

    def test_missing_library_read_does_not_create_directory(self):
        self.assertEqual(self.library.list(), ([], []))
        self.assertFalse(self.directory.exists())

    def test_complete_roundtrip_including_stereo_arp_and_learned_model(self):
        path = self.library.save(self.sound)
        self.assertEqual(path.parent, self.directory)
        self.assertEqual(load_pipeline(path), self.sound)
        self.assertEqual(self.library.list(), ([(path, self.sound)], []))
        self.assertGreater(len(self.sound.model['counts']), 0)
        self.assertEqual(list(self.directory.glob('.workshop-*')), [])

    def test_same_exact_name_updates_one_file_and_distinct_slug_collisions_survive(self):
        first = replace(self.sound, name='Moss / Bloom')
        second = replace(self.sound, name='Moss : Bloom')
        first_path = self.library.save(first)
        second_path = self.library.save(second)
        self.assertNotEqual(first_path, second_path)
        self.assertTrue(first_path.name.startswith('moss-bloom-'))
        self.assertTrue(second_path.name.startswith('moss-bloom-'))
        updated = replace(first, effects=replace(first.effects, echo_pattern='cascade', stereo_spread=.91))
        self.assertEqual(self.library.save(updated), first_path)
        self.assertEqual(len(list(self.directory.glob('*.json'))), 2)
        self.assertEqual(load_pipeline(first_path), updated)
        self.assertEqual(load_pipeline(second_path), second)

    def test_names_cannot_escape_directory_and_case_unicode_names_remain_distinct(self):
        names = ('../../outside', 'CON', '..', 'MOSS', 'moss', '\u82d4', '\u68ee')
        paths = [self.library.save(replace(self.sound, name=name)) for name in names]
        self.assertEqual(len(set(paths)), len(names))
        for path in paths:
            self.assertEqual(path.parent, self.directory)
            self.assertRegex(path.name, r'^[a-z0-9-]+-[a-f0-9]{32}\.json$')
            self.assertLessEqual(len(path.name), 70)
        self.assertFalse((self.root / 'outside').exists())

    def test_invalid_files_are_reported_while_valid_direct_json_loads(self):
        valid = self.library.save(self.sound)
        (self.directory / 'broken.json').write_text('{broken', encoding='utf-8')
        (self.directory / 'wrong.json').write_text('{}', encoding='utf-8')
        (self.directory / 'oversized.json').write_bytes(b' ' * (MAX_BYTES + 1))
        (self.directory / 'not-json.txt').write_text('{broken', encoding='utf-8')
        nested = self.directory / 'nested.json'
        nested.mkdir()
        save_pipeline(nested / 'hidden.json', self.sound)
        good, warnings = self.library.list()
        self.assertEqual(good, [(valid, self.sound)])
        self.assertEqual(len(warnings), 3)
        for name in ('broken.json', 'wrong.json', 'oversized.json'):
            self.assertTrue(any(warning.startswith(name + ':') for warning in warnings))

    def test_scan_is_bounded_and_results_sort_by_sound_name(self):
        for name in ('Zebra', 'algae', 'Bloom'):
            self.library.save(replace(self.sound, name=name))
        good, warnings = self.library.list()
        self.assertEqual([sound.name for _, sound in good], ['algae', 'Bloom', 'Zebra'])
        self.assertFalse(warnings)
        with patch.object(library_module, 'MAX_ENTRIES', 2):
            limited, warnings = self.library.list()
        self.assertEqual(len(limited), 2)
        self.assertEqual(len(warnings), 1)
        self.assertIn('stopped after 2 entries', warnings[0])

    def test_invalid_target_or_type_cannot_overwrite_existing_file(self):
        with self.assertRaises(ValueError):
            self.library.save({'name': 'Not a pipeline'})
        self.assertFalse(self.directory.exists())
        path = self.library.save(self.sound)
        original = path.read_bytes()
        with patch.object(library_module, 'save_pipeline', side_effect=OSError('write failed')):
            with self.assertRaises(OSError):
                self.library.save(replace(self.sound, effects=FXSettings()))
        self.assertEqual(path.read_bytes(), original)
        path.unlink()
        path.mkdir()
        with self.assertRaises(ValueError):
            self.library.save(self.sound)

    def test_directory_errors_become_list_warnings_without_fallback(self):
        self.root.joinpath('file').write_text('unchanged', encoding='utf-8')
        library = SoundLibrary(self.root / 'file' / 'sounds')
        good, warnings = library.list()
        self.assertFalse(good)
        self.assertEqual(len(warnings), 1)
        with self.assertRaises(ValueError):
            library.save(self.sound)
        with self.assertRaises(ValueError):
            SoundLibrary(self.root / 'child' / '..' / 'sounds')
        self.assertEqual(self.root.joinpath('file').read_text(), 'unchanged')

    def test_windows_reparse_files_are_rejected_without_following_them(self):
        expected = self.library.save(self.sound)
        original = expected.read_bytes()
        reparse = SimpleNamespace(st_mode=stat.S_IFREG, st_file_attributes=0x400)
        entry = Mock(name=expected.name)
        entry.name = expected.name
        entry.stat.return_value = reparse
        scanner = Mock()
        scanner.__enter__ = Mock(return_value=iter((entry,)))
        scanner.__exit__ = Mock(return_value=False)
        with patch.object(library_module.os, 'scandir', return_value=scanner), \
                patch.object(library_module, 'load_pipeline') as load:
            good, warnings = self.library.list()
        self.assertEqual(good, [])
        self.assertEqual(len(warnings), 1)
        entry.stat.assert_called_once_with(follow_symlinks=False)
        load.assert_not_called()
        real_lstat = Path.lstat
        with patch.object(Path, 'lstat', lambda path: reparse if path == expected else real_lstat(path)), \
                patch.object(library_module, 'save_pipeline') as save:
            with self.assertRaises(ValueError):
                self.library.save(self.sound)
        save.assert_not_called()
        self.assertEqual(expected.read_bytes(), original)

    def test_windows_reparse_directory_ancestor_blocks_reads_and_writes(self):
        self.directory.mkdir(parents=True)
        reparse = SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400)
        real_lstat = Path.lstat
        with patch.object(Path, 'lstat', lambda path: reparse if path == self.directory.parent else real_lstat(path)), \
                patch.object(library_module.os, 'scandir') as scan, \
                patch.object(library_module, 'save_pipeline') as save:
            good, warnings = self.library.list()
            with self.assertRaises(ValueError):
                self.library.save(self.sound)
        self.assertEqual(good, [])
        self.assertEqual(len(warnings), 1)
        scan.assert_not_called()
        save.assert_not_called()

    def _symlink(self, link, target, *, directory=False):
        try:
            link.symlink_to(target, target_is_directory=directory)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f'Symbolic links unavailable in this environment: {error}')

    def test_linked_file_is_not_loaded_or_overwritten(self):
        expected = self.library.save(self.sound)
        original = expected.read_bytes()
        expected.unlink()
        outside = self.root / 'outside.json'
        outside.write_bytes(original)
        self._symlink(expected, outside)
        good, warnings = self.library.list()
        self.assertEqual(good, [])
        self.assertEqual(len(warnings), 1)
        with self.assertRaises(ValueError):
            self.library.save(self.sound)
        self.assertEqual(outside.read_bytes(), original)

    def test_linked_directory_ancestor_is_not_followed(self):
        outside = self.root / 'outside'
        outside.mkdir()
        link = self.root / 'linked'
        self._symlink(link, outside, directory=True)
        library = SoundLibrary(link / 'sounds')
        good, warnings = library.list()
        self.assertEqual(good, [])
        self.assertEqual(len(warnings), 1)
        with self.assertRaises(ValueError):
            library.save(self.sound)
        self.assertEqual(list(outside.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
