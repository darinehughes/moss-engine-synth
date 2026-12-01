"""Assemble a private Windows x64 preview using only an installed Python runtime.

No downloads, installers, registry writes or device access. The destination must
be new or empty. A prebuilt MES launcher is supplied explicitly. Existing user
data and developer caches are never copied. Run with the same Python used by MES.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import shutil
import struct
import sys
import sysconfig

APP_ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_PARTS = {'.git', '__pycache__', '.pytest_cache', '.venv', 'venv',
                  'user_presets', 'build', 'dist', 'tests', 'test', 'benchmarks'}
APP_DIRECTORIES = ('synth_workshop', 'art', 'factory_presets', 'fx_presets',
                   'pipeline_presets', 'reference', 'examples')
STDLIB_EXCLUDED = {'site-packages', 'test', 'tests', '__pycache__', 'ensurepip',
                   'idlelib', 'turtledemo', '__phello__', 'venv', 'lib2to3'}
PACKAGES = {
    'numpy': ('numpy', 'numpy.libs'),
    'Pillow': ('PIL',),
    'soundfile': ('soundfile.py', '_soundfile.py', '_soundfile_data'),
    'cffi': ('cffi',),
    'pycparser': ('pycparser',),
}


def excluded(path, excluded_parts=EXCLUDED_PARTS):
    return (bool(set(path.parts) & excluded_parts) or path.suffix.lower() in ('.pyc', '.pyo', '.lnk', '.pdb')
            or path.name == '.env' or path.name.startswith('.env.'))


def copy_file(source, destination):
    if source.is_symlink():
        raise ValueError(f'Refusing a symbolic-link input: {source.name}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def copy_tree(source, destination, excluded_parts=EXCLUDED_PARTS):
    if not source.is_dir() or source.is_symlink():
        raise ValueError(f'Expected a regular directory: {source.name}')
    if destination.resolve().is_relative_to(source.resolve()):
        raise ValueError('A copy destination cannot be inside its source directory.')
    for directory, children, names in os.walk(source, followlinks=False):
        relative = Path(directory).relative_to(source)
        children[:] = [name for name in children if not excluded(relative / name, excluded_parts)]
        for name in children:
            if (Path(directory) / name).is_symlink():
                raise ValueError(f'Refusing a symbolic-link directory: {relative / name}')
        for name in names:
            item = relative / name
            if not excluded(item, excluded_parts):
                copy_file(source / item, destination / item)


def redact_source_paths(value):
    """Keep source filenames/hashes/rights, omitting private workstation paths."""
    if isinstance(value, dict):
        return {key: PureWindowsPath(item).name if key == 'source_path' and isinstance(item, str)
                else redact_source_paths(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact_source_paths(item) for item in value]
    return value


def sanitize_packaged_provenance(application):
    art_path = application / 'art/pantheon-branding-provenance.json'
    art = redact_source_paths(json.loads(art_path.read_text(encoding='utf-8')))
    art['distribution_note'] = 'Packaged copy retains source filenames, hashes and rights; private workstation directories are omitted.'
    art_path.write_text(json.dumps(art, indent=2) + '\n', encoding='utf-8')
    provenance_path = application / 'PROVENANCE.json'
    provenance = json.loads(provenance_path.read_text(encoding='utf-8'))
    for record in provenance['records']:
        if record.get('destination') == 'art/pantheon-branding-provenance.json':
            record['packaged_transform'] = 'Private source directories removed; source filename/hash/rights retained.'
            record['packaged_sha256'] = hashlib.sha256(art_path.read_bytes()).hexdigest()
    provenance_path.write_text(json.dumps(provenance, indent=2) + '\n', encoding='utf-8')


def copy_distribution_metadata(distribution, site, destination):
    metadata = importlib.metadata.distribution(distribution)
    # Locate its exact metadata from the distribution's declared installed files.
    record = next(item for item in metadata.files
                  if item.name == 'METADATA' and item.parent.name.endswith('.dist-info'))
    source = Path(metadata.locate_file(record)).parent
    if source.parent.resolve() != site.resolve():
        raise ValueError('All dependencies must belong to the selected Python runtime.')
    for file in source.rglob('*'):
        if file.is_file() and file.name not in ('RECORD', 'INSTALLER', 'REQUESTED', 'direct_url.json'):
            copy_file(file, destination / source.name / file.relative_to(source))
    return metadata.version


def assemble(destination, launcher):
    destination, launcher = Path(destination).resolve(), Path(launcher).resolve()
    runtime_source = Path(sys.base_prefix).resolve()
    site = Path(sysconfig.get_path('purelib')).resolve()
    if os.name != 'nt' or struct.calcsize('P') != 8 or platform.machine().lower() not in ('amd64', 'x86_64'):
        raise ValueError('This packager needs an installed Windows x64 Python runtime.')
    if sys.version_info[:2] != (3, 12):
        raise ValueError('The current portable recipe is validated for Python 3.12.')
    if destination == APP_ROOT or destination in APP_ROOT.parents or APP_ROOT in destination.parents:
        raise ValueError('Put the release outside the source application folder.')
    if destination.is_relative_to(runtime_source) or destination.is_relative_to(site):
        raise ValueError('Put the release outside the source Python runtime and dependency folders.')
    if destination.exists() and (not destination.is_dir() or any(destination.iterdir())):
        raise ValueError('Choose a new or empty destination; existing releases and user data are preserved.')
    if not launcher.is_file() or launcher.read_bytes()[:2] != b'MZ':
        raise ValueError('Supply the compiled Windows MES launcher executable.')
    destination.mkdir(parents=True, exist_ok=True)
    runtime, application = destination / 'runtime', destination / 'app'
    runtime.mkdir()
    application.mkdir()
    for name in ('python.exe', 'pythonw.exe', 'python3.dll', 'python312.dll',
                 'vcruntime140.dll', 'vcruntime140_1.dll', 'LICENSE.txt'):
        copy_file(runtime_source / name, runtime / name)
    # Networking/SQLite aren't used by MES. Exclude their extra DLLs and tests.
    omit_dlls = {'_ssl.pyd', '_hashlib.pyd', 'libssl-3.dll', 'libcrypto-3.dll',
                 '_sqlite3.pyd', 'sqlite3.dll', '_ctypes_test.pyd'}
    for file in (runtime_source / 'DLLs').iterdir():
        if file.is_file() and file.suffix in ('.dll', '.pyd') and file.name not in omit_dlls and not file.name.startswith('_test'):
            copy_file(file, runtime / 'DLLs' / file.name)
    copy_tree(runtime_source / 'Lib', runtime / 'Lib', STDLIB_EXCLUDED)
    for folder in ('tcl8', 'tcl8.6', 'tk8.6'):
        copy_tree(runtime_source / 'tcl' / folder, runtime / 'tcl' / folder,
                  {'__pycache__', 'demos', 'tests'})
    bundled_site = runtime / 'Lib/site-packages'
    versions = {}
    for distribution, items in PACKAGES.items():
        for name in items:
            source = site / name
            if source.is_dir():
                copy_tree(source, bundled_site / name)
            else:
                copy_file(source, bundled_site / name)
        versions[distribution] = copy_distribution_metadata(distribution, site, bundled_site)
    backends = list(site.glob('_cffi_backend.cp312-win_amd64.pyd'))
    if len(backends) != 1:
        raise ValueError('Expected exactly one installed x64 CPython 3.12 CFFI backend.')
    copy_file(backends[0], bundled_site / backends[0].name)
    # No import site: registry, user packages, .pth code and PYTHONPATH stay out.
    (runtime / 'python312._pth').write_text('.\nLib\nDLLs\nLib/site-packages\n../app\n', encoding='utf-8')
    for directory in APP_DIRECTORIES:
        copy_tree(APP_ROOT / directory, application / directory)
    for name in ('mes.py', 'PROVENANCE.json', 'LICENSE', 'LICENSING.md', 'PANTHEON-ASSETS.md'):
        copy_file(APP_ROOT / name, application / name)
    sanitize_packaged_provenance(application)
    copy_file(launcher, destination / 'Moss Engine Synth.exe')
    (destination / 'mes-portable.json').write_text(
        json.dumps({'kind': 'mes-portable', 'schema_version': 1}, indent=2) + '\n', encoding='utf-8')
    (destination / 'user_presets').mkdir()
    (destination / 'user_presets/README.txt').write_text(
        'Your saved instruments and MIDI preferences live here. Keep this folder when updating MES.\n'
        'Keep that! saves recent performances as WAV, MIDI and sound snapshots under takes/.\n'
        'Save Pipeline can also write a complete sound to any location you choose.\n', encoding='utf-8')
    from synth_workshop import __version__
    provenance = {'application': 'Moss Engine Synth', 'version': __version__,
                  'runtime_origin': 'Files copied from the existing local Windows x64 CPython installation; no downloads.',
                  'python_version': platform.python_version(), 'dependencies': versions,
                  'isolation': 'python312._pth without import site; launcher uses -I -B',
                  'personal_data_copied': False, 'installer': False, 'vst_plugin': False}
    (destination / 'BUNDLED-RUNTIME.json').write_text(json.dumps(provenance, indent=2) + '\n', encoding='utf-8')
    for name in ('LICENSE', 'LICENSING.md', 'PANTHEON-ASSETS.md'):
        copy_file(APP_ROOT / name, destination / name)
    copy_file(APP_ROOT / 'packaging/PORTABLE-START.txt', destination / 'START HERE.txt')
    copy_file(APP_ROOT / 'packaging/THIRD-PARTY-NOTICES.txt', destination / 'THIRD-PARTY-NOTICES.txt')
    manifest = {file.relative_to(destination).as_posix(): hashlib.sha256(file.read_bytes()).hexdigest()
                for file in sorted(destination.rglob('*')) if file.is_file()}
    (destination / 'FILES-SHA256.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return {'files': len(manifest) + 1, 'bytes': sum(file.stat().st_size for file in destination.rglob('*') if file.is_file()),
            **provenance}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--launcher', type=Path, required=True)
    arguments = parser.parse_args()
    # Explicit source path, independent of the caller's working directory.
    sys.path.insert(0, str(APP_ROOT))
    print(json.dumps(assemble(arguments.output, arguments.launcher), indent=2))
