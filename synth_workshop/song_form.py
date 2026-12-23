"""A bounded, session-local form for the growing band.

All decisions run at musical boundaries on Backing's existing sample clock.
The theme holds up to eight source pitches with beat-relative spacing. No audio,
disks, persistent learning or additional voices are involved.
"""
from .backing import PARENT_SCALES


def continuation(gestures,beat):
    """Find a supported next interval even when a phrase moves to a new key.

    Match the last two melodic intervals and their rhythm against earlier
    gestures. Require at least two examples and a strict majority on both
    the following step and its timing. Ambiguity leaves the upper voice free.
    """
    if len(gestures)<8:
        return None
    notes=tuple(gestures)
    def shape(i):
        return (notes[i][0]-notes[i-1][0],notes[i-1][0]-notes[i-2][0])
    def close(x,y):
        return abs(x-y)<=max(.07*beat,.16*y)
    target=shape(-1)
    if target==(0,0):
        return None
    votes=[]
    for i in range(2,len(notes)-1):
        if shape(i)!=target:
            continue
        if all(close(notes[i-j][1]-notes[i-j-1][1],notes[-1-j][1]-notes[-2-j][1])
               for j in (0,1)):
            votes.append((notes[i+1][0]-notes[i][0],notes[i+1][1]-notes[i][1]))
    if len(votes)<2:
        return None
    for interval,gap in reversed(votes):
        if .25*beat<=gap<=2*beat and sum(step==interval and close(t,gap) for step,t in votes)>len(votes)/2:
            return max(0,min(127,notes[-1][0]+interval)),notes[-1][1]+gap
    return None


class SongForm:
    def __init__(self):
        self.reset()

    def reset(self):
        self.section = self.cue = ''
        self.start = 0
        self.theme = self.spacing = ()
        self.confirmed = False
        self.return_notes = ()
        self.ending = False
        self.pickup = None
        self.next_pickup = 0
        self.answered = None
        self.rest_until = 0
        self.evidence_revision = -1
        self.estimate = None
        self.snapshot = ('','')

    def announce(self, cue):
        self.cue = cue
        self.snapshot = (self.section, cue)

    def request_ending(self):
        if not self.ending:
            self.ending = True
            self.announce('Ending next bar')

    def remember(self, b, beat):
        # A repeated figure outranks a provisional first phrase. A serialized
        # handoff has its own snapshot and cannot overwrite the human theme.
        if self.confirmed:
            return
        if b.riff.following:
            self.theme, self.spacing = b.riff.notes, b.riff.spacing
            self.confirmed = True
        elif not self.theme and len(b.riff.gestures) >= 4:
            phrase = tuple(b.riff.gestures)[:4]
            notes = tuple(note for note,_ in phrase)
            if len(set(notes))>1:
                self.theme = notes
                self.spacing = tuple(max(.25,min(2.,(y-x)/beat))
                                     for (_,x),(_,y) in zip(phrase,phrase[1:])) + (.5,)

    def _reprise(self,ticks):
        # Scale the original rhythm into the current meter, keeping one breath
        # before the next downbeat and at most one note per eighth.
        if not self.theme:
            return ()
        elapsed = 0.
        end = max(.25,sum(self.spacing[:-1]))
        result = {}
        for note,gap in zip(self.theme,self.spacing):
            result[round(elapsed/end*(ticks-2))] = note
            elapsed += gap
        return tuple(result.items())

    def begin_bar(self, b, bar, ticks):
        """Return False when the final tonic and its release are complete."""
        if self.ending:
            if self.section == 'Final chord':
                return False
            self.section = 'Final chord' if self.section=='Outro' else 'Outro'
            self.start = bar
            self.announce('Resolving' if self.section=='Outro' else 'Home')
            return True
        pulse = b.rhythm.performance
        driving = pulse.active and (pulse.investment>=.45 or pulse.energy>=.65)
        if bar<8:
            section = 'Intro' if bar<2 else 'Verse' if bar<6 else 'Lift'
        elif bar==8:
            section = 'Chorus'
        elif bar-self.start>=4:
            # A steady active riff earns a full bridge instead of a breakdown.
            # After a rest, invite the musician back with their opening theme.
            if self.section=='Chorus':
                section = 'Bridge' if driving else 'Breakdown'
            elif self.section in ('Bridge','Breakdown'):
                section = 'Return'
            elif self.section=='Return':
                section = 'Verse'
            else:
                section = 'Chorus' if driving or not self.theme else 'Bridge'
        else:
            section = self.section
        if section != self.section or bar == 0:
            self.section = section
            self.start = bar
            self.return_notes = self._reprise(ticks) if section=='Return' else ()
        self.announce('')
        return True

    def degree(self, bar, default, phrasing):
        if self.section == 'Outro':
            return 4
        if self.section == 'Final chord':
            return 0
        if self.section == 'Bridge':
            changes = phrasing.contrast if phrasing else (5,3,0,4)
            return changes[(bar-self.start)%len(changes)]
        if self.section == 'Return' and bar==self.start:
            return 0
        if phrasing:
            return phrasing.changes[bar%len(phrasing.changes)]
        if self.section=='Chorus':
            return (3,0,5,4)[(bar-self.start)%4]
        return default

    def variation(self, b, beat, held, plan, bar, position, chord_slots):
        """Choose one upper reply and leave space for the next source attack.

        A repeated shape suggests the next pitch and onset. If the player
        breaks the cycle we yield immediately. A predicted gap only allows a
        pickup when there is room to complete it before the expected gesture.
        """
        if self.ending or held or b.settings.density<.2:
            return False
        if b._clock<self.rest_until:
            return True
        if self.section=='Return' and bar==self.start and self.return_notes:
            if b._last_input is None or b._clock-b._last_input<beat:
                return False
            for slot,note in self.return_notes:
                if position==slot:
                    octave=12 if max(self.theme)<=72 else 0
                    self.pickup=self.play(b,beat,note+octave,.43,.74)
                    self.announce('Your theme returns')
            return True
        if (not plan or not plan.use or not plan.use[b._index%len(plan.use)]
                or not b.rhythm.performance.supporting or not b.riff.gestures):
            return False
        if self.evidence_revision!=b._source_revision:
            self.evidence_revision=b._source_revision
            self.estimate=continuation(b.riff.gestures,beat)
        last=b.riff.gestures[-1][1]
        if self.estimate:
            next_note,due=self.estimate
        elif b.riff.following:
            next_note=b.riff.notes[0]
            due=last+round(beat*b.riff.spacing[-1])
        else:
            return False
        remaining=(due-b._clock)/beat
        since=(b._clock-last)/beat
        if -.8<=remaining<-.12 and self.answered!=last:
            # In an unbroken stream of eighth notes there is no room for a
            # pickup. If the expected attack never arrives, finish the line
            # once, then leave the full next beat free for the player.
            self.answered=last
            self.pickup=self.play(b,beat,next_note+(12 if next_note<=72 else 0),.55,.7)
            self.rest_until=b._clock+round(1.55*beat)
            self.announce('Answering your pause')
            return True
        if remaining<-.12:
            return False
        b.forecast=next_note
        if (remaining<.24 or since<.22 or position in chord_slots
                or b._clock<self.next_pickup):
            # Reserve the incoming attack, including the lead-in to it.
            return True
        # Contrary motion at a consonant distance from the forecast. Avoid
        # doubling either side of the player's predicted melodic interval.
        direction=-1 if next_note>b._melody else 1
        target=next_note+12+direction*4
        self.pickup=self.play(b,beat,target,min(.55,remaining-.10),.61,
                              exclude=(b._melody%12,next_note%12))
        if self.pickup is not None:
            self.next_pickup=b._clock+round(beat*(2.5-b.settings.density))
            self.announce('Answering between notes')
        return True

    def play(self,b,beat,target,length,strength,exclude=()):
        scale=PARENT_SCALES[b.settings.scale]
        candidates=[n for n in range(60,91) if (n-b.settings.key)%12 in scale
                    and n not in b._voicing and n%12 not in exclude]
        if not candidates:
            return None
        note=min(candidates,key=lambda n:(abs(n-target)+(2 if n%12 not in b._pcs else 0),n))
        if note in b._song_notes:
            b.synth.note_off(note)
        elif len(b._song_notes)>=2:
            oldest=min(b._song_notes,key=b._song_notes.get)
            b.synth.note_off(oldest)
            del b._song_notes[oldest]
        duration=max(1,round(length*beat))
        b._song_notes[note]=b._clock+duration
        b._emit(b.synth,note,max(28,min(84,round(b._velocity*strength))),duration)
        return note

    def interrupt(self,b):
        # An unexpected early onset takes precedence over a speculative pickup.
        if self.pickup in b._song_notes:
            b.synth.note_off(self.pickup)
            del b._song_notes[self.pickup]
        self.pickup=None
        self.rest_until=0
        if self.cue in ('Answering between notes','Your theme returns','Answering your pause'):
            self.announce('')
