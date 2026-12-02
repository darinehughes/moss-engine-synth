"""Strict effect-state migration, shared by whole sounds and standalone FX files."""
from .effects import FXSettings
from .compressor import DEFAULTS as _COMP_DEFAULTS

from .playful_pedals import DEFAULTS as _PLAYFUL_DEFAULTS
from .ambient_pedals import DEFAULTS as _AMBIENT_DEFAULTS

from .loafian_pedals import DEFAULTS as _LOAFIAN_DEFAULTS

FX_FORMAT_VERSION = 9
_DREAM_DEFAULTS = {'reverse': 0.0, 'prism': 0.0}
_PEDAL_DEFAULTS = {'fuzz_mix': 0., 'fuzz_drive': .35, 'fuzz_tone_hz': 5000., 'fuzz_level_db': -6.,
                   'tremolo_depth': 0., 'tremolo_hz': 4., 'tremolo_stereo': 0.,
                   'delay_right_ratio': 1., 'delay_crossfeed': 0., 'delay_duck': 0.}
_STEREO_DEFAULTS = {'stereo_spread': 0.0, 'echo_pattern': 'pingpong'}
_ATMOSPHERE_DEFAULTS = {'bloom': 0.0, 'drift': 0.0, 'mist': 0.0}


def decode_effects(value, version):
    """Read complete v1/v2/v3/v4/v5/v6/v7/v8/v9 settings; old sounds retain their existing audio.

    Only explicitly introduced fields are migrated. Partial documents, unknown
    parameters, and newer fields claiming to be an older version are rejected.
    """
    if type(version) is not int or version not in (1, 2, 3, 4, 5, 6, 7, 8, FX_FORMAT_VERSION):
        raise ValueError('Unsupported effects format; expected versions 1 through 9.')
    expected = set(FXSettings.__dataclass_fields__)
    if version < 9:expected -= _LOAFIAN_DEFAULTS.keys()
    if version < 8:expected -= _AMBIENT_DEFAULTS.keys()
    if version < 7:
        expected -= _PLAYFUL_DEFAULTS.keys()
    if version < 6:
        expected -= _DREAM_DEFAULTS.keys()
    if version < 5:
        expected -= _COMP_DEFAULTS.keys()
    if version < 4:
        expected -= _PEDAL_DEFAULTS.keys()
    if version < 3:
        expected -= _ATMOSPHERE_DEFAULTS.keys()
    if version == 1:
        expected -= _STEREO_DEFAULTS.keys()
    if not isinstance(value, dict) or set(value) != expected:
        raise ValueError('Incomplete or unsupported effects parameters.')
    migrated = dict(value)
    if version < 9:migrated.update(_LOAFIAN_DEFAULTS)
    if version < 8:migrated.update(_AMBIENT_DEFAULTS)
    if version < 7:
        migrated.update(_PLAYFUL_DEFAULTS)
    if version < 6:
        migrated.update(_DREAM_DEFAULTS)
    if version < 5:
        migrated.update(_COMP_DEFAULTS)
    if version < 4:
        migrated.update(_PEDAL_DEFAULTS)
    if version == 1:
        migrated.update(_STEREO_DEFAULTS)
    if version < 3:
        migrated.update(_ATMOSPHERE_DEFAULTS)
    try:
        return FXSettings(**migrated)
    except (TypeError, KeyError) as error:
        raise ValueError('Invalid effects parameters.') from error
