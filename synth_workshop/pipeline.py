"""Portable, data-only snapshots of the complete MES sound/control pipeline."""
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path

from .effects import FXSettings
from .fx_format import FX_FORMAT_VERSION, decode_effects
from .generative import GenerativeSettings, validate_model_state
from .midi_runtime import ArpSettings
from .presets import Preset, atomic_write

from .sequencer import SequencePattern
from .duet import DuetSettings
from .drums import DrumPattern
from .listening_output import checked_gain
from .band_mix import BandSettings

PIPELINE_FORMAT_VERSION = 18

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


def _duet_settings(value, version):
    legacy=set(DuetSettings.__dataclass_fields__)-{'continuation','behavior','meter'}
    if version == 6:
        expected=legacy-{'mode','bass_db','follow'}
        if type(value) is not dict or set(value)!=expected:
            raise ValueError('Expected complete version 6 duet settings.')
        value=dict(value,mode='Countermelody',bass_db=-29.)
    if version <= 7:
        expected=legacy-{'follow'}
        if type(value) is not dict or set(value)!=expected:
            raise ValueError('Expected complete legacy duet settings.')
        value=dict(value,follow='My playing')
    if version<12:
        if type(value) is not dict or set(value)!=legacy:
            raise ValueError('Expected complete legacy duet settings.')
        value=dict(value,continuation='Short reply')
    if version<13:
        if type(value) is not dict or set(value)!=set(DuetSettings.__dataclass_fields__)-{'behavior','meter'}:
            raise ValueError('Expected complete legacy duet settings.')
        value=dict(value,behavior='Together',meter='4/4')
    return DuetSettings.from_dict(value)


@dataclass(frozen=True)
class Pipeline:
    name: str
    instrument: Preset
    effects: FXSettings
    arp: ArpSettings
    generative: GenerativeSettings
    model: dict
    sequence: SequencePattern = field(default_factory=SequencePattern)
    duet: DuetSettings = field(default_factory=DuetSettings)
    drums: DrumPattern = field(default_factory=DrumPattern)
    output_gain_db: float = 0.
    band: BandSettings = field(default_factory=BandSettings)

    def __post_init__(self):
        checked_gain(self.output_gain_db)
        if not isinstance(self.band,BandSettings):raise ValueError('Invalid band settings.')
        if not isinstance(self.name, str) or not 1 <= len(self.name.strip()) <= 64 or any(ord(c) < 32 for c in self.name):
            raise ValueError('Pipeline names need 1-64 characters without control characters.')
        for field, cls in (('instrument', Preset), ('effects', FXSettings),
                           ('arp', ArpSettings), ('generative', GenerativeSettings), ('sequence', SequencePattern), ('duet', DuetSettings), ('drums',DrumPattern)):
            if not isinstance(getattr(self, field), cls):
                raise ValueError(f'Expected validated {field} settings.')
        if self.duet.enabled and self.arp.enabled:
            raise ValueError('Duet preserves your melody; switch the arpeggiator off first.')
        # Validation also creates a detached representation, so caller mutation
        # cannot silently change a saved snapshot.
        object.__setattr__(self, 'model', validate_model_state(self.model))

    def to_dict(self):
        # Unmodified mixes retain the original wire format, including older exports.
        extra = {} if self.band==BandSettings() else {'band':dict(levels=list(self.band.levels),follow_tempo=self.band.follow_tempo)}
        return {'kind': 'mes-pipeline', 'schema_version': 19 if extra else PIPELINE_FORMAT_VERSION, **extra, 'name': self.name,
                'routing': list(ROUTING), 'instrument': self.instrument.to_dict(),
                'effects': asdict(self.effects), 'arp': asdict(self.arp),
                'generative': asdict(self.generative), 'model': validate_model_state(self.model),
                'sequence': self.sequence.to_dict(), 'duet': self.duet.to_dict(), 'drums':self.drums.to_dict(), 'output_gain_db':self.output_gain_db}

    @classmethod
    def from_dict(cls, data):
        if isinstance(data,dict) and type(data.get('schema_version')) is int and data['schema_version']==19:
            legacy=dict(data,schema_version=18)
            band=BandSettings.decode(legacy.pop('band',None))
            from dataclasses import replace
            return replace(cls.from_dict(legacy),band=band)
        fields = {'kind', 'schema_version', 'name', 'routing', 'instrument', 'effects', 'arp', 'generative', 'model'}
        if isinstance(data,dict) and data.get('schema_version') in (16,17,18):fields.add('output_gain_db')
        if isinstance(data, dict) and data.get('schema_version') in (5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18):
            fields.add('sequence')
        if isinstance(data, dict) and data.get('schema_version') in (6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18):
            fields.add('duet')
        if isinstance(data,dict) and data.get('schema_version') in (11,12,13,14,15,16,17,18):fields.add('drums')
        if not isinstance(data, dict) or set(data) != fields:
            raise ValueError('Expected a complete MES pipeline snapshot.')
        if data['kind'] != 'mes-pipeline' or type(data['schema_version']) is not int or data['schema_version'] not in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, PIPELINE_FORMAT_VERSION):
            raise ValueError('Unsupported pipeline format; expected MES pipeline versions 1 through 18.')
        if data['routing'] != list(ROUTING):
            raise ValueError('Unsupported effect routing order.')
        return cls(data['name'], Preset.from_dict(data['instrument']),
                   decode_effects(data['effects'], min(data['schema_version'], 4) if data['schema_version'] < 10 else (5 if data['schema_version'] < 14 else (6 if data['schema_version'] < 15 else (7 if data['schema_version'] < 17 else (8 if data['schema_version'] < 18 else FX_FORMAT_VERSION))))), _settings(ArpSettings, data['arp']),
                   _generative_settings(data['generative'], data['schema_version']), data['model'],
                   SequencePattern.from_dict(data['sequence']) if data['schema_version'] >= 5 else SequencePattern(),
                   _duet_settings(data['duet'],data['schema_version']) if data['schema_version'] >= 6 else DuetSettings(),
                   DrumPattern.from_dict(data['drums']) if data['schema_version']>=11 else DrumPattern(),
                   data['output_gain_db'] if data['schema_version']>=16 else 0.)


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
