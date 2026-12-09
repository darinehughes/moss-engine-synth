"""Small immutable rhythm vocabularies for the existing Song Garden clock.

Positions are eighth notes, gates are quarter notes. No extra transport, voice,
random generator, model training or sample loading. Old gardens use no profile.
"""
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class JamStyle:
    ticks: int
    chords: tuple
    bass: tuple
    bass_degrees: tuple
    chord_gate: float
    bass_gate: float
    foundation: tuple = (0, 1, 3)
    seventh: bool = False
    vamp: bool = False

    def slots(self, name, ticks):
        return tuple(dict.fromkeys(min(ticks-1,round(n*ticks/self.ticks)) for n in getattr(self,name)))


JAM_STYLES = MappingProxyType({
    'Jazz waltz': JamStyle(6,(0,3,5),(0,2,4),(0,1,2),.65,.8,(0,1,3,4),True),
    'Dub yard': JamStyle(8,(1,3,5,7),(0,3,4,6),(0,2,0,1),.16,.8,(0,1,3),False,True),
    'Bossa circle': JamStyle(8,(0,3,4,7),(0,2,4,6),(0,2,0,2),.36,.72,(0,1,3),True),
    'Afrobeat circle': JamStyle(8,(1,2,5,7),(0,2,3,5,7),(0,0,2,0,1),.18,.34,(0,1,3,5,6),False,True),
    'Six-eight circle': JamStyle(6,(0,2,3,5),(0,3),(0,2),.26,1.,(0,3,5,6),False,True),
    'Seven-step dance': JamStyle(7,(1,3,5,6),(0,2,4),(0,2,0),.25,.65,(0,1,3),False,True),
    'Desert blues': JamStyle(6,(0,2,4,5),(0,3,5),(0,2,0),.3,.8,(0,1,3,5),False,True),
    'House circle': JamStyle(8,(1,3,5,7),(0,2,4,6),(0,0,2,1),.24,.38,(0,1,2,3,4)),
})
GROWING_BEHAVIORS = frozenset(('Grow a song', *JAM_STYLES))


def style_for(behavior):
    return JAM_STYLES.get(behavior)
