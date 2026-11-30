"""Private-data exclusions and safe staging; no compiler or runtime launches."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
import sys


APP_ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('mes_portable_builder', APP_ROOT / 'packaging/build_portable.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class PortableBuildPolicyTests(unittest.TestCase):
    def test_packaged_source_names_keep_hashes_without_mutating_original_provenance(self):
        original = {'original': {'source_path': r'C:\Users\private-owner\Downloads\owned-art.png',
                                  'sha256': 'unchanged'}, 'rights': 'owner-created'}
        packaged = builder.redact_source_paths(original)
        self.assertEqual(packaged['original']['source_path'], 'owned-art.png')
        self.assertEqual(packaged['original']['sha256'], 'unchanged')
        self.assertEqual(packaged['rights'], original['rights'])
        self.assertIn('private-owner', original['original']['source_path'])
        self.assertEqual(builder.redact_source_paths({'source_path': 'C:/Users/name/Downloads/art.png'})['source_path'], 'art.png')

    def test_runtime_or_descendant_cannot_be_used_as_release(self):
        for target in (Path(sys.base_prefix), Path(sys.base_prefix) / 'Lib/new-release'):
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, 'outside the source Python'):
                builder.assemble(target, 'not-used.exe')

    def test_copy_tree_rejects_its_own_descendant(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            with self.assertRaisesRegex(ValueError, 'inside its source'):
                builder.copy_tree(source, source / 'nested')
            self.assertFalse((source / 'nested').exists())

    def test_copy_omits_private_data_and_caches_but_keeps_assets_and_licenses(self):
        with tempfile.TemporaryDirectory() as directory:
            source, target = Path(directory) / 'source', Path(directory) / 'target'
            source.mkdir()
            excluded = ('user_presets/midi/devices.json', '.git/config', '.env', '.env.local',
                        '__pycache__/cache.pyc', 'test/example.py', 'Moss Engine Synth.lnk', 'debug.pdb')
            retained = ('module.py', 'assets/icon.ico', 'licenses/LICENSE.txt', 'native.pyd')
            for name in excluded + retained:
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'fixture')
            builder.copy_tree(source, target)
            self.assertEqual({file.relative_to(target).as_posix() for file in target.rglob('*') if file.is_file()},
                             set(retained))

    def test_application_allowlist_excludes_owner_and_developer_directories(self):
        self.assertIn('art', builder.APP_DIRECTORIES)
        self.assertIn('pipeline_presets', builder.APP_DIRECTORIES)
        self.assertFalse(set(builder.APP_DIRECTORIES) & {'user_presets', '.git', 'tests', 'native', 'packaging'})

    def test_nonempty_destination_is_rejected_without_modification(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / 'release'
            destination.mkdir()
            personal = destination / 'keep-my-patch.json'
            personal.write_bytes(b'personal data')
            with self.assertRaisesRegex(ValueError, 'new or empty'):
                builder.assemble(destination, Path(directory) / 'not-used.exe')
            self.assertEqual(personal.read_bytes(), b'personal data')
            self.assertEqual(list(destination.iterdir()), [personal])

    def test_source_or_descendant_cannot_be_used_as_release(self):
        for target in (APP_ROOT, APP_ROOT.parent, APP_ROOT / 'build/not-allowed'):
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, 'outside the source'):
                builder.assemble(target, 'not-used.exe')


if __name__ == '__main__':
    unittest.main()
