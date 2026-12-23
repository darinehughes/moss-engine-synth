"""Local moment catalog and non-destructive song sketches; no UI/devices.

Catalog scans, WAV reads and exports run on the browser worker. Display names
live in small sidecars; original Keep folders and their audio/MIDI never move.
"""
from dataclasses import dataclass
from dataclasses import replace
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
    ideas: tuple = ()
    stems: tuple = ()

    @property
    def seconds(self):
        return self.frames / SR


@dataclass(frozen=True)
class TimelineClip:
    identifier: str
    start: int = 0
    end: int | None = None
    repeats: int = 1

    def __post_init__(self):
        checked_ids((self.identifier,))
        if type(self.start) is not int or not 0 <= self.start < 60*SR:
            raise ValueError('Choose a start within the moment.')
        if self.end is not None and (type(self.end) is not int or not self.start < self.end <= 60*SR):
            raise ValueError('The end must come after the start, within the moment.')
        if type(self.repeats) is not int or not 1 <= self.repeats <= 16:
            raise ValueError('A part can play 1–16 times.')

    def bounds(self, frames):
        end = frames if self.end is None else self.end
        if not 0 <= self.start < end <= frames:
            raise ValueError('This part extends beyond its recording. Restore the recording or trim the part again.')
        return self.start, end

    def length(self, frames):
        start, end = self.bounds(frames)
        return (end-start)*self.repeats


@dataclass(frozen=True)
class SongSketch:
    name: str = 'My first song sketch'
    moments: tuple = ()
    clips: tuple = ()
    bpm: float = 96.
    snap: bool = False

    def __post_init__(self):
        object.__setattr__(self, 'name', checked_text(self.name, 80))
        object.__setattr__(self, 'moments', checked_ids(self.moments))
        if type(self.clips) is not tuple or len(self.clips)>MAX_CLIPS or any(not isinstance(c,TimelineClip) for c in self.clips):
            raise ValueError('A song can contain up to 32 parts.')
        clips = self.clips or tuple(TimelineClip(i) for i in self.moments)
        ids = tuple(c.identifier for c in clips)
        if self.moments and self.moments != ids:
            raise ValueError('Song references do not match its parts.')
        from .sequencer import checked_tempo
        checked_tempo(self.bpm)
        if type(self.snap) is not bool:
            raise ValueError('Choose whether to snap edits to the beat.')
        object.__setattr__(self,'clips',clips)
        object.__setattr__(self,'moments',ids)

    def with_clips(self, clips):
        return replace(self,moments=(),clips=tuple(clips))


def split_part(clip, at, frames):
    """Split at an arrangement-frame offset, preserving all repeated material."""
    start,end=clip.bounds(frames);length=end-start
    if type(at) is not int or not 0<at<length*clip.repeats:
        raise ValueError('Click inside a part before splitting it.')
    whole,part=divmod(at,length);pieces=[]
    if whole:pieces.append(replace(clip,repeats=whole))
    if part:
        pieces += [TimelineClip(clip.identifier,start,start+part),TimelineClip(clip.identifier,start+part,end)]
    remaining=clip.repeats-whole-bool(part)
    if remaining:pieces.append(replace(clip,repeats=remaining))
    return tuple(pieces)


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
        ideas,stems=(),()
        try:
            path2=path.parent/'ideas.json'
            if self._regular(path2,optional=True):
                data=self._json(path2)
                from .band_mix import STEMS
                if type(data) is not dict or data.get('version')!=1:raise ValueError
                ranges=data.get('sections')
                if type(ranges) is not list or len(ranges)>2:raise ValueError
                ideas=tuple(TimelineClip(identifier,a,b) for a,b in ranges)
                for clip in ideas:clip.bounds(info.frames)
                stems=tuple(label for label in STEMS if label+'.wav' in data['stems']
                            and self._regular(path.parent/(label+'.wav'),optional=True))
        except (ValueError,OSError,KeyError,TypeError):
            ideas,stems=(),()
            warning=identifier+' has unreadable suggestions. The recording is still available.'
        return Moment(identifier, name, notes, recorded, info.frames, sound, midi,ideas,stems), warning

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
        if type(data) is not dict or type(data.get('version')) is not int:
            raise ValueError('Unknown song sketch format.')
        if data['version']==1 and set(data)=={'version','name','moments'}:
            return SongSketch(data['name'], checked_ids(data['moments']))
        if data['version']!=2 or set(data)!={'version','name','clips','bpm','snap'} or type(data['clips']) is not list or len(data['clips'])>MAX_CLIPS:
            raise ValueError('Unknown song timeline format.')
        clips=[]
        for entry in data['clips']:
            if type(entry) is not dict or set(entry)!={'moment','start','end','repeats'}:
                raise ValueError('Incomplete song part.')
            clips.append(TimelineClip(entry['moment'],entry['start'],entry['end'],entry['repeats']))
        return SongSketch(data['name'],clips=tuple(clips),bpm=data['bpm'],snap=data['snap'])

    def save_sketch(self, sketch):
        if not isinstance(sketch, SongSketch):
            raise ValueError('Expected a song sketch.')
        # Missing references may remain so a moved take can be restored later.
        self.guard._directory_ready(create=True)
        path = self.directory/'song-sketch.json'
        self._regular(path, optional=True)
        # Preserve the original v1 document once, before its first timeline save.
        if path.exists():
            previous=self._json(path)
            backup=self.directory/'song-sketch-before-timeline.json'
            if type(previous) is dict and type(previous.get('version')) is int and previous.get('version')==1:
                if not self._regular(backup,optional=True):atomic_write(backup,path.read_bytes())
        data = dict(version=2, name=sketch.name, clips=[dict(moment=c.identifier,start=c.start,end=c.end,repeats=c.repeats) for c in sketch.clips],bpm=sketch.bpm,snap=sketch.snap)
        atomic_write(path, (json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode('utf-8'))
        return sketch

    def prepare(self, identifiers):
        if isinstance(identifiers,SongSketch):parts=identifiers.clips
        else:parts=tuple(TimelineClip(i) for i in checked_ids(identifiers))
        if not parts:
            raise ValueError('Choose a moment or add moments to your song sketch first.')
        cache, clips, total = {}, [], 0
        for part in parts:
            path, info = self._audio_path(part.identifier)
            start,end=part.bounds(info.frames)
            total+=(end-start)*part.repeats
            if total>MAX_SECONDS*SR:
                raise ValueError('Keep one song under ten minutes; export a section before starting another.')
            key=(part.identifier,start,end)
            if key not in cache:
                row, _ = self._describe(part.identifier)
                audio, rate = sf.read(path, start=start, frames=end-start, dtype='float32', always_2d=True)
                if rate != SR or len(audio) != end-start:
                    raise ValueError('The recording changed while loading. Refresh and try again.')
                validate_audio(audio)
                # Short edge fades avoid clicks at retrospective cut points.
                count = min(240, len(audio)//2)
                if count:
                    ramp = np.linspace(0, 1, count, dtype=np.float32)
                    audio[:count] *= ramp[:, None]
                    audio[-count:] *= ramp[::-1, None]
                audio.flags.writeable = False
                cache[key] = ReplayClip(part.identifier, row.name, audio)
            clips.extend((cache[key],)*part.repeats)
        return tuple(clips)

    def waveform(self, identifier):
        """Small peak envelope for drawing, computed off the UI/audio threads."""
        path,info=self._audio_path(identifier)
        audio,rate=sf.read(path,frames=info.frames,dtype='float32',always_2d=True)
        if rate!=SR or len(audio)!=info.frames:raise ValueError('The recording changed. Refresh and try again.')
        validate_audio(audio)
        mono=audio.mean(axis=1);count=min(640,len(mono))
        edges=np.linspace(0,len(mono),count+1,dtype=np.int64)
        peaks=tuple((float(mono[a:b].min()),float(mono[a:b].max())) for a,b in zip(edges[:-1],edges[1:]))
        return identifier,info.frames,peaks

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
