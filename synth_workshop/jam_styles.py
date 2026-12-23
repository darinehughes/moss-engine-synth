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

    def slots(self, name, ticks, alternate=()):
        return tuple(dict.fromkeys(min(ticks-1,round(n*ticks/self.ticks)) for n in (alternate or getattr(self,name))))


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


@dataclass(frozen=True)
class Phrasing:
    # The second bar answers the first. Position units match JamStyle except
    # the percussion ornaments, which live on the editable sixteenth grid.
    changes: tuple
    contrast: tuple
    chords: tuple
    bass: tuple
    ornaments: tuple
    answer: tuple
    swing: float = 0.


PHRASING = MappingProxyType({
    # Turnaround to a ii-V-I, then visit the relative minor. Ease the opening
    # straight count into a two-to-one jazz lilt from the second bar onward.
    'Jazz waltz': Phrasing((0,5,1,4,2,5,1,4),(5,2,1,4),
        (0,2,5),(0,2,4,5),((3,3,40),(1,9,50)),(1,4),1/3),
    # Deep rests leave the offbeat string stabs and delay room to ring.
    'Dub yard': Phrasing((0,0,3,0,0,0,6,0),(3,3,6,0),
        (1,5,7),(0,4,7),((3,11,40),(5,13,44)),(2,6)),
    'Bossa circle': Phrasing((0,0,1,4,2,5,1,4),(3,2,1,4),
        (1,3,6),(0,2,4,6),((1,3,50),(3,11,41)),(2,5,7)),
    'Afrobeat circle': Phrasing((0,0,0,3,0,0,0,0),(3,0,3,0),
        (1,3,4,6),(0,3,5,6,7),((6,2,50),(5,9,44),(6,15,60)),(0,3,6)),
    'Six-eight circle': Phrasing((0,0,3,0,0,5,4,0),(5,3,4,0),
        (1,3,4),(0,3,5),((5,1,46),(6,7,54)),(1,4)),
    'Seven-step dance': Phrasing((0,6,0,4,0,3,4,0),(3,6,4,0),
        (0,3,4,6),(0,2,4,6),((3,3,42),(5,9,61),(1,13,49)),(0,2,4)),
    'Desert blues': Phrasing((0,0,0,6,0,0,3,0),(3,0,6,0),
        (0,1,3,4),(0,2,3),((3,1,46),(5,7,61)),(1,3)),
    'House circle': Phrasing((0,6,3,0,0,6,3,3),(2,6,3,0),
        (1,3,5),(0,2,5,6),((3,7,51),(4,15,52)),(2,4,6)),
})


def tick_frames(role, index, ticks, beat):
    """Swing a pair without adding drift. Preserve the odd last eighth in 7/8."""
    eighth=max(1,round(.5*beat))
    feel=PHRASING.get(role)
    if not feel or not feel.swing or index<ticks:
        return eighth
    position=index%ticks
    if position%2==0 and position+1==ticks:
        return eighth
    offset=round(eighth*feel.swing)
    return eighth-offset if position%2 else eighth+offset
