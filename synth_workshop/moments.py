"""Local moment catalog and non-destructive song sketches; no UI/devices.

Catalog scans, WAV reads and exports run on the browser worker. Display names
live in small sidecars; original Keep folders and their audio/MIDI never move.
"""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import json
import os
import re
import stat
import tempfile

import numpy as np
import soundfile as sf
from .audio import validate_audio
from .engine import SR
from .pipeline import load_pipeline
from .presets import atomic_write
from .sound_library import SoundLibrary, _linked

MAX_ENTRIES = 4096
MAX_CLIPS = 32
MAX_SECONDS = 600
IDENTIFIER = re.compile(r'Keep-\d{8}-\d{6}-[a-f0-9]{8}\Z')


def checked_text(value, limit, *, empty=False):
    if not isinstance(value, str):
        raise ValueError('Use text for names and notes.')
    value = value.strip()
    if len(value) > limit or (not value and not empty) or any(ord(c) < 32 for c in value):
        raise ValueError(f'Use {"0" if empty else "1"}-{limit} characters without control characters.')
    return value


def checked_ids(ids):
    if type(ids) not in (list, tuple) or len(ids) > MAX_CLIPS:
        raise ValueError(f'A song sketch can contain up to {MAX_CLIPS} moments.')
    if any(type(i) is not str or IDENTIFIER.fullmatch(i) is None for i in ids):
        raise ValueError('Invalid moment identifier.')
    return tuple(ids)


@dataclass(frozen=True)
class Moment:
    identifier: str
    name: str
    notes: str
    recorded: str
    frames: int
    has_sound: bool
    has_midi: bool

    @property
    def seconds(self):
        return self.frames / SR


@dataclass(frozen=True)
class SongSketch:
    name: str = 'My first song sketch'
    moments: tuple = ()

    def __post_init__(self):
        object.__setattr__(self, 'name', checked_text(self.name, 80))
        object.__setattr__(self, 'moments', checked_ids(self.moments))


@dataclass(frozen=True)
class ReplayClip:
    identifier: str
    name: str
    audio: np.ndarray


class MomentLibrary:
    def __init__(self, directory):
        self.guard = SoundLibrary(directory)
        self.directory = self.guard.directory

    @staticmethod
    def _regular(path, *, optional=False):
        try:
            info = path.lstat()
        except FileNotFoundError:
            if optional:
                return False
            raise ValueError('A moment file is missing: '+path.name) from None
        if _linked(info) or not stat.S_ISREG(info.st_mode):
            raise ValueError('Moment files must be regular files, not links.')
        return True

    def _folder(self, identifier):
        checked_ids((identifier,))
        if not self.guard._directory_ready():
            raise ValueError('No moments have been kept yet.')
        folder = self.directory / identifier
        try:
            info = folder.lstat()
        except FileNotFoundError:
            raise ValueError('This moment is missing. Restore its Keep folder or remove it from the sketch.') from None
        if _linked(info) or not stat.S_ISDIR(info.st_mode):
            raise ValueError('Moment folders must be directories, not links.')
        return folder

    @staticmethod
    def _json(path):
        with path.open('rb') as stream:
            payload = stream.read(16385)
        if len(payload) > 16384:
            raise ValueError('Moment metadata exceeds 16 KB.')
        try:
            return json.loads(payload.decode('utf-8'))
        except (UnicodeError, ValueError, RecursionError) as error:
            raise ValueError('Moment metadata is not valid JSON.') from error

    def _audio_path(self, identifier):
        path = self._folder(identifier)/'performance.wav'
        self._regular(path)
        info = sf.info(path)
        if (info.format != 'WAV' or info.samplerate != SR or info.channels != 2
                or info.subtype not in ('PCM_16', 'PCM_24') or not 1 <= info.frames <= 60*SR):
            raise ValueError('Expected a 48 kHz stereo PCM moment, up to 60 seconds long.')
        return path, info

    def _describe(self, identifier):
        path, info = self._audio_path(identifier)
        recorded = datetime.strptime(identifier[5:20], '%Y%m%d-%H%M%S').strftime('%Y-%m-%d %H:%M:%S')
        name, notes, warning = 'Moment '+recorded, '', None
        meta = path.parent/'moment.json'
        if self._regular(meta, optional=True):
            try:
                data = self._json(meta)
                if type(data) is not dict or set(data) != {'version', 'name', 'notes'} or type(data['version']) is not int or data['version'] != 1:
                    raise ValueError('Unknown moment metadata format.')
                name = checked_text(data['name'], 80)
                notes = checked_text(data['notes'], 500, empty=True)
            except ValueError as error:
                warning = identifier+': '+str(error)+' Rename to repair its display metadata.'
        sound = self._regular(path.parent/'sound.json', optional=True)
        midi = self._regular(path.parent/'performance.mid', optional=True)
        return Moment(identifier, name, notes, recorded, info.frames, sound, midi), warning

    def scan(self):
        rows, warnings = [], []
        try:
            if not self.guard._directory_ready():
                return rows, warnings
            with os.scandir(self.directory) as entries:
                for index, entry in enumerate(entries):
                    if index >= MAX_ENTRIES:
                        warnings.append(f'Scan limited to {MAX_ENTRIES} entries.')
                        break
                    if IDENTIFIER.fullmatch(entry.name) is None:
                        continue  # Incomplete .saving directories are never takes.
                    try:
                        row, warning = self._describe(entry.name)
                        rows.append(row)
                        if warning:
                            warnings.append(warning)
                    except (OSError, ValueError, RuntimeError) as error:
                        warnings.append(entry.name+': '+str(error))
        except (OSError, ValueError) as error:
            warnings.append(str(error))
        rows.sort(key=lambda row: row.identifier, reverse=True)
        return rows, warnings

    def rename(self, identifier, name, notes):
        data = dict(version=1, name=checked_text(name, 80), notes=checked_text(notes, 500, empty=True))
        folder = self._folder(identifier)
        self._regular(folder/'moment.json', optional=True)
        atomic_write(folder/'moment.json', (json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode('utf-8'))
        return self.scan()

    def sound(self, identifier):
        path = self._folder(identifier)/'sound.json'
        self._regular(path)
        return load_pipeline(path)

    def read_sketch(self):
        if not self.guard._directory_ready():
            return SongSketch()
        path = self.directory/'song-sketch.json'
        if not self._regular(path, optional=True):
            return SongSketch()
        data = self._json(path)
        if type(data) is not dict or set(data) != {'version', 'name', 'moments'} or type(data['version']) is not int or data['version'] != 1:
            raise ValueError('Unknown song sketch format.')
        return SongSketch(data['name'], checked_ids(data['moments']))

    def save_sketch(self, sketch):
        if not isinstance(sketch, SongSketch):
            raise ValueError('Expected a song sketch.')
        # Missing references may remain so a moved take can be restored later.
        self.guard._directory_ready(create=True)
        path = self.directory/'song-sketch.json'
        self._regular(path, optional=True)
        data = dict(version=1, name=sketch.name, moments=list(sketch.moments))
        atomic_write(path, (json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode('utf-8'))
        return sketch

    def prepare(self, identifiers):
        identifiers = checked_ids(identifiers)
        if not identifiers:
            raise ValueError('Choose a moment or add moments to your song sketch first.')
        cache, clips, total = {}, [], 0
        for identifier in identifiers:
            if identifier not in cache:
                row, _ = self._describe(identifier)
                path, info = self._audio_path(identifier)
                audio, rate = sf.read(path, frames=info.frames+1, dtype='float32', always_2d=True)
                if rate != SR or len(audio) != info.frames:
                    raise ValueError('The recording changed while loading. Refresh and try again.')
                validate_audio(audio)
                # Short edge fades avoid clicks at retrospective cut points.
                count = min(240, len(audio)//2)
                if count:
                    ramp = np.linspace(0, 1, count, dtype=np.float32)
                    audio[:count] *= ramp[:, None]
                    audio[-count:] *= ramp[::-1, None]
                audio.flags.writeable = False
                cache[identifier] = ReplayClip(identifier, row.name, audio)
            clip = cache[identifier]
            total += len(clip.audio)
            if total > MAX_SECONDS*SR:
                raise ValueError('Keep one song sketch under ten minutes; split longer songs into separate exports.')
            clips.append(clip)
        return tuple(clips)

    def export(self, identifiers, destination):
        destination = Path(destination).absolute()
        # A composition export cannot overwrite source takes or their metadata.
        if destination.resolve().is_relative_to(self.directory.resolve()):
            raise ValueError('Export outside the moments folder to preserve the original takes.')
        self._regular(destination, optional=True)
        clips = self.prepare(identifiers)
        fd, temporary = tempfile.mkstemp(prefix='.mes-song-', suffix='.wav', dir=destination.parent)
        os.close(fd)
        try:
            with sf.SoundFile(temporary, mode='w', samplerate=SR, channels=2, format='WAV', subtype='PCM_24') as output:
                for clip in clips:
                    output.write(clip.audio)
            info = sf.info(temporary)
            if info.frames != sum(len(c.audio) for c in clips) or info.samplerate != SR or info.channels != 2:
                raise ValueError('Song export verification failed.')
            os.replace(temporary, destination)
        finally:
            Path(temporary).unlink(missing_ok=True)
        return destination
