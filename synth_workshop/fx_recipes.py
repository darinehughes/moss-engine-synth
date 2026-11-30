"""Original starting points for the expanded FX rack; never auto-applied."""
from .effects import FXSettings

RECIPES = {
    'Fuzz forest': FXSettings(enabled=True, fuzz_mix=.85, fuzz_drive=.7, fuzz_tone_hz=2800,
                              fuzz_level_db=-9, reverb=.25, delay=.18, delay_ms=320),
    'Stereo tremolo': FXSettings(enabled=True, tremolo_depth=.85, tremolo_hz=3,
                                 tremolo_stereo=1, reverb=.22, delay=.12, delay_ms=500),
    'Dub constellation': FXSettings(enabled=True, reverb=.3, delay=.45, delay_ms=625,
                                    feedback=.72, tone_hz=2800, delay_right_ratio=1.5,
                                    delay_crossfeed=.8, delay_duck=.6,
                                    stereo_spread=.65, echo_pattern='dub'),
}
