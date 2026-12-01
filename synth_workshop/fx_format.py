"""Strict effect-state migration, shared by whole sounds and standalone FX files."""
from .effects import FXSettings
from .compressor import DEFAULTS as _COMP_DEFAULTS

FX_FORMAT_VERSION = 5
_PEDAL_DEFAULTS = {'fuzz_mix': 0., 'fuzz_drive': .35, 'fuzz_tone_hz': 5000., 'fuzz_level_db': -6.,
                   'tremolo_depth': 0., 'tremolo_hz': 4., 'tremolo_stereo': 0.,
                   'delay_right_ratio': 1., 'delay_crossfeed': 0., 'delay_duck': 0.}
_STEREO_DEFAULTS = {'stereo_spread': 0.0, 'echo_pattern': 'pingpong'}
_ATMOSPHERE_DEFAULTS = {'bloom': 0.0, 'drift': 0.0, 'mist': 0.0}


def decode_effects(value, version):
    """Read complete v1/v2/v3/v4/v5 settings; old sounds retain their existing audio.

    Only explicitly introduced fields are migrated. Partial documents, unknown
    parameters, and newer fields claiming to be an older version are rejected.
    """
    if type(version) is not int or version not in (1, 2, 3, 4, FX_FORMAT_VERSION):
        raise ValueError('Unsupported effects format; expected version 1, 2, 3, 4 or 5.')
    expected = set(FXSettings.__dataclass_fields__)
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
