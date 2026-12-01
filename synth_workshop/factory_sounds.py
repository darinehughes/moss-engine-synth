"""Original MES showcase sounds. No user files, recordings, devices or autoplay.

Every call constructs fresh validated pipelines, including detached model data.
Saving an edited copy can never overwrite these recoverable factory definitions.
"""
from dataclasses import dataclass
from collections import Counter

from .effects import FXSettings
from .generative import GenerativeSettings
from .midi_runtime import ArpSettings
from .pipeline import Pipeline
from .presets import factory
from .sequencer import SequencePattern, Step
from .duet import DuetSettings
from .lore_ui import SOUND_NAMES


DEFAULT_SOUND_HINT = 'Choose a Factory sound to explore, or Save sound to keep your own complete setup.'


@dataclass(frozen=True)
class FactorySound:
    pipeline: Pipeline
    description: str
    play_tip: str

    @property
    def label(self):
        return 'Factory: ' + SOUND_NAMES[self.pipeline.name]

    @property
    def hint(self):
        return self.description + ' ' + self.play_tip + ' Original preset: ' + self.pipeline.name + '.'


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
           generative=None, sequence=None, demo_model=False, model=None, duet=None):
    preset = factory(instrument).changed(**(voice or {}))
    model = model if model is not None else _demo_model() if demo_model else {
        'version': 2, 'notes_seen': 0, 'counts': [], 'motifs': [], 'context': None}
    return FactorySound(Pipeline(name, preset, fx or FXSettings(), arp or ArpSettings(),
                        generative or GenerativeSettings(), model, sequence or SequencePattern(), duet or DuetSettings()),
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
    ) + improvisation_sounds() + duet_sounds() + backing_sounds()


def _contour_model(contour):
    """Original cyclic interval/rhythm sketches with modest, replaceable evidence."""
    counts = Counter(contour)
    pairs = Counter((*a, *b) for a,b in zip(contour, contour[1:]+contour[:1]))
    return {'version': 2, 'notes_seen': 4*len(contour)+1,
            'counts': [{'interval': key[0], 'rhythm': key[1], 'count': 4*value}
                       for key,value in counts.items()],
            'motifs': [[*key, 4*value] for key,value in pairs.items()],
            'context': list(contour[-1])}


def improvisation_sounds():
    """Eight starting personalities; real human notes keep steering the learner.

The arp remains constrained to supplied notes/octaves. Latch is explicit in the
two presets that continue after release; no preset starts itself on loading.
"""
    return (
        _sound('Moss Co-Pilot', 'marimba',
               'Conversational marimba: melodic turns and changing rhythmic lengths.',
               'Hold 3-4 notes, then change the chord or play a short phrase to steer the next variations.',
               voice=dict(decay=.8, brightness=.85, room=.2, output_db=-22),
               fx=FXSettings(enabled=True,reverb=.32,delay=.24,delay_ms=450,feedback=.4,
                             stereo_spread=.7,echo_pattern='cascade',delay_duck=.55,bloom=.2),
               arp=ArpSettings(enabled=True,bpm=100,division='1/8',octaves=2,gate=.58),
               generative=GenerativeSettings(adaptive=True,predictive=True,predictive_fx=True,
                                             arp_influence=1.,surprise=.22,fx_influence=.85,seed=1101),
               model=_contour_model(((4,1.),(3,.5),(-2,.5),(2,1.),(-7,2.)))),
        _sound('Afterglow Reply', 'key',
               'Long tones and quick answering figures on soft keys. Latch is ON.',
               'Tap a chord and release to let it continue; the next chord replaces it. Stop / Esc ends the reply.',
               voice=dict(decay=1.25,brightness=.75,room=.2,output_db=-23),
               fx=FXSettings(enabled=True,reverb=.4,decay_seconds=5,delay=.28,delay_ms=714.29,
                             feedback=.45,tone_hz=3200,stereo_spread=.8,echo_pattern='orbit',delay_duck=.65),
               arp=ArpSettings(enabled=True,bpm=84,division='1/8',octaves=2,gate=.45,latch=True),
               generative=GenerativeSettings(adaptive=True,predictive=True,predictive_fx=True,
                                             arp_influence=.95,surprise=.18,fx_influence=.9,seed=1102),
               model=_contour_model(((0,2.),(3,.5),(4,.5),(-7,2.)))),
        _sound('Prism Flock', 'glass',
               'Fast, three-octave glass flights with shifting note lengths and stereo scatter.',
               'Hold a wide chord around C3-C4, then swap one note at a time to redirect the flock.',
               voice=dict(decay=.55,brightness=1.2,room=.1,output_db=-24),
               fx=FXSettings(enabled=True,reverb=.33,delay=.3,delay_ms=346.15,feedback=.44,
                             tone_hz=6000,stereo_spread=.95,echo_pattern='scatter',drift=.25,delay_duck=.6),
               arp=ArpSettings(enabled=True,bpm=130,division='1/16',octaves=3,gate=.42),
               generative=GenerativeSettings(adaptive=True,predictive=True,predictive_fx=True,
                                             arp_influence=1.,surprise=.48,fx_influence=.9,seed=1103),
               model=_contour_model(((7,.5),(-3,.5),(-4,1.),(12,.5),(-12,2.)))),
        _sound('Root Conversation', 'bass',
               'A bass partner with repeated roots, short leaps and longer held notes.',
               'Hold low root/fifth/octave notes. Change your rhythm and velocity to reshape its answers.',
               voice=dict(attack_ms=7,decay=.7,brightness=.75,room=.1,output_db=-23),
               fx=FXSettings(enabled=True,reverb=.15,decay_seconds=1.6,delay=.18,delay_ms=326.09,
                             feedback=.3,tone_hz=2200,delay_duck=.75,fuzz_mix=.3,fuzz_drive=.5,fuzz_level_db=-10),
               arp=ArpSettings(enabled=True,bpm=92,division='1/8',octaves=1,gate=.62),
               generative=GenerativeSettings(adaptive=True,predictive=True,predictive_fx=True,
                                             arp_influence=.95,surprise=.16,fx_influence=.8,seed=1104),
               model=_contour_model(((0,1.),(7,.5),(-7,.5),(0,2.),(3,1.),(-3,1.)))),
        _sound('Feral Mycelium', 'pluck',
               'Restless fuzz strings with bold interval jumps and unpredictable timing.',
               'Hold a chord and feed it new phrases. Lower Surprise in Generative for a calmer response.',
               voice=dict(decay=.65,brightness=1.15,room=.1,output_db=-24),
               fx=FXSettings(enabled=True,reverb=.28,delay=.3,delay_ms=362.9,feedback=.46,
                             stereo_spread=.9,echo_pattern='scatter',fuzz_mix=.55,fuzz_drive=.7,
                             fuzz_tone_hz=3500,fuzz_level_db=-10,tremolo_depth=.2,tremolo_hz=4.13),
               arp=ArpSettings(enabled=True,bpm=124,division='1/16',octaves=2,gate=.52),
               generative=GenerativeSettings(adaptive=True,predictive=True,predictive_fx=True,
                                             arp_influence=1.,surprise=.62,fx_influence=.95,seed=1105),
               model=_contour_model(((12,.5),(-7,.5),(2,.5),(-7,2.),(5,1.),(-5,.5)))),
        _sound('Patient Ocean', 'pad',
               'Slow evolving pad figures, long notes and deep Bloom. Latch is ON.',
               'Tap a low chord, release and give it time; play a new chord to redirect it. Stop / Esc ends playback.',
               voice=dict(attack_ms=420,decay=1.5,brightness=.65,room=.15,output_db=-23),
               fx=FXSettings(enabled=True,reverb=.52,decay_seconds=7,delay=.22,delay_ms=833.33,
                             feedback=.48,tone_hz=2400,bloom=.65,drift=.55,mist=.35,delay_duck=.55),
               arp=ArpSettings(enabled=True,bpm=72,division='1/4',octaves=2,gate=.9,latch=True),
               generative=GenerativeSettings(adaptive=True,predictive=True,predictive_fx=True,
                                             arp_influence=1.,surprise=.2,fx_influence=.9,seed=1106),
               model=_contour_model(((4,2.),(3,2.),(-2,1.),(-5,2.)))),
        _sound('Listening Room', 'key',
               'You play the melody; predictive space makes room just before an expected note.',
               'Repeat a short phrase at 100 BPM, then pause. Predictive FX is on; Adaptive FX and arp are off.',
               voice=dict(decay=1.35,brightness=.85,room=.15,output_db=-22),
               fx=FXSettings(enabled=True,reverb=.48,decay_seconds=5.5,delay=.33,delay_ms=450,
                             feedback=.43,stereo_spread=.65,bloom=.45,tone_hz=3800),
               arp=ArpSettings(bpm=100),
               generative=GenerativeSettings(predictive_fx=True,fx_influence=1.,seed=1107),
               model=_contour_model(((2,1.),(-2,1.),(0,2.),(2,.5),(-2,.5)))),
        _sound('Future Bloom', 'reed',
               'You play the melody; adaptive ambience and motif forecasts shape its space.',
               'Alternate sparse and busy phrases, then repeat a motif. Watch the forecast in Generative; arp is off.',
               voice=dict(attack_ms=70,decay=1.3,brightness=.9,room=.1,output_db=-23),
               fx=FXSettings(enabled=True,reverb=.48,decay_seconds=6,delay=.3,delay_ms=625,
                             feedback=.48,tone_hz=3300,stereo_spread=.8,echo_pattern='orbit',
                             bloom=.6,drift=.45,mist=.25,delay_duck=.5),
               arp=ArpSettings(bpm=96),
               generative=GenerativeSettings(adaptive=True,predictive_fx=True,fx_influence=1.,seed=1108),
               model=_contour_model(((4,1.),(3,1.),(-7,2.),(0,1.)))),
    )


def duet_sounds():
    return (
        _sound('Wood and Lantern', 'marimba',
               'Duet: your wooden marimba melody with soft keys improvising underneath.',
               'Play a melody in C major; open Duet to change key, partner voice and busyness.',
               voice=dict(output_db=-21,room=.4),
               fx=FXSettings(enabled=True,reverb=.27,delay=.15,delay_ms=375,feedback=.28,delay_duck=.5),
               generative=GenerativeSettings(predictive=True,adaptive=True,predictive_fx=True,arp_influence=.9),
               demo_model=True,duet=DuetSettings(enabled=True,output_db=-24,density=.6)),
        _sound('Glass and Moss', 'glass',
               'Duet: a glass melody with a plucked-string counterline below it.',
               'Play in C minor; the companion leaves space when your melody gets busy. Set your key in Duet.',
               voice=dict(output_db=-22,room=.2,brightness=.9),
               fx=FXSettings(enabled=True,reverb=.35,delay=.23,stereo_spread=.6,echo_pattern='orbit',delay_duck=.6),
               generative=GenerativeSettings(predictive=True,adaptive=True,arp_influence=1.,surprise=.3,seed=1299),
               demo_model=True,duet=DuetSettings(enabled=True,instrument='pluck',scale='Minor pentatonic',density=.65,output_db=-24,seed=1299)),
        _sound('Reed and Tide', 'reed',
               'Duet: your reed melody over a gentle, sparse pad companion.',
               'Play a slow C-major melody. The pad stays below you; adjust key and partner level in Duet.',
               voice=dict(output_db=-21,room=.2),
               fx=FXSettings(enabled=True,reverb=.42,decay_seconds=5,delay=.17,bloom=.3,drift=.2),
               generative=GenerativeSettings(predictive=True,predictive_fx=True,arp_influence=.85,seed=1239),
               demo_model=True,duet=DuetSettings(enabled=True,instrument='pad',density=.35,output_db=-22,seed=1239)),
    )


def backing_sounds():
    return (
        _sound('Lantern Ensemble','marimba',
               'Your marimba melody with warm pad chords and a separate bass part.',
               'Play in C major. Open Duet to change key, chord voice and bass level.',
               voice=dict(output_db=-22,room=.2),
               fx=FXSettings(enabled=True,reverb=.3,delay=.15,delay_duck=.6,bloom=.2),
               generative=GenerativeSettings(predictive=True,predictive_fx=True,arp_influence=.9),
               demo_model=True,duet=DuetSettings(enabled=True,mode='Chords & bass',instrument='pad',
                                              scale='Major',output_db=-29,bass_db=-28,density=.55)),
        _sound('Midnight Ensemble','reed',
               'Your reed melody over minor soft-key chords and an active bass line.',
               'Play in C minor; chords follow your phrase. Lower How busy for fewer bass pickups.',
               voice=dict(output_db=-23,room=.15),
               fx=FXSettings(enabled=True,reverb=.35,delay=.2,delay_duck=.65,echo_pattern='orbit',stereo_spread=.5),
               arp=ArpSettings(bpm=88),
               generative=GenerativeSettings(predictive=True,adaptive=True,predictive_fx=True,arp_influence=.9,seed=1313),
               demo_model=True,duet=DuetSettings(enabled=True,mode='Chords & bass',scale='Minor',
                                              output_db=-27,bass_db=-28,density=.85,adventure=.55,seed=1313)),
    )
