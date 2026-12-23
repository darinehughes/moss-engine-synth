"""Two-bar theme handoffs, owned by the existing audio render worker.

Only explicit requests arm a turn. Bounded source gestures become an immutable
phrase; no new transport, voices, threads, I/O or generated-note observations.
"""
from .jam_styles import GROWING_BEHAVIORS
from .riff_memory import RiffMemory
from .engine import SR
from .time_signatures import checked_meter


class BandHandoff:
    def __init__(self):
        self.reset()

    def reset(self):
        self.phase = 'following'
        self.start = None
        self.notes = self.spacing = self.slots = ()
        self.velocity = 72
        self.meter = None
        self.return_riff = RiffMemory()
        self.snapshot = ('following',0)
        self.label = ''
        self.return_until = 0

    def request(self, b, enabled):
        if not enabled:
            if self.phase != 'following':
                self.finish(b, 'Band: following you')
            return True
        if (not b.settings.enabled or b.settings.behavior not in GROWING_BEHAVIORS
                or b.settings.mode!='Chords & bass' or not b.settings.density
                or b._next is None or b.form.ending or len(b.riff.gestures)<2):
            return False
        if self.phase != 'following':
            return True  # Repeated clicks never postpone or extend the turn.
        beat=SR*60/b._bpm
        if b.riff.available(b._clock):
            self.notes,self.spacing=b.riff.notes,b.riff.spacing
        else:
            phrase=tuple(b.riff.gestures)[-8:]
            # An explicit handoff may reuse the last phrase while an Until Stop
            # garden keeps playing. Stop/new-phrase handling owns its lifetime.
            self.notes=tuple(n for n,_ in phrase)
            gaps=tuple(max(.25,min(2.,(c[1]-a[1])/beat)) for a,c in zip(phrase,phrase[1:]))
            self.spacing=(*gaps,gaps[-1])
        self.velocity=max(48,min(100,b._velocity))
        self.meter=b._meter
        self.phase='queued'
        self.snapshot=('queued',2)
        self.label='Band: taking the next bar'
        b.invitation.interrupt()
        return True

    def observe(self, note, frame):
        if self.phase=='leading':
            self.return_riff.observe(note,frame)

    def finish(self, b, label):
        b._release_figures(b)
        b.invitation.interrupt()
        ticks=sum(checked_meter(b._meter).bass_groups)
        b.invitation.next_bar=b._index//ticks+1
        self.reset()
        self.label=label
        self.return_until=b._clock+round(SR*60/b._bpm)
        b._refresh=True

    def tick(self, b, beat, ticks):
        if self.phase=='following':
            if b._clock>=self.return_until:self.label=''
            return
        if self.meter!=b._meter:
            self.finish(b,'Band: following your new meter')
            return
        bar,position=divmod(b._index,ticks)
        if self.phase=='queued' and position==0:
            self.start=bar
            self.phase='leading'
            self.return_riff.reset()
            b._release_figures(b)
            elapsed=0.;slots=[]
            total=max(.25,sum(self.spacing))
            for note,spacing in zip(self.notes,self.spacing):
                slot=min(ticks-1,round(elapsed/total*ticks))
                if not slots or slot!=slots[-1][0]:
                    slots.append((slot,note))
                elapsed+=spacing
            self.slots=tuple(slots)
        if self.phase!='leading':
            return
        self.return_riff.update(b._clock,beat)
        if self.return_riff.following:
            self.finish(b,'Band: following your new riff')
        elif bar-self.start>=2:
            self.finish(b,'Band: your lead again')
        else:
            remaining=2-(bar-self.start)
            self.snapshot=('leading',remaining)
            self.label='Band: carrying your theme' if remaining==2 else 'Band: one more bar, then you'

    def play(self,b,beat,held,ticks):
        if self.phase!='leading':
            return
        position=b._index%ticks
        event=next(((i,note) for i,(slot,note) in enumerate(self.slots) if slot==position),None)
        if event is None:
            return
        index,target=event
        # State the recognizable contour first, then vary its ending.
        octave=12 if max(self.notes)<=72 else 0
        target+=octave
        if b._index//ticks>self.start and index>=max(1,len(self.slots)-2):
            target+=2 if b.settings.adventure>=.5 else -2
        from .backing import PARENT_SCALES
        scale=PARENT_SCALES[b.settings.scale]
        pool=[n for n in range(60,91) if (n-b.settings.key)%12 in scale
              and n not in held and n not in b._voicing]
        if not pool:
            return
        note=min(pool,key=lambda n:(abs(n-target),n))
        if note in b._song_notes:b.synth.note_off(note)
        if len(b._song_notes)>=2:
            oldest=min(b._song_notes,key=b._song_notes.get)
            b.synth.note_off(oldest);del b._song_notes[oldest]
        next_slot=self.slots[index+1][0] if index+1<len(self.slots) else ticks
        duration=round(beat*min(1.5,max(.25,(next_slot-position)*.5*.8)))
        b._song_notes[note]=b._clock+duration
        b._emit(b.synth,note,min(100,round(self.velocity*.9)),duration)
