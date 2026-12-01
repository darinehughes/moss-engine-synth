"""Original, immutable starting phrases. Loading changes only the sequence."""
from dataclasses import dataclass
from .sequencer import SequencePattern,Step
from .lore_ui import PATTERN_NAMES


@dataclass(frozen=True)
class PatternEntry:
    name: str
    key: str
    tip: str
    pattern: SequencePattern

    @property
    def label(self):return f'{PATTERN_NAMES[self.name]} / {self.pattern.meter}'

    @property
    def hint(self):return f'{self.key} | {self.pattern.bars} bars | {self.tip}'


def factory_patterns():
    def p(name,key,tip,notes,*,meter='4/4',division='1/8',gate=.7,swing=0,velocities=None):
        velocities=velocities or tuple(88 if i%4==0 else 68 if i%2 else 77 for i in range(len(notes)))
        return PatternEntry(name,key,tip,SequencePattern(tuple(Step(n,v) for n,v in zip(notes,velocities)),division,gate,swing,meter))
    waltz=(92,62,73,61,75,58)*2
    return (
        PatternEntry('Original coastal','C, mixed major/minor','The original phrase remains recoverable.',SequencePattern()),
        p('Lantern Waltz','C major','A lilting melody; try keys or marimba at 90-120 BPM.',
          (60,64,67,64,62,65,60,64,67,72,67,None),meter='3/4',velocities=waltz),
        p('Moonlit Waltz','C minor','Longer notes with space for Duet; try 75-100 BPM.',
          (60,67,63,62,65,67,60,63,70,67,62,None),meter='3/4',division='1/4',gate=.88,
          velocities=(90,65,70,86,62,68,92,64,72,86,65,55)),
        p('Moss Mazurka','D minor','An accent on beat two gives this dance a different weight.',
          (62,65,69,None,65,64,62,69,74,72,69,None),meter='3/4',gate=.52,
          velocities=(76,59,96,55,70,57,78,62,98,59,72,55)),
        p('Glass Carousel','C major','A fast one-bar spiral in three; try glass or plucked strings.',
          (60,64,67,72,76,72,67,64,62,67,64,62),meter='3/4',division='1/16',gate=.43,
          velocities=(94,62,72,61,84,64,75,60,82,63,73,58)),
        p('Harbor Jig','D Dorian','Two dotted-quarter pulses per bar: ONE-two-three FOUR-five-six.',
          (62,65,69,67,65,64,62,69,71,74,72,69),meter='6/8',gate=.6,
          velocities=(94,62,68,86,60,67)*2),
        p('Tidal Lantern','C minor','A spacious 6/8 phrase for pads and soft keys.',
          (60,None,67,63,None,70,65,None,72,67,63,None),meter='6/8',gate=.88,
          velocities=(88,55,65,82,55,68)*2),
        p('Root Pulse','C minor','Syncopated low notes; try the bass voice at 100-130 BPM.',
          (36,None,36,43,None,36,46,43,36,None,39,None,43,46,43,None),division='1/16',gate=.48),
        p('Moss Shuffle','C Dorian','Swing and soft offbeats; try keys or marimba.',
          (60,None,63,67,69,None,67,65,63,60,None,62,65,67,63,None),swing=.28,gate=.56),
        p('Glass Spiral','C major','A bright ascending and falling run for delay experiments.',
          (60,64,67,72,76,79,76,72,67,64,62,67,69,74,72,67),division='1/16',gate=.45),
        p('Quiet Tide','C minor','Sparse quarter notes leave room for long tails and an answering partner.',
          (48,None,None,55,None,58,None,None,60,None,None,58,None,55,None,None),division='1/4',gate=.9),
        p('Five Footsteps','C major','Five quarter-note beats, grouped 3 + 2; try Duet chords and bass.',
          (60,64,67,64,62,65,69,65,67,None,60,64,67,72,71,69,67,65,64,None),meter='5/4',gate=.66,
          velocities=(92,60,72,60,76,62,88,60,74,56)*2),
        p('Seven Fireflies','A minor','Seven eighth notes grouped 2 + 2 + 3; bright accents mark the groups.',
          (69,72,76,72,74,71,67,69,76,79,76,74,72,71),meter='7/8',gate=.6,
          velocities=(94,62,86,61,90,64,67)*2),
    )
