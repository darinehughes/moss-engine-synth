"""Musical wet-space recipes. No instrument, transport or learning state changes."""
from dataclasses import replace
from types import MappingProxyType
import math
from .effects import FXSettings
from .atmosphere_presets import SCENES, DESCRIPTIONS
from .lore_ui import SCENE_NAMES


DREAM_SCENES = MappingProxyType({
    'Moss Dreamwalk': FXSettings(
        enabled=True, reverse=.80, prism=.12, reverb=.48, decay_seconds=5.2,
        bloom=.65, delay=.20, delay_ms=540, feedback=.40, tone_hz=3600,
        stereo_spread=.72, echo_pattern='cascade', drift=.25, delay_duck=.7),
    'Night Lens Prism': FXSettings(
        enabled=True, reverse=.20, prism=.95, reverb=.28, decay_seconds=3.6,
        bloom=.30, delay=.36, delay_ms=333, feedback=.48, tone_hz=8500,
        stereo_spread=1., echo_pattern='orbit', drift=.62, delay_duck=.8),
    'Unlit Crown Undertow': FXSettings(
        enabled=True, reverse=1., prism=.55, reverb=.60, decay_seconds=7.,
        bloom=.55, delay=.28, delay_ms=790, feedback=.50, tone_hz=1800,
        stereo_spread=.9, echo_pattern='dub', drift=.75, delay_duck=.75),
    'Broken Choir Halo': FXSettings(
        enabled=True, reverse=.30, prism=.85, reverb=.60, decay_seconds=6.,
        bloom=.80, delay=.12, delay_ms=450, feedback=.32, tone_hz=5600,
        stereo_spread=.7, echo_pattern='cascade', drift=.18, delay_duck=.65),
})
TIPS = MappingProxyType({
    'Moss Dreamwalk': 'Play a short phrase, then pause: its reversed pieces swell into a warm garden of echoes.',
    'Night Lens Prism': 'Hold a few notes, then release: octave fragments and circling echoes open above and below you.',
    'Unlit Crown Undertow': 'Try low, separated notes: dark reverse swells move through a slow, submerged space.',
    'Broken Choir Halo': 'Play a gentle chord and leave room: luminous octave fragments hang inside a blooming wash.',
    **{SCENE_NAMES[name]: text for name, text in DESCRIPTIONS.items()},
})
SOUNDSCAPES = MappingProxyType({**DREAM_SCENES, **{SCENE_NAMES[name]: fx for name, fx in SCENES.items()}})

# Select only the ambience; preserve the player's compressor, fuzz and tremolo.
SPACE_FIELDS = ('reverb', 'delay', 'delay_ms', 'feedback', 'tone_hz', 'noise_cut_db',
                'decay_seconds', 'stereo_spread', 'echo_pattern', 'bloom', 'drift',
                'mist', 'reverse', 'prism', 'delay_right_ratio', 'delay_crossfeed', 'delay_duck')
DEPTH_FIELDS = ('reverb', 'delay', 'bloom', 'drift', 'mist', 'reverse', 'prism')


def choose_soundscape(current, name):
    if not isinstance(current, FXSettings) or type(name) is not str or name not in SOUNDSCAPES:
        raise ValueError('Choose a soundscape from the list.')
    scene = SOUNDSCAPES[name]
    return replace(current, enabled=True, **{key: getattr(scene, key) for key in SPACE_FIELDS})


def soundscape_depth(target, amount):
    if not isinstance(target, FXSettings):
        raise ValueError('Choose a soundscape first.')
    if type(amount) not in (int, float) or not math.isfinite(amount) or not 0 <= amount <= 1:
        raise ValueError('Depth must be between 0 and 100 percent.')
    return replace(target, **{key: getattr(target, key)*amount for key in DEPTH_FIELDS})
