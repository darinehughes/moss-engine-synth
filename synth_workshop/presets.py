"""Versioned data-only presets. Factory values never come from user files."""
from dataclasses import asdict, dataclass, replace
import hashlib
import json
import math
from pathlib import Path
import re
import os
import tempfile
from .expanded_voices import VOICES, SUSTAINED
from .horizon_voice import HORIZONS

INSTRUMENTS = {'marimba': 'Hearth marimba', 'key': "Bram's soft keys",
               'glass': 'Fallen Chime glass', 'pad': 'Mamalosa pad', 'pluck': 'Moss strings', 'bass': 'PitGoat bass', 'reed': 'Voyager reed'}
INSTRUMENTS.update({key: value[0] for key,value in VOICES.items()})
INSTRUMENTS.update({key: value[0] for key,value in HORIZONS.items()})
BOUNDS = {'attack_ms': (1, 5000), 'decay': (.25, 2.5),
          'brightness': (0, 2), 'mallet': (0, 2), 'room': (0, 2),
          'output_db': (-48, -6)}


@dataclass(frozen=True)
class Preset:
    name: str
    instrument: str
    attack_ms: float
    decay: float = 1.0
    brightness: float = 1.0
    mallet: float = 1.0
    room: float = 1.0
    output_db: float = -18.0
    schema_version: int = 1

    def __post_init__(self):
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError('Unsupported preset version; expected version 1.')
        if self.instrument not in INSTRUMENTS:
            raise ValueError('Unknown instrument.')
        if not isinstance(self.name, str) or not 1 <= len(self.name.strip()) <= 64:
            raise ValueError('Preset names need 1–64 characters.')
        if any(ord(c) < 32 for c in self.name):
            raise ValueError('Preset names cannot contain control characters.')
        for field, (low, high) in BOUNDS.items():
            value = getattr(self, field)
            if isinstance(value, bool) or not isinstance(value, (float, int)):
                raise ValueError(f'{field} must be a number.')
            if not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f'{field} must be between {low} and {high}.')
        if self.instrument not in SUSTAINED and self.attack_ms > 120:
            raise ValueError('Percussive instruments use a 1–120 ms attack.')

    def changed(self, **values):
        return replace(self, **values)

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict) or set(data) != set(cls.__dataclass_fields__):
            raise ValueError('This is not a version 1 Workshop preset.')
        try:
            return cls(**data)
        except (TypeError, KeyError) as error:
            raise ValueError('Invalid preset values.') from error


def factory(instrument='marimba'):
    defaults = {
        'marimba': ('Approved wooden marimba', 7.0),
        'key': ('Coastal soft keys', 18.0),
        'glass': ('Coastal glass tones', 6.0),
        'pad': ('Coastal warm pad', 1500.0),
        'pluck': ('Moss strings', 4.0),
        'bass': ('Root bass', 12.0),
        'reed': ('Breathing reed', 65.0),
    }
    defaults.update(VOICES)
    defaults.update({key: value[:2] for key,value in HORIZONS.items()})
    if instrument not in defaults:
        raise ValueError('Unknown instrument.')
    name, attack = defaults[instrument]
    return Preset(name=name, instrument=instrument, attack_ms=attack)


def atomic_write(path: Path, payload: bytes):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.workshop-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(payload)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def load_preset(path):
    path = Path(path)
    if path.stat().st_size > 16384:
        raise ValueError('Preset file is too large (maximum 16 KB).')
    try:
        return Preset.from_dict(json.loads(path.read_text(encoding='utf-8-sig')))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError('Preset must be a UTF-8 JSON file.') from error


class PresetStore:
    def __init__(self, directory):
        self.directory = Path(directory)

    def save(self, preset):
        slug = re.sub(r'[^a-z0-9]+', '-', preset.name.lower()).strip('-')[:40] or 'preset'
        suffix = hashlib.sha256(preset.name.encode('utf-8')).hexdigest()[:10]
        path = self.directory / f'{slug}-{suffix}.json'
        atomic_write(path, (json.dumps(preset.to_dict(), indent=2) + '\n').encode('utf-8'))
        return path

    def list(self):
        good, warnings = [], []
        for path in sorted(self.directory.glob('*.json')):
            try:
                good.append((path, load_preset(path)))
            except (OSError, ValueError) as error:
                warnings.append(f'{path.name}: {error}')
        return good, warnings
