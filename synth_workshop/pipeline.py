"""Portable, data-only snapshots of the complete MES sound/control pipeline."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path

from .effects import FXSettings
from .fx_format import FX_FORMAT_VERSION, decode_effects
from .generative import GenerativeSettings, validate_model_state
from .midi_runtime import ArpSettings
from .presets import Preset, atomic_write

ROUTING = ('instrument', 'room', 'deep_sea')
MAX_BYTES = 131072


def _settings(cls, value):
    if not isinstance(value, dict) or set(value) != set(cls.__dataclass_fields__):
        raise ValueError(f'Incomplete or unsupported {cls.__name__} parameters.')
    try:
        return cls(**value)
    except (TypeError, KeyError) as error:
        raise ValueError(f'Invalid {cls.__name__} parameters.') from error


def _generative_settings(value, version):
    if version < 3:
        expected = set(GenerativeSettings.__dataclass_fields__) - {'predictive_fx'}
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError('Incomplete or unsupported GenerativeSettings parameters.')
        value = dict(value, predictive_fx=False)
    return _settings(GenerativeSettings, value)


@dataclass(frozen=True)
class Pipeline:
    name: str
    instrument: Preset
    effects: FXSettings
    arp: ArpSettings
    generative: GenerativeSettings
    model: dict

    def __post_init__(self):
        if not isinstance(self.name, str) or not 1 <= len(self.name.strip()) <= 64 or any(ord(c) < 32 for c in self.name):
            raise ValueError('Pipeline names need 1-64 characters without control characters.')
        for field, cls in (('instrument', Preset), ('effects', FXSettings),
                           ('arp', ArpSettings), ('generative', GenerativeSettings)):
            if not isinstance(getattr(self, field), cls):
                raise ValueError(f'Expected validated {field} settings.')
        # Validation also creates a detached representation, so caller mutation
        # cannot silently change a saved snapshot.
        object.__setattr__(self, 'model', validate_model_state(self.model))

    def to_dict(self):
        return {'kind': 'mes-pipeline', 'schema_version': FX_FORMAT_VERSION, 'name': self.name,
                'routing': list(ROUTING), 'instrument': self.instrument.to_dict(),
                'effects': asdict(self.effects), 'arp': asdict(self.arp),
                'generative': asdict(self.generative), 'model': validate_model_state(self.model)}

    @classmethod
    def from_dict(cls, data):
        fields = {'kind', 'schema_version', 'name', 'routing', 'instrument', 'effects', 'arp', 'generative', 'model'}
        if not isinstance(data, dict) or set(data) != fields:
            raise ValueError('Expected a complete MES pipeline snapshot.')
        if data['kind'] != 'mes-pipeline' or type(data['schema_version']) is not int or data['schema_version'] not in (1, 2, 3, FX_FORMAT_VERSION):
            raise ValueError('Unsupported pipeline format; expected MES pipeline version 1, 2, 3 or 4.')
        if data['routing'] != list(ROUTING):
            raise ValueError('Unsupported effect routing order.')
        return cls(data['name'], Preset.from_dict(data['instrument']),
                   decode_effects(data['effects'], data['schema_version']), _settings(ArpSettings, data['arp']),
                   _generative_settings(data['generative'], data['schema_version']), data['model'])


def save_pipeline(path, pipeline):
    if not isinstance(pipeline, Pipeline):
        raise ValueError('Expected a validated MES pipeline.')
    payload = (json.dumps(pipeline.to_dict(), indent=2, allow_nan=False)+'\n').encode('utf-8')
    if len(payload) > MAX_BYTES:
        raise ValueError('Pipeline exceeds the 128 KB size limit.')
    atomic_write(Path(path), payload)


def load_pipeline(path):
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError('Pipeline exceeds the 128 KB size limit.')
    try:
        return Pipeline.from_dict(json.loads(path.read_text(encoding='utf-8-sig')))
    except (UnicodeError, json.JSONDecodeError, RecursionError, TypeError) as error:
        raise ValueError('Pipeline must be a valid MES JSON snapshot.') from error
