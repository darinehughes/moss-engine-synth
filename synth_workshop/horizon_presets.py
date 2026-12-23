"""Eight performances for the recorded instruments. The opening four play solo."""
from dataclasses import replace

from .compressor import RECIPES
from .effects import FXSettings
from .performance_scenes import PerformanceScene
from .presets import factory
from .song_garden_presets import song_garden_presets

# Title, source, underlying meter, pulse, scale, attack, movement time,
# brightness, acoustic/dream control, gain, FX tail and optional partner.
_ROOMS = (
    ('The Sea Remembers', 'tideglass', 0, 72, 'Major pentatonic', 2.5, 1.25, .83, 1.30, -17,
     dict(reverb=.42, decay_seconds=6.6, delay=.175, feedback=.34, delay_ms=625,
          bloom=.49, prism=.23, reverse=.14, drift=.17, tone_hz=5950,
          chorus_mix=.13, cathedral_mix=.34, cathedral_seconds=13.8),
     None, 'Upright piano / rising strings / open water',
     'Play a soft C, G and D. Hold the chord while the strings come into focus.'),
    ("Voyager's Wings", 'velvet', 1, 69, 'Major', 52, 1.52, .92, 1.22, -18,
     dict(reverb=.49, decay_seconds=7.7, delay=.08, feedback=.29, delay_ms=870,
          bloom=.60, reverse=.18, drift=.25, tone_hz=4700, cathedral_mix=.46,
          cathedral_seconds=15.5, chorus_mix=.22, chorus_hz=.16),
     None, 'Bowed strings / flute above the clouds',
     'Play C and G. Add an E above them as the flute rises.'),
    ('Moss in the Nave', 'sanctuary', 0, 64, 'Dorian', 16, 1.09, .69, 1.08, -19,
     dict(reverb=.35, decay_seconds=6.5, delay=.12, feedback=.34, delay_ms=703,
          bloom=.32, reverse=.08, prism=.17, drift=.07, tone_hz=5400,
          cathedral_mix=.58, cathedral_seconds=17., lantern_mix=.16, lantern_ms=938),
     None, 'Quiet pipes / high piano / stone vault',
     'Leave a low note down and play a sparse melody above it.'),
    ("Nella's Midnight Current", 'undertow', 2, 66, 'Minor pentatonic', 25, 1.8, .58, 1.58, -18,
     dict(reverb=.54, decay_seconds=7.4, delay=.22, feedback=.37, delay_ms=682,
          echo_pattern='orbit', drift=.29, reverse=.46, mist=.04, bloom=.63,
          prism=.14, tone_hz=3200, cathedral_mix=.30, cathedral_seconds=12.,
          lantern_mix=.22, lantern_ms=1280),
     None, 'Flute / low bows / a submerged octave',
     'Play above middle C. Bend the end of a long note and let it disappear.'),
    ("Bram's Window Seat", 'tideglass', 1, 78, 'Major', 2., .8, .83, .32, -17,
     dict(reverb=.19, decay_seconds=3.2, delay=.055, feedback=.17, delay_ms=576,
          bloom=.11, tone_hz=7300, drift=.04, stereo_spread=.70),
     None, 'Close piano / an almost invisible string section',
     'Repeat the same note. Play the first one lightly and lean into the second.'),
    ('Where the Lanterns Go', 'velvet', 0, 74, 'Minor', 35, 1.15, .82, 1.37, -18,
     dict(reverb=.38, decay_seconds=5.8, delay=.17, feedback=.3, delay_ms=608,
          bloom=.43, prism=.19, drift=.16, tone_hz=5600, echo_pattern='cascade',
          lantern_mix=.24, lantern_ms=1010, chorus_mix=.15),
     'harp', 'Violas / harp replies / distant light',
     'Offer a few short notes and leave space for the harp.'),
    ('The Sleeping Orchard', 'sanctuary', 1, 82, 'Major pentatonic', 8., .88, 1.11, 1.69, -18,
     dict(reverb=.39, decay_seconds=5.8, delay=.21, feedback=.32, delay_ms=549,
          bloom=.47, prism=.27, drift=.2, tone_hz=5650, tremolo_depth=.13,
          tremolo_hz=.68, tremolo_stereo=.7, cathedral_mix=.32, cathedral_seconds=11.7),
     'pizz', 'Pipe organ / pizzicato / a hushed waltz',
     'Play a little waltz. A quiet string band grows in three.'),
    ("Angler's Last Descent", 'undertow', 2, 70, 'Minor pentatonic', 19, 1.35, .81, 1.41, -18,
     dict(reverb=.44, decay_seconds=6.4, delay=.23, feedback=.40, delay_ms=643,
          bloom=.49, reverse=.25, prism=.17, drift=.22, tone_hz=3900,
          echo_pattern='orbit', lantern_mix=.15, lantern_ms=1190, cathedral_mix=.30,
          cathedral_seconds=13.5),
     'handpan', 'Flute / deep strings / a slow tide in six',
     'Leave room for a handpan and shell rhythm below your melody.'),
)


def horizon_presets():
    bases = song_garden_presets()
    result = []
    for i, row in enumerate(_ROOMS):
        name, kind, garden, bpm, scale, attack, speed, tone, depth, gain, space, partner, mood, tip = row
        p = bases[garden].pipeline
        instrument = factory(kind).changed(name=name, room=.055, output_db=gain, brightness=tone,
            mallet=depth, attack_ms=attack, decay=speed)
        settings = dict(RECIPES['Feather Touch'], stereo_spread=.97, delay_duck=.68,
                        delay_right_ratio=1.5, delay_crossfeed=.20, noise_cut_db=-86)
        settings.update(space)
        fx = FXSettings(enabled=True, **settings)
        growing = i >= 6
        duet = replace(p.duet, enabled=partner is not None, instrument=partner or 'harp',
            behavior='Grow a song' if growing else 'Answer me', scale=scale,
            mode='Chords & bass' if growing else 'Countermelody', register='Above' if i==5 else 'Below',
            density=.52, adventure=.19, output_db=-29, bass_db=-33,
            continuation='Until Stop' if growing else '1 bar', seed=6100+i)
        sound = replace(p, name=name, instrument=instrument, effects=fx,
            duet=duet, arp=replace(p.arp, bpm=bpm), drums=replace(p.drums, grow=growing, level_db=-29),
            generative=replace(p.generative, adaptive=growing, predictive=partner is not None,
                predictive_fx=growing, fx_influence=.29, surprise=.09, seed=6100+i))
        result.append(PerformanceScene(name, mood, tip, sound, preview_note=60))
    return tuple(result)
