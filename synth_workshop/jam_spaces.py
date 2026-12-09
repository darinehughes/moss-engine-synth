"""Eight contrasting spaces; no instruments or non-space pedals are changed."""
from types import MappingProxyType
from .effects import FXSettings

JAM_SPACES = MappingProxyType({
    "Bram's Blue Hour": FXSettings(enabled=True,reverb=.14,decay_seconds=.85,delay=.045,
        delay_ms=95,feedback=.1,tone_hz=4300,stereo_spread=.2),
    "Angler's Dub Yard": FXSettings(enabled=True,reverb=.24,decay_seconds=2.2,delay=.39,
        delay_ms=625,feedback=.58,tone_hz=2400,echo_pattern='dub',stereo_spread=.9,
        delay_crossfeed=.35,delay_duck=.82),
    "Nella's Bossa Veranda": FXSettings(enabled=True,reverb=.18,decay_seconds=1.25,delay=.075,
        delay_ms=140,feedback=.12,tone_hz=7000,stereo_spread=.35),
    "Kali's Interlocking Hearth": FXSettings(enabled=True,reverb=.12,decay_seconds=.7,delay=.14,
        delay_ms=278,feedback=.24,tone_hz=6100,delay_right_ratio=1.5,delay_duck=.8,
        echo_pattern='cascade',stereo_spread=.65),
    "Pip's Six-Eight Circle": FXSettings(enabled=True,reverb=.26,decay_seconds=1.8,delay=.2,
        delay_ms=375,feedback=.27,tone_hz=5200,delay_right_ratio=1.5,
        stereo_spread=.75,echo_pattern='scatter',delay_duck=.7),
    "Fen's Seven-Step Feast": FXSettings(enabled=True,reverb=.17,decay_seconds=1.1,delay=.13,
        delay_ms=225,feedback=.18,tone_hz=8200,delay_right_ratio=.75,stereo_spread=.45),
    "Voyager's Dune Lantern": FXSettings(enabled=True,reverb=.29,decay_seconds=2.8,delay=.26,
        delay_ms=520,feedback=.33,tone_hz=3300,echo_pattern='cascade',stereo_spread=.8,
        lantern_mix=.25,lantern_ms=1040,delay_duck=.72,drift=.12),
    "Free Willies Afterhours": FXSettings(enabled=True,reverb=.27,decay_seconds=3.2,delay=.29,
        delay_ms=375,feedback=.38,tone_hz=5900,echo_pattern='orbit',stereo_spread=1,
        delay_duck=.9,reverse=.16,prism=.12),
})
JAM_TIPS = {
    "Bram's Blue Hour": 'A close jazz-room space. Play short chords and hear the detail between the notes.',
    "Angler's Dub Yard": 'Leave gaps after clipped chords. Dark, cross-fed echoes carry the phrase away.',
    "Nella's Bossa Veranda": 'A light, airy room. Try gentle syncopated chords; the attack stays clear.',
    "Kali's Interlocking Hearth": 'Short, offset repeats weave around staccato notes. Try a repeating riff.',
    "Pip's Six-Eight Circle": 'Two echo lengths make a rolling conversation. Try groups of three notes.',
    "Fen's Seven-Step Feast": 'A crisp dance-hall reflection. Try accents in groups of two, two, then three.',
    "Voyager's Dune Lantern": 'Warm repeating trails and distant lanterns. Play a small, winding melody.',
    "Free Willies Afterhours": 'Ducked orbital echoes leave the beat clear, then open up when you leave space.',
}
