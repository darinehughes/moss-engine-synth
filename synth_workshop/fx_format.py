"""Strict effect-state migration, shared by whole sounds and standalone FX files."""
from .effects import FXSettings

FX_FORMAT_VERSION = 2
_STEREO_DEFAULTS = {'stereo_spread': 0.0, 'echo_pattern': 'pingpong'}


def decode_effects(value, version):
    """Read complete v1/v2 settings; old sounds retain their classic echo return.

    Only the two explicitly introduced fields are migrated. Partial documents,
    unknown parameters, and new fields claiming to be v1 are rejected.
    """
    if type(version) is not int or version not in (1, FX_FORMAT_VERSION):
        raise ValueError('Unsupported effects format; expected version 1 or 2.')
    expected = set(FXSettings.__dataclass_fields__)
    if version == 1:
        expected -= _STEREO_DEFAULTS.keys()
    if not isinstance(value, dict) or set(value) != expected:
        raise ValueError('Incomplete or unsupported effects parameters.')
    migrated = dict(value)
    if version == 1:
        migrated.update(_STEREO_DEFAULTS)
    try:
        return FXSettings(**migrated)
    except (TypeError, KeyError) as error:
        raise ValueError('Invalid effects parameters.') from error
