"""Path policy checks use only isolated temporary directories; no GUI/devices."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from synth_workshop import paths


class PathPolicyTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()

    def marker(self, release, data=None):
        release.mkdir(parents=True, exist_ok=True)
        marker = release / paths.PORTABLE_MARKER
        marker.write_text(json.dumps(paths.PORTABLE_SCHEMA if data is None else data), encoding='utf-8')
        return marker

    def test_app_root_keeps_existing_assets_location_without_creating_data(self):
        expected = Path(paths.__file__).resolve().parents[1]
        with patch.object(paths.tempfile, 'NamedTemporaryFile', side_effect=AssertionError('No write probe')):
            self.assertEqual(paths.app_root(), expected)
            self.assertTrue((paths.app_root()/'art').is_dir())

    def test_source_run_preserves_app_user_presets_and_existing_files(self):
        application = self.root/'Source MES'
        saved = application/'user_presets'/'my-preset.json'
        saved.parent.mkdir(parents=True)
        saved.write_text('{"existing": true}', encoding='utf-8')
        self.assertIsNone(paths.portable_root(application))
        self.assertEqual(paths.resolve_data_dir(application_root=application), saved.parent)
        self.assertEqual(saved.read_text(encoding='utf-8'), '{"existing": true}')
        self.assertEqual(list(saved.parent.iterdir()), [saved])

    def test_portable_data_lives_beside_app_and_probe_is_removed(self):
        release = self.root/'MES Portable'
        application = release/'app'
        application.mkdir(parents=True)
        self.marker(release)
        self.assertEqual(paths.portable_root(application), release)
        self.assertEqual(paths.resolve_data_dir(application_root=application), release/'user_presets')
        self.assertTrue((release/'user_presets').is_dir())
        self.assertEqual(list((release/'user_presets').iterdir()), [])
        self.assertFalse((application/'user_presets').exists())

    def test_explicit_directory_wins_even_when_portable_marker_is_invalid(self):
        release = self.root/'MES Portable'
        application = release/'app'
        application.mkdir(parents=True)
        self.marker(release, {'kind': 'other'})
        explicit = self.root/'chosen'/'presets'
        self.assertEqual(paths.resolve_data_dir(explicit, application_root=application), explicit)
        self.assertTrue(explicit.is_dir())
        self.assertFalse((release/'user_presets').exists())
        self.assertFalse((application/'user_presets').exists())

    def test_headless_inspection_creates_no_directory_or_probe(self):
        release = self.root/'Read-only release'
        self.marker(release)
        application = release/'app'
        before = tuple(release.iterdir())
        with patch.object(paths.tempfile, 'NamedTemporaryFile', side_effect=AssertionError('No write probe')):
            self.assertEqual(paths.resolve_data_dir(application_root=application, check_writable=False), release/'user_presets')
            explicit = self.root/'also absent'
            self.assertEqual(paths.resolve_data_dir(explicit, check_writable=False), explicit)
        self.assertEqual(tuple(release.iterdir()), before)
        self.assertFalse(application.exists())
        self.assertFalse(explicit.exists())

    def test_marker_detection_requires_app_layout_and_exact_schema(self):
        release = self.root/'release'
        self.marker(release)
        self.assertIsNone(paths.portable_root(release/'source'))
        application = release/'app'
        invalid = ({}, [], {'kind': 'other', 'schema_version': 1},
                   {'kind': 'mes-portable', 'schema_version': True},
                   {'kind': 'mes-portable', 'schema_version': 2},
                   {'kind': 'mes-portable', 'schema_version': 1, 'data_dir': 'elsewhere'})
        for data in invalid:
            with self.subTest(data=data):
                self.marker(release, data)
                with self.assertRaises(ValueError):
                    paths.resolve_data_dir(application_root=application)
                self.assertFalse((release/'user_presets').exists())
                self.assertFalse((application/'user_presets').exists())

    def test_malformed_oversized_and_unicode_markers_are_rejected_without_writes(self):
        release = self.root/'release'
        marker = self.marker(release)
        for payload in (b'{bad JSON', b'\xff\xfe', b' '*4097):
            with self.subTest(payload_length=len(payload)):
                marker.write_bytes(payload)
                with self.assertRaises(ValueError):
                    paths.portable_root(release/'app')
        self.assertFalse((release/'user_presets').exists())

    def test_unwritable_selected_path_errors_without_fallback(self):
        application = self.root/'source'
        selected = application/'user_presets'
        with patch.object(paths.tempfile, 'NamedTemporaryFile', side_effect=PermissionError('read-only')) as probe:
            with self.assertRaisesRegex(OSError, '--data-dir') as caught:
                paths.resolve_data_dir(application_root=application)
        self.assertIn(str(selected), str(caught.exception))
        self.assertEqual(probe.call_count, 1)
        self.assertEqual(Path(probe.call_args.kwargs['dir']), selected)
        self.assertEqual(list(selected.iterdir()), [])
        self.assertEqual(list(self.root.iterdir()), [application])

    def test_existing_file_cannot_be_used_as_directory(self):
        selected = self.root/'not-a-folder'
        selected.write_text('preserve', encoding='utf-8')
        with self.assertRaisesRegex(OSError, 'cannot write user data'):
            paths.resolve_data_dir(selected)
        self.assertEqual(selected.read_text(encoding='utf-8'), 'preserve')

    def test_relocation_and_environment_do_not_retain_owner_paths(self):
        release = self.root/'original'
        self.marker(release)
        application = release/'app'
        application.mkdir()
        moved = self.root/'friend copy'
        release.rename(moved)
        with patch.dict(os.environ, {'MES_PORTABLE_ROOT': str(self.root/'ignored environment path')}):
            self.assertEqual(paths.portable_root(moved/'app'), moved)
            selected = paths.resolve_data_dir(application_root=moved/'app', check_writable=False)
        self.assertEqual(selected, moved/'user_presets')
        self.assertFalse((self.root/'ignored environment path').exists())


if __name__ == '__main__':
    unittest.main()
