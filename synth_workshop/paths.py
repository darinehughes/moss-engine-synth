"""Relocatable assets and selected-only writable user data for MES.

Source runs keep their existing app/user_presets location. A portable release
uses a strict marker alongside app/ and stores presets beside that directory.
Nothing is created at import time, and no home/system fallback is selected.
"""
import json
from pathlib import Path
import tempfile


PORTABLE_MARKER = 'mes-portable.json'
PORTABLE_SCHEMA = {'kind': 'mes-portable', 'schema_version': 1}
MAX_MARKER_BYTES = 4096


def app_root():
    """Return the application/asset directory, independent of working directory."""
    return Path(__file__).resolve().parents[1]


def portable_root(application_root=None):
    """Read a valid parent marker for an app/ layout, without creating anything."""
    application = Path(application_root).resolve() if application_root is not None else app_root()
    if application.name.casefold() != 'app':
        return None
    release = application.parent
    marker = release / PORTABLE_MARKER
    try:
        size = marker.stat().st_size
    except FileNotFoundError:
        return None
    if size > MAX_MARKER_BYTES:
        raise ValueError(f'MES portable marker exceeds {MAX_MARKER_BYTES} bytes: {marker}')
    try:
        with marker.open('rb') as source:
            payload = source.read(MAX_MARKER_BYTES + 1)
        if len(payload) > MAX_MARKER_BYTES:
            raise ValueError(f'MES portable marker exceeds {MAX_MARKER_BYTES} bytes: {marker}')
        data = json.loads(payload.decode('utf-8-sig'))
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise ValueError(f'Invalid MES portable marker: {marker}') from error
    if (not isinstance(data, dict) or set(data) != set(PORTABLE_SCHEMA)
            or data.get('kind') != PORTABLE_SCHEMA['kind']
            or type(data.get('schema_version')) is not int or data['schema_version'] != 1):
        raise ValueError(f'Unsupported MES portable marker: {marker}')
    return release


def resolve_data_dir(data_dir=None, *, application_root=None, check_writable=True):
    """Resolve and optionally prepare exactly one writable preset directory.

    Explicit --data-dir takes priority over release detection. Headless checks
    pass check_writable=False to inspect paths without creating a directory or
    probe file. If a selected path is unwritable, report it instead of silently
    placing personal presets elsewhere.
    """
    if type(check_writable) is not bool:
        raise ValueError('check_writable must be a boolean.')
    if data_dir is not None:
        selected = Path(data_dir).resolve()
    else:
        application = Path(application_root).resolve() if application_root is not None else app_root()
        release = portable_root(application)
        selected = (release if release is not None else application) / 'user_presets'
    if check_writable:
        try:
            selected.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(prefix='.mes-write-', suffix='.tmp', dir=selected) as probe:
                probe.write(b'MES')
                probe.flush()
        except OSError as error:
            raise OSError(f'MES cannot write user data to {selected}. Extract or move MES to a writable '
                          'folder, or choose a writable folder with --data-dir.') from error
    return selected
