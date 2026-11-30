"""Original, effects-only atmosphere scenes for MES.

These are frozen settings, not instruments or playback commands. Callers apply
one to the existing effects chain; voice, output level, arpeggiator, and learned
memory belong to other settings and remain under the player's control. No scene
changes the approved instrument preset or the existing Deep Sea effects preset.
"""
from types import MappingProxyType

from .effects import FXSettings


SCENES = MappingProxyType({
    'Moss Cathedral': FXSettings(
        enabled=True, reverb=.61, decay_seconds=7.4, delay=.16, delay_ms=630,
        feedback=.36, tone_hz=2400, noise_cut_db=-75,
        stereo_spread=.62, echo_pattern='cascade',
        bloom=.72, drift=.16, mist=.025),
    'Abyssal Current': FXSettings(
        enabled=True, reverb=.50, decay_seconds=6.2, delay=.30, delay_ms=720,
        feedback=.50, tone_hz=1200, noise_cut_db=-76,
        stereo_spread=.90, echo_pattern='orbit',
        bloom=.48, drift=.72, mist=.10),
    'Night Air': FXSettings(
        enabled=True, reverb=.28, decay_seconds=3.8, delay=.09, delay_ms=465,
        feedback=.24, tone_hz=6300, noise_cut_db=-72,
        stereo_spread=.50, echo_pattern='pingpong',
        bloom=.22, drift=.24, mist=.44),
    'Pale Orbit': FXSettings(
        enabled=True, reverb=.38, decay_seconds=4.6, delay=.42, delay_ms=333,
        feedback=.46, tone_hz=7200, noise_cut_db=-74,
        stereo_spread=1.0, echo_pattern='orbit',
        bloom=.28, drift=.52, mist=.08),
})

DESCRIPTIONS = MappingProxyType({
    'Moss Cathedral': 'A warm, long wash with soft echo cascades and gentle movement.',
    'Abyssal Current': 'Dark, slow echoes drift beneath a deep trailing wash.',
    'Night Air': 'An open, lighter space with a quiet breath that follows your notes.',
    'Pale Orbit': 'Clear, staggered echoes circle through a softly moving space.',
})
