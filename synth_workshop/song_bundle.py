"""Export-only portable song backups. No audio rendering, devices, or import.

All work belongs on a worker. Original files are copied verbatim from an exact
allowlist, once per referenced moment, and never changed. ZIP verification here
is only for the bounded archive just written by this module, not an importer for
untrusted archives. Optional source files are recovery data, not executable code.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import stat
import struct
import tempfile
import zipfile

from . import __version__
from .engine import SR
from .moments import MAX_SECONDS, MomentLibrary, SongSketch
from .song_projects import _song_data
from .sound_library import SoundLibrary, _linked


from .band_mix import STEMS
EXTRAS = {'ideas.json':16384, **{name+'.wav':20*1024*1024 for name in STEMS}}
FILE_LIMITS = {
    'performance.wav': 20 * 1024 * 1024,
    'performance.mid': 4 * 1024 * 1024,
    'sound.json': 128 * 1024,
    'performance.json': 16 * 1024 * 1024,
    'moment.json': 16 * 1024,
}
MAX_MANIFEST = 256 * 1024
MAX_GENERATED = 32 * 1024
MAX_WAV_CHUNKS = 1024
CHUNK_BYTES = 256 * 1024
FREE_SPACE_RESERVE = 64 * 1024 * 1024

RESTORE_README = r'''MESI SONG BACKUP

This ZIP contains one song arrangement and its full original kept recordings.
It is a data backup, not the MESI application. Keep the ZIP somewhere safe.
MESI does not have an in-app backup importer yet. You can restore this backup
with either method below; no JSON editing is needed.

RESTORE SAFELY INTO A NEW FOLDER
1. Close MESI. Leave your current user_presets folder and this ZIP untouched.
2. Extract this ZIP into a NEW, EMPTY folder, for example:
   C:\Music\MESI Restored Song
   That folder must contain README.txt, manifest.json and the takes folder
   directly. Do not extract over an existing music library or application.
3. Choose ONE of these methods:

   A. Use the extracted folder as a separate MESI data folder.
      From PowerShell, launch your installed portable app with:
      & 'C:\Path\To\Moss Engine Synth.exe' --data-dir 'C:\Music\MESI Restored Song'
      Replace both example paths with your actual locations. The data folder
      is the folder containing takes, NOT the takes folder itself.

   B. Use a new portable application copy.
      Download/extract MESI into a NEW application folder. Before its first
      launch, create user_presets beside Moss Engine Synth.exe if needed.
      Copy this backup's takes folder into that NEW user_presets folder.
      If user_presets already contains takes, stop and choose a fresh unused
      application folder instead. Never merge into or overwrite current data.
      Then open the new copy of Moss Engine Synth.exe normally.

4. Open Songs / Moments (Hearth Memory). Your arrangement loads as the working
   song. Press Play song when you want to hear it. Save as new song can also
   put the restored arrangement on that copy's named-song shelf.
5. Keep the old app/data and this ZIP until you have checked the restored song.

WHAT IS INCLUDED
- takes/song-sketch.json: the directly loadable arrangement, trims and repeats.
- takes/Keep-...: full original recordings, including material outside trims.
- MIDI, sound settings, capture reports and moment notes, when present.
- manifest.json: file lengths, SHA-256 checksums and missing-file warnings.

Audio framing and backup checksums are verified during export. Optional MIDI
and metadata are preserved exactly as found for recovery; they are not repaired
or rewritten. Sound settings describe Keep time, not a history of automation.
This backup does not include other songs, unrelated moments, global settings,
or the application itself. The original recording WAVs remain authoritative.
'''


class BundleCancelled(RuntimeError):
    pass


@dataclass(frozen=True)
class BundleFile:
    identifier: str
    name: str
    size: int
    signature: tuple

    @property
    def archive_name(self):
        return f'takes/{self.identifier}/{self.name}'


@dataclass(frozen=True)
class BundleMoment:
    identifier: str
    frames: int
    files: tuple


@dataclass(frozen=True)
class BundlePlan:
    sketch: SongSketch
    moments: tuple
    source_bytes: int
    archive_upper_bytes: int
    warnings: tuple


@dataclass(frozen=True)
class BundleResult:
    path: Path
    moments: int
    files: int
    bytes: int
    warnings: tuple


def _cancelled(cancel):
    if cancel is not None and cancel.is_set():
        raise BundleCancelled('Backup cancelled. Your original moments and song are unchanged.')


def _signature(info):
    # Python 3.12 Windows stat/fstat can disagree on whether ctime means birth
    # time or change time. File identity, size and mtime agree for both APIs.
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _regular_info(path):
    info = path.lstat()
    if _linked(info) or not stat.S_ISREG(info.st_mode):
        raise ValueError('Backup sources must be regular files, not links or directories: ' + path.name)
    return info


def _source_path(library, source):
    return library._folder(source.identifier) / source.name


def _unchanged(library, source, stream=None):
    path = _source_path(library, source)
    info = _regular_info(path)
    if _signature(info) != source.signature or (stream is not None and _signature(os.fstat(stream.fileno())) != source.signature):
        raise ValueError('A moment changed during backup. Refresh and try again: ' + source.identifier)


def _open_source(library, source):
    _unchanged(library, source)
    flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(_source_path(library, source), flags)
    stream = os.fdopen(fd, 'rb')
    try:
        _unchanged(library, source, stream)
    except BaseException:
        stream.close()
        raise
    return stream


def _read_exact(stream, size):
    payload = stream.read(size)
    if len(payload) != size:
        raise ValueError('A source WAV changed or was truncated while reading its headers.')
    return payload


def _wave_frames(library, source):
    """Validate exact PCM framing using bounded RIFF headers, never audio arrays."""
    with _open_source(library, source) as stream:
        header = stream.read(12)
        if len(header) != 12 or header[:4] != b'RIFF' or header[8:] != b'WAVE':
            raise ValueError('A source recording is not a PCM WAV: ' + source.identifier)
        end = struct.unpack_from('<I', header, 4)[0] + 8
        if end != source.size:
            raise ValueError('A source WAV is truncated or has unexpected trailing bytes: ' + source.identifier)
        position, fmt, data_size, chunks = 12, None, None, 0
        while position < end:
            chunks += 1
            if chunks > MAX_WAV_CHUNKS or position + 8 > end:
                raise ValueError('Invalid or excessive WAV chunks: ' + source.identifier)
            stream.seek(position)
            tag, size = struct.unpack('<4sI', _read_exact(stream, 8))
            following = position + 8 + size + size % 2
            if following > end:
                raise ValueError('A source WAV chunk is truncated: ' + source.identifier)
            if tag == b'fmt ':
                if fmt is not None or size not in (16, 18):
                    raise ValueError('Expected a standard PCM WAV format chunk.')
                payload = _read_exact(stream, size)
                fmt = struct.unpack('<HHIIHH', payload[:16])
                code, channels, rate, byte_rate, alignment, bits = fmt
                if (code != 1 or channels != 2 or rate != SR or bits not in (16, 24)
                        or alignment != 2 * (bits // 8) or byte_rate != SR * alignment
                        or (size == 18 and payload[16:] != b'\0\0')):
                    raise ValueError('Expected a 48 kHz stereo 16- or 24-bit PCM recording.')
            elif tag == b'data':
                if data_size is not None:
                    raise ValueError('A source WAV has more than one audio data chunk.')
                data_size = size
            position = following
        if fmt is None or data_size is None or data_size % fmt[4]:
            raise ValueError('A source WAV is missing audio or splits a PCM sample frame.')
        frames = data_size // fmt[4]
        if not 1 <= frames <= 60 * SR:
            raise ValueError('Each source recording must be between one frame and 60 seconds.')
        _unchanged(library, source, stream)
        return frames


def plan_song_bundle(library, sketch):
    """Read-only source inspection, including full recordings behind trimmed parts.

    Optional file bytes are preserved without interpreting them. Missing MIDI,
    sound settings or event reports are recorded in warnings; a missing display
    name sidecar is normal. Audio must be present and valid for every reference.
    """
    if not isinstance(library, MomentLibrary) or not isinstance(sketch, SongSketch):
        raise ValueError('Expected a moment library and a validated song arrangement.')
    if not sketch.clips:
        raise ValueError('Add a moment to this song before making a backup.')
    moments, warnings, total_bytes = [], [], 0
    for identifier in dict.fromkeys(sketch.moments):
        folder = library._folder(identifier)
        files = []
        for name, limit in {**FILE_LIMITS,**EXTRAS}.items():
            try:
                info = _regular_info(folder / name)
            except FileNotFoundError:
                if name == 'performance.wav':
                    raise ValueError('A recording is missing. Restore this moment before backing up: ' + identifier) from None
                if name != 'moment.json' and name not in EXTRAS:
                    warnings.append(identifier + ' has no ' + name + '; its audio is included.')
                continue
            if info.st_size > limit:
                raise ValueError('A source file exceeds the backup size limit: ' + identifier + '/' + name)
            files.append(BundleFile(identifier, name, info.st_size, _signature(info)))
            total_bytes += info.st_size
        frames = _wave_frames(library, files[0])
        moments.append(BundleMoment(identifier, frames, tuple(files)))
    frame_counts = {moment.identifier: moment.frames for moment in moments}
    if sum(clip.length(frame_counts[clip.identifier]) for clip in sketch.clips) > MAX_SECONDS * SR:
        raise ValueError('A song can be up to ten minutes long. Back up a shorter arrangement.')
    # Stored ZIP has no compression expansion. This generously bounds headers,
    # ZIP64 records and the small manifest without staging a second media copy.
    upper = total_bytes + MAX_MANIFEST + MAX_GENERATED + (3 + sum(len(moment.files) for moment in moments)) * 2048
    return BundlePlan(sketch, tuple(moments), total_bytes, upper, tuple(warnings))


def _destination(library, destination):
    if not isinstance(library, MomentLibrary):
        raise ValueError('Expected a moment library for the song backup.')
    path = Path(destination)
    if str(path).startswith(('\\\\?\\','\\\\.\\')):
        raise ValueError('Choose a normal folder path for the backup, not a Windows device path.')
    if '..' in path.parts:
        raise ValueError('Backup destinations cannot contain parent traversal.')
    path = path.absolute()
    for part in path.parts:
        if part==path.anchor:continue
        if (part.rstrip(' .')!=part or PureWindowsPath(part).is_reserved()
                or any(ord(c)<32 or c in '<>:"|?*' for c in part)):
            raise ValueError('Choose a normal Windows filename without reserved names, alternate streams, or trailing spaces/periods.')
    if path.suffix.lower() != '.zip':
        raise ValueError('Choose a .zip filename for the song backup.')
    if not SoundLibrary(path.parent)._directory_ready():
        raise ValueError('Choose an existing folder for the backup.')
    library.guard._directory_ready()
    # Windows aliases (including short names) can differ lexically while naming
    # the same directory. Compare real existing parents, after refusing links.
    parent=path.parent.resolve(strict=True)
    source_root=library.directory.resolve(strict=True)
    if parent.is_relative_to(source_root):
        raise ValueError('Save the backup outside the moments folder to protect its recordings.')
    path=parent/path.name
    try:
        path.lstat()
    except FileNotFoundError:
        return path
    raise FileExistsError('That backup filename already exists. Choose a new filename; existing backups are never replaced.')


def _zip_info(name, size):
    # Generated names and normalized attributes do not inherit local paths,
    # link attributes or filesystem timestamps from the source machine.
    info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_STORED
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | 0o600) << 16
    info.file_size = size
    return info


def _copy_source(library, source, archive, cancel):
    digest = hashlib.sha256()
    with _open_source(library, source) as incoming, archive.open(_zip_info(source.archive_name, source.size), 'w') as outgoing:
        remaining = source.size
        while remaining:
            _cancelled(cancel)
            block = incoming.read(min(CHUNK_BYTES, remaining))
            if not block:
                raise ValueError('A moment was truncated during backup: ' + source.identifier)
            digest.update(block)
            outgoing.write(block)
            remaining -= len(block)
        if incoming.read(1):
            raise ValueError('A moment grew during backup: ' + source.identifier)
        _unchanged(library, source, incoming)
    return dict(name=source.name, bytes=source.size, sha256=digest.hexdigest())


def _verify_written_archive(stream, manifest, payload, cancel):
    """Verify our own bounded output; never use this as an untrusted ZIP reader."""
    expected = {'takes/' + moment['id'] + '/' + item['name']: item
                for moment in manifest['moments'] for item in moment['files']}
    expected.update({item['name']:item for item in manifest['generated_files']})
    with zipfile.ZipFile(stream, 'r') as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if len(names) != len(expected) + 1 or set(names) != set(expected) | {'manifest.json'}:
            raise ValueError('The completed backup has unexpected or missing files.')
        for entry in entries:
            _cancelled(cancel)
            if entry.compress_type != zipfile.ZIP_STORED:
                raise ValueError('The completed backup has an unexpected compression format.')
            if entry.filename == 'manifest.json':
                if entry.file_size != len(payload) or archive.read(entry) != payload:
                    raise ValueError('The completed backup manifest did not verify.')
                continue
            item = expected[entry.filename]
            if entry.file_size != item['bytes']:
                raise ValueError('A backup file has an unexpected length.')
            digest = hashlib.sha256()
            with archive.open(entry) as incoming:
                while block := incoming.read(CHUNK_BYTES):
                    _cancelled(cancel)
                    digest.update(block)
            if digest.hexdigest() != item['sha256']:
                raise ValueError('A backup file did not pass its checksum check.')


def export_song_bundle(library, sketch, destination, cancel=None):
    """Create and verify a new ZIP; never replace an existing destination.

    cancel may be a threading.Event. Accepted metadata edits are unaffected by
    cancellation. Only this operation's owned temporary archive is removed.
    """
    _cancelled(cancel)
    path = _destination(library, destination)
    plan = plan_song_bundle(library, sketch)
    _cancelled(cancel)
    if shutil.disk_usage(path.parent).free < plan.archive_upper_bytes + FREE_SPACE_RESERVE:
        raise OSError('There is not enough free space for this backup. Choose another drive or free some space.')
    fd, temporary = tempfile.mkstemp(prefix='.mesi-song-', suffix='.saving', dir=path.parent)
    try:
        with os.fdopen(fd, 'w+b') as stream:
            with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
                moments = []
                for moment in plan.moments:
                    files = []
                    for source in moment.files:
                        _cancelled(cancel)
                        files.append(_copy_source(library, source, archive, cancel))
                    moments.append(dict(id=moment.identifier, frames=moment.frames, files=files))
                generated = {
                    'takes/song-sketch.json': (json.dumps(_song_data(plan.sketch), ensure_ascii=False, allow_nan=False, indent=2) + '\n').encode('utf-8'),
                    'README.txt': RESTORE_README.encode('utf-8'),
                }
                if any(len(value)>16384 for value in generated.values()) or sum(map(len,generated.values()))>MAX_GENERATED:
                    raise ValueError('The backup restore instructions or song sketch exceed their size limit.')
                generated_files=[]
                for name,content in generated.items():
                    _cancelled(cancel)
                    archive.writestr(_zip_info(name,len(content)),content)
                    generated_files.append(dict(name=name,bytes=len(content),sha256=hashlib.sha256(content).hexdigest()))
                manifest = dict(kind='mesi-song-bundle', version=1, app_version=__version__,
                                created_utc=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
                                sample_rate=SR, song=_song_data(plan.sketch), moments=moments,generated_files=generated_files,
                                warnings=list(plan.warnings),
                                note='Full original moments are included. Optional MIDI and metadata are preserved verbatim for recovery. This format currently supports export only.')
                payload = (json.dumps(manifest, ensure_ascii=False, allow_nan=False, indent=2) + '\n').encode('utf-8')
                if len(payload) > MAX_MANIFEST:
                    raise ValueError('The song backup manifest exceeds its size limit.')
                archive.writestr(_zip_info('manifest.json', len(payload)), payload)
            stream.flush()
            os.fsync(stream.fileno())
            size = os.fstat(stream.fileno()).st_size
            if size > plan.archive_upper_bytes:
                raise ValueError('The completed backup exceeded its planned size.')
            stream.seek(0)
            try:
                _verify_written_archive(stream, manifest, payload, cancel)
            except (zipfile.BadZipFile, EOFError, struct.error) as error:
                raise ValueError('The completed backup could not be verified; no backup was published.') from error
        _cancelled(cancel)
        _destination(library, path)
        try:
            if os.name == 'nt':
                os.rename(temporary, path)
            else:
                os.link(temporary, path)
        except FileExistsError:
            raise FileExistsError('That backup filename now exists. Choose a new filename; it was not replaced.') from None
        return BundleResult(path, len(plan.moments), sum(len(moment.files) for moment in plan.moments)+len(generated), size, plan.warnings)
    finally:
        Path(temporary).unlink(missing_ok=True)
