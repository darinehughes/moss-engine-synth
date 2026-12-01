"""Original, deliberately clear lessons, played by the normal live engines."""
from dataclasses import dataclass
from .pipeline import Pipeline
from .presets import factory
from .effects import FXSettings
from .duet import DuetSettings
from .generative import GenerativeSettings
from .midi_runtime import ArpSettings
from .sequencer import SequencePattern,Step


@dataclass(frozen=True)
class DuetExample:
    title: str
    hint: str
    pipeline: Pipeline


def duet_examples():
    blank={'version':2,'notes_seen':0,'counts':[],'motifs':[],'context':None}
    # Hand-authored teaching statistics, not the owner's performance or an
    # assertion that the model knows which note the musician will play.
    rising={'version':2,'notes_seen':33,'counts':[{'interval':5,'rhythm':1.,'count':32}],
            'motifs':[[5,1.,5,1.,31]],'context':[5,1.]}
    def sound(name,voice,notes,duet,model=None):
        return Pipeline(name,factory(voice).changed(room=0,output_db=-20),FXSettings(),ArpSettings(bpm=96),
            GenerativeSettings(predictive=model is not None,arp_influence=1.,surprise=0,seed=1401),
            model or blank,SequencePattern(tuple(Step(n,90) for n in notes),'1/4',.78,0),duet)
    return (
        DuetExample('1. Pip answers / second melody',
            'The low wooden phrase is the lead. A brighter glass line plays above it. '
            'Try Partner only, then Together. Change Activity or Above / Below while it loops.',
            sound('Duet lesson - second melody','marimba',
                  (60,None,64,None,67,65,None,62,60,64,67,None,72,67,64,None),
                  DuetSettings(enabled=True,follow='Sequencer',instrument='glass',register='Above',
                               scale='Major',density=.95,adventure=.4,output_db=-18))),
        DuetExample('2. Hearth band / chords & bass',
            'The high glass phrase is the lead. Soft-key chords and low bass are generated underneath. '
            'Partner only reveals the band. Change the chord voice or key while the phrase plays.',
            sound('Duet lesson - backing band','glass',
                  (72,76,79,76,77,81,84,81,74,77,81,77,79,83,86,83),
                  DuetSettings(enabled=True,follow='Sequencer',mode='Chords & bass',
                               scale='Major',density=.9,adventure=0,output_db=-18,bass_db=-18))),
        DuetExample('3. Night Lens / predictive harmony',
            'The same E repeats. Prediction OFF favors C major; ON uses a prepared +5-semitone model '
            'to favor A minor. Toggle Prediction and listen to the chord. This is a controlled example; '
            'live prediction is an estimate, not knowledge of your next note.',
            sound('Duet lesson - predictive harmony','marimba',(64,)*16,
                  DuetSettings(enabled=True,follow='Sequencer',mode='Chords & bass',
                               scale='Major',density=.5,adventure=1,output_db=-18,bass_db=-21),rising)),
    )
