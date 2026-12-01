"""Named, non-destructive arrangements of existing Keep That! moments.

Projects contain the existing SongSketch v2 data, never audio or MIDI copies.
This worker-side store does not alter the current working song or the moment
catalog. Missing source references are retained so a recording can be restored.
"""
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import json
import os
import re
import stat
import tempfile
from uuid import uuid4

from .engine import SR
from .moments import MAX_CLIPS, MAX_SECONDS, SongSketch, TimelineClip
from .sound_library import SoundLibrary, _linked


MAX_ENTRIES = 1024
MAX_BYTES = 16384
IDENTIFIER = re.compile(r'Song-[a-f0-9]{32}\Z')
TIMESTAMP = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z\Z')


def _identifier(value):
    if type(value) is not str or IDENTIFIER.fullmatch(value) is None:
        raise ValueError('Invalid song project identifier.')
    return value


def _timestamp(value):
    if type(value) is not str or TIMESTAMP.fullmatch(value) is None:
        raise ValueError('Invalid song project date.')
    try:
        datetime.strptime(value, '%Y-%m-%dT%H:%M:%S.%fZ')
    except ValueError:
        raise ValueError('Invalid song project date.') from None
    return value


def _now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')


@dataclass(frozen=True)
class SongProject:
    identifier: str
    sketch: SongSketch
    created_utc: str
    updated_utc: str

    def __post_init__(self):
        _identifier(self.identifier)
        _timestamp(self.created_utc)
        _timestamp(self.updated_utc)
        if not isinstance(self.sketch, SongSketch):
            raise ValueError('Expected a validated song sketch.')

    @property
    def name(self):
        return self.sketch.name


def _duration(sketch, frame_counts=None):
    """Check known lengths without opening, requiring, or changing source files.

    Unknown full-length parts count as at least one frame per repeat. Their
    actual lengths and all recording bounds are checked by MomentLibrary at
    playback/export. Pass catalog frame_counts to check full lengths on save.
    """
    if frame_counts is not None and not isinstance(frame_counts, Mapping):
        raise ValueError('Moment lengths must be a mapping of identifiers to sample frames.')
    frames = 0
    for clip in sketch.clips:
        available = None if frame_counts is None else frame_counts.get(clip.identifier)
        if available is not None:
            if type(available) is not int or not 1 <= available <= 60 * SR:
                raise ValueError('Moment lengths must be whole sample frames within 60 seconds.')
            frames += clip.length(available)
        else:
            frames += (1 if clip.end is None else clip.end - clip.start) * clip.repeats
        if frames > MAX_SECONDS * SR:
            raise ValueError('A song can be up to ten minutes long.')


def _song_data(sketch):
    return dict(version=2, name=sketch.name,
                clips=[dict(moment=c.identifier, start=c.start, end=c.end, repeats=c.repeats)
                       for c in sketch.clips], bpm=sketch.bpm, snap=sketch.snap)


def _song_from_data(data):
    if type(data) is not dict or set(data) != {'version', 'name', 'clips', 'bpm', 'snap'}:
        raise ValueError('Invalid song arrangement fields.')
    if type(data['version']) is not int or data['version'] != 2:
        raise ValueError('Unsupported song arrangement version.')
    if type(data['clips']) is not list or len(data['clips']) > MAX_CLIPS:
        raise ValueError('A song can contain up to 32 parts.')
    clips = []
    for clip in data['clips']:
        if type(clip) is not dict or set(clip) != {'moment', 'start', 'end', 'repeats'}:
            raise ValueError('Invalid song part fields.')
        clips.append(TimelineClip(clip['moment'], clip['start'], clip['end'], clip['repeats']))
    sketch = SongSketch(data['name'], clips=tuple(clips), bpm=data['bpm'], snap=data['snap'])
    _duration(sketch)
    return sketch


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate metadata field.')
        result[key] = value
    return result


def _invalid_number(value):
    raise ValueError('Metadata numbers must be finite.')


class SongProjects:
    """Explicit-directory project store; no automatic migration or deletion.

    save(sketch) always creates a distinct ID, including for duplicate names.
    save(sketch, identifier=id) updates only an existing, valid project. IDs are
    opaque filename keys; display names never become paths. list() returns
    (projects, warnings), newest first, and skips damaged entries independently.
    """
    def __init__(self, directory):
        self.guard = SoundLibrary(directory)
        self.directory = self.guard.directory

    def _path(self, identifier):
        return self.directory / (_identifier(identifier) + '.json')

    @staticmethod
    def _regular(path):
        try:
            info = path.lstat()
        except FileNotFoundError:
            raise ValueError('This saved song is missing.') from None
        if _linked(info) or not stat.S_ISREG(info.st_mode):
            raise ValueError('Saved songs must be regular files, not links or directories.')

    def load(self, identifier):
        path = self._path(identifier)
        if not self.guard._directory_ready():
            raise ValueError('This saved song is missing.')
        self._regular(path)
        with path.open('rb') as stream:
            payload = stream.read(MAX_BYTES + 1)
        if len(payload) > MAX_BYTES:
            raise ValueError('Song project metadata exceeds 16 KB.')
        try:
            data = json.loads(payload.decode('utf-8'), object_pairs_hook=_unique_object,
                              parse_constant=_invalid_number)
        except (UnicodeError, ValueError, RecursionError) as error:
            raise ValueError('Song project metadata is not valid JSON.') from error
        if type(data) is not dict or set(data) != {'kind', 'version', 'id', 'created_utc', 'updated_utc', 'song'}:
            raise ValueError('Invalid song project fields.')
        if data['kind'] != 'mes-song-project' or type(data['version']) is not int or data['version'] != 1:
            raise ValueError('Unsupported song project format.')
        if data['id'] != identifier:
            raise ValueError('Song project identifier does not match its filename.')
        return SongProject(identifier, _song_from_data(data['song']),
                           data['created_utc'], data['updated_utc'])

    def list(self):
        good, warnings = [], []
        try:
            if not self.guard._directory_ready():
                return good, warnings
            with os.scandir(self.directory) as entries:
                for index, entry in enumerate(entries):
                    if index >= MAX_ENTRIES:
                        warnings.append(f'Saved song scan stopped after {MAX_ENTRIES} entries.')
                        break
                    if not entry.name.startswith('Song-') or not entry.name.endswith('.json'):
                        continue
                    try:
                        good.append(self.load(entry.name[:-5]))
                    except (OSError, ValueError) as error:
                        warnings.append(f'{entry.name}: {error}')
        except (OSError, ValueError) as error:
            warnings.append(f'Saved songs: {error}')
        good.sort(key=lambda project: (project.updated_utc, project.identifier), reverse=True)
        warnings.sort()
        return good, warnings

    def _write(self, project, *, update=False):
        path = self._path(project.identifier)
        data = dict(kind='mes-song-project', version=1, id=project.identifier,
                    created_utc=project.created_utc, updated_utc=project.updated_utc,
                    song=_song_data(project.sketch))
        payload = (json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + '\n').encode('utf-8')
        if len(payload) > MAX_BYTES:
            raise ValueError('Song project metadata exceeds 16 KB.')
        self.guard._directory_ready(create=True)
        if not update:
            # Match list()'s bound, including unrelated/unfinished entries: a
            # successful new save must not fall outside the visible scan budget.
            with os.scandir(self.directory) as entries:
                for index, _ in enumerate(entries):
                    if index + 1 >= MAX_ENTRIES:
                        raise ValueError(f'The song shelf has reached its {MAX_ENTRIES:,}-file limit. Existing songs can still be updated.')
        fd, temporary = tempfile.mkstemp(prefix='.song-', suffix='.saving', dir=self.directory)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            self.guard._directory_ready()
            if update:
                self._regular(path)
                os.replace(temporary, path)
            elif os.name == 'nt':
                # Windows rename refuses an existing target, including a link.
                os.rename(temporary, path)
            else:
                # POSIX rename replaces its target; link publishes exclusively.
                os.link(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def save(self, sketch, identifier=None, *, frame_counts=None):
        if not isinstance(sketch, SongSketch):
            raise ValueError('Expected a validated song sketch.')
        _duration(sketch, frame_counts)
        if identifier is not None:
            previous = self.load(identifier)
            project = SongProject(identifier, sketch, previous.created_utc, _now())
            self._write(project, update=True)
            return project
        now = _now()
        for _ in range(16):
            project = SongProject('Song-' + uuid4().hex, sketch, now, now)
            try:
                self._write(project)
            except FileExistsError:
                continue
            return project
        raise ValueError('Could not create a unique saved song. Please try saving again.')

    def duplicate(self, identifier, name=None):
        previous = self.load(identifier)
        name = previous.name[:73] + ' (copy)' if name is None else name
        return self.save(replace(previous.sketch, name=name))

    def rename(self, identifier, name):
        previous = self.load(identifier)
        return self.save(replace(previous.sketch, name=name), identifier)
