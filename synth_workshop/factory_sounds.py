"""Original MES showcase sounds. No user files, recordings, devices or autoplay.

Every call constructs fresh validated pipelines, including detached model data.
Saving an edited copy can never overwrite these recoverable factory definitions.
"""
from dataclasses import dataclass

from .effects import FXSettings
from .generative import GenerativeSettings
from .midi_runtime import ArpSettings
from .pipeline import Pipeline
from .presets import factory
from .sequencer import SequencePattern, Step


DEFAULT_SOUND_HINT = 'Choose a Factory sound to explore, or Save sound to keep your own complete setup.'


@dataclass(frozen=True)
class FactorySound:
    pipeline: Pipeline
    description: str
    play_tip: str

    @property
    def label(self):
        return 'Factory: ' + self.pipeline.name

    @property
    def hint(self):
        return self.description + ' ' + self.play_tip


def _demo_model():
    # Hand-authored interval/rhythm statistics, not the owner's playing or a
    # claim of training on a recording. Learning remains enabled for new notes.
    return {'version': 2, 'notes_seen': 32,
            'counts': [{'interval': interval, 'rhythm': rhythm, 'count': count}
                       for interval, rhythm, count in ((4, 1., 8), (3, .5, 8), (-7, 2., 8), (0, 1., 7))],
            'motifs': [[4, 1., 3, .5, 8], [3, .5, -7, 2., 8], [-7, 2., 4, 1., 8]],
            'context': [4, 1.]}


def _pattern(notes, *, division='1/16', swing=0., gate=.65):
    return SequencePattern(tuple(Step(note, 82 if i%4==0 else 65 if i%2 else 73)
                                 for i,note in enumerate(notes)), division, gate, swing)


def _sound(name, instrument, description, tip, *, voice=None, fx=None, arp=None,
           generative=None, sequence=None, demo_model=False):
    preset = factory(instrument).changed(**(voice or {}))
    model = _demo_model() if demo_model else {
        'version': 2, 'notes_seen': 0, 'counts': [], 'motifs': [], 'context': None}
    return FactorySound(Pipeline(name, preset, fx or FXSettings(), arp or ArpSettings(),
                        generative or GenerativeSettings(), model, sequence or SequencePattern()),
                        description, tip)


def factory_sounds():
    """A modest, ordered palette of complete sounds across all seven voices."""
    return (
        _sound('Approved Wood', 'marimba',
               'The original warm wooden marimba, dry room taps and fixed -3 dB performance trim.',
               'Play single notes to hear the untouched reference.'),
        _sound('Lantern Keys', 'key',
               'Soft keys with a short room and gentle dotted echoes.',
               'Play a slow chord, then leave a little space.',
               voice=dict(brightness=.8, decay=1.25, room=.45, output_db=-21),
               fx=FXSettings(enabled=True, reverb=.24, decay_seconds=2.3, delay=.16,
                             delay_ms=468.75, feedback=.27, tone_hz=3800, stereo_spread=.35)),
        _sound('Tidal Glass', 'glass',
               'Bright glass with wide, alternating stereo echoes.',
               'Play a short high melody and let its echoes answer.',
               voice=dict(brightness=1.2, decay=1.15, room=.25, output_db=-23),
               fx=FXSettings(enabled=True, reverb=.3, delay=.32, delay_ms=375,
                             feedback=.46, tone_hz=5600, stereo_spread=.85, delay_right_ratio=1.5)),
        _sound('Moss Cathedral', 'pad',
               'A slow pad with deep reverb, Bloom and drifting ambience.',
               'Hold a low chord for several seconds.',
               voice=dict(attack_ms=1800, decay=1.4, brightness=.7, room=.2, output_db=-24),
               fx=FXSettings(enabled=True, reverb=.53, decay_seconds=7, delay=.12,
                             feedback=.35, tone_hz=2600, bloom=.65, drift=.45, mist=.25)),
        _sound('Fuzzwood Strings', 'pluck',
               'Moss strings through warm fuzz and a small echo chamber.',
               'Play short riffs; vary your key velocity.',
               voice=dict(brightness=1.05, decay=.85, room=.2, output_db=-23),
               fx=FXSettings(enabled=True, reverb=.17, decay_seconds=1.8, delay=.13,
                             delay_ms=187.5, feedback=.23, fuzz_mix=.65, fuzz_drive=.72,
                             fuzz_tone_hz=3100, fuzz_level_db=-9)),
        _sound('Root Circuit', 'bass',
               'Rounded bass with dark fuzz and a tight, dry pulse.',
               'Try notes around C2-C3 on your MIDI keyboard.',
               voice=dict(attack_ms=8, decay=.8, brightness=.7, room=0, output_db=-24),
               fx=FXSettings(enabled=True, reverb=.07, decay_seconds=.7, delay=.06,
                             delay_ms=125, feedback=.12, tone_hz=1800, fuzz_mix=.48,
                             fuzz_drive=.6, fuzz_tone_hz=1900, fuzz_level_db=-10)),
        _sound('Breathing Current', 'reed',
               'A soft reed suspended in Mist and a slowly moving stereo space.',
               'Hold a melody note, then release and listen to the tail.',
               voice=dict(attack_ms=95, decay=1.35, brightness=.75, room=.2, output_db=-23),
               fx=FXSettings(enabled=True, reverb=.4, decay_seconds=5, delay=.17,
                             delay_ms=625, feedback=.36, tone_hz=3200, drift=.5, mist=.6,
                             stereo_spread=.45, echo_pattern='orbit')),
        _sound('Firefly Tremolo', 'key',
               'Soft keys pulsing across the stereo field with tremolo.',
               'Hold a chord to hear the left/right movement.',
               voice=dict(decay=1.7, brightness=.9, room=.25, output_db=-21),
               fx=FXSettings(enabled=True, reverb=.23, delay=.1, feedback=.2,
                             tremolo_depth=.76, tremolo_hz=3.2, tremolo_stereo=.85)),
        _sound('Dub Undertow', 'marimba',
               'Dark dub echoes with crossfeed, unequal stereo times and ducking.',
               'Play a busy phrase, then pause to let the echoes rise.',
               voice=dict(brightness=.65, mallet=.85, room=.15, output_db=-22),
               fx=FXSettings(enabled=True, reverb=.3, decay_seconds=4.5, delay=.37,
                             delay_ms=625, feedback=.59, tone_hz=1900, stereo_spread=.9,
                             echo_pattern='dub', delay_right_ratio=1.5, delay_crossfeed=.62,
                             delay_duck=.7, noise_cut_db=-65)),
        _sound('Mycelium Arp', 'pluck',
               'A two-octave climbing arp with cascading delay.',
               'Hold a MIDI chord, or choose Major chord and press Play. Arp is on; latch is off.',
               voice=dict(decay=.65, brightness=1.2, room=.15, output_db=-23),
               fx=FXSettings(enabled=True, reverb=.27, delay=.25, delay_ms=375,
                             feedback=.4, stereo_spread=.75, echo_pattern='cascade'),
               arp=ArpSettings(enabled=True,bpm=120,division='1/16',direction='Up & down',octaves=2,gate=.58)),
        _sound('Oracle Garden', 'glass',
               'Predictive arp with an original demo contour that learns from your notes.',
               'Hold a MIDI chord; play new phrases to steer it. See Generative for the model.',
               voice=dict(decay=.8, brightness=.95, room=.15, output_db=-24),
               fx=FXSettings(enabled=True, reverb=.35, delay=.25, delay_ms=468.75,
                             feedback=.4, stereo_spread=.65, echo_pattern='scatter', drift=.2),
               arp=ArpSettings(enabled=True,bpm=96,division='1/8',octaves=2,gate=.62),
               generative=GenerativeSettings(adaptive=True,predictive=True,predictive_fx=True,
                                             fx_influence=.6,arp_influence=.85,surprise=.28,seed=907),
               demo_model=True),
        _sound('Living Tide', 'reed',
               'Adaptive and predictive FX respond to the way you play; arp stays off.',
               'Repeat a phrase, then change its pace or velocity. Watch Generative as you play.',
               voice=dict(attack_ms=75, brightness=.85, room=.2, output_db=-23),
               fx=FXSettings(enabled=True, reverb=.4, decay_seconds=5.5, delay=.25,
                             delay_ms=500, feedback=.42, tone_hz=3500, bloom=.25, drift=.3),
               generative=GenerativeSettings(adaptive=True,predictive_fx=True,fx_influence=.9,seed=413)),
        _sound('Moss Motor', 'bass',
               'A swung bass sequence with restrained fuzz and a short echo.',
               'Open Sequence and press Play Sequence. Play MIDI over the loop; Stop / Esc ends it.',
               voice=dict(attack_ms=7, decay=.65, brightness=.8, room=.1, output_db=-24),
               fx=FXSettings(enabled=True, reverb=.12, decay_seconds=1.5, delay=.15,
                             delay_ms=288.46, feedback=.25, fuzz_mix=.28, fuzz_drive=.48,
                             fuzz_tone_hz=2200, fuzz_level_db=-10),
               arp=ArpSettings(bpm=104),
               sequence=_pattern((36,None,36,43,None,39,36,None,36,None,46,43,None,39,43,None),
                                 swing=.22,gate=.6)),
        _sound('Glass Constellation', 'glass',
               'A spacious 16-step melody with orbiting echoes, Bloom and Mist.',
               'Open Sequence and press Play Sequence. Try changing a note while it loops.',
               voice=dict(decay=1.15, brightness=.95, room=.2, output_db=-24),
               fx=FXSettings(enabled=True, reverb=.44, decay_seconds=5.7, delay=.27,
                             delay_ms=625, feedback=.43, tone_hz=4700, stereo_spread=.8,
                             echo_pattern='orbit', bloom=.4, drift=.2, mist=.2),
               arp=ArpSettings(bpm=96),
               sequence=_pattern((60,None,67,72,None,75,70,None,63,None,67,74,None,72,67,None),
                                 division='1/8',gate=.72)),
    )
