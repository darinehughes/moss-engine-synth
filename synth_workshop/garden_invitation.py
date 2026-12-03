"""Short musical invitations during a released phrase; bounded sample-clock work.

Uses the existing companion voice, harmony and human note history. No new
transport, learner, threads or audio layers. Generated notes never enter history.
"""
from .engine import SR


class GardenInvitation:
    def __init__(self):self.reset()

    def reset(self):
        self.start=None;self.next_bar=None;self.number=0;self.variant=0
        self.direction=1;self.anchor=67;self.last_note=None;self.label=''
        self.slots=();self.shapes=();self.gap_offers=0

    def interrupt(self):
        self.start=None;self.next_bar=None;self.last_note=None;self.label=''
        self.gap_offers=0

    def update(self,b,beat,held,ticks):
        """Return (occupies upper voice, optional pitch target in scale steps)."""
        bar,position=divmod(b._index,ticks)
        self.label=''
        if held or b._last_input is None:
            self.interrupt();return False,None
        if self.start is None:
            # A chord is one gesture. Require a phrase before answering it;
            # a single-key garden retains its original authored journey.
            gestures=[]
            for note,velocity,frame in b.phrase:
                if not gestures or frame-gestures[-1][2]>.03*SR:
                    gestures.append((note,velocity,frame))
            if len(gestures)<4:return False,None
            gap=max(ticks*.5*beat,1.75*max(b.rhythm.performance.cycle,default=beat))
            if b._clock-b._last_input<gap or position!=0:return False,None
            if self.next_bar is not None and bar<self.next_bar:return False,None
            if self.gap_offers>=3:return False,None
            self.start=bar;self.next_bar=bar+3+(b.settings.seed+gestures[-1][0]+self.number)%3
            self.gap_offers+=1
            self.variant=(b.settings.seed+self.number)%3;self.number+=1
            self.direction=-1 if gestures[-1][0]>gestures[-4][0] else 1
            self.anchor=max(62,min(79,gestures[-1][0]+5));self.last_note=None
            # Transform the player's contour and spacing, not canned melodies.
            fragment=gestures[-4:]
            if b.riff.available(b._clock):
                # Answer the recognized motif, rather than just the last four
                # notes that happened to precede the silence.
                chosen=list(zip(b.riff.notes,b.riff.spacing))[:4]
                frame=0.;fragment=[]
                for note,spacing in chosen:
                    fragment.append((note,b._velocity,frame));frame+=spacing*beat
            intervals=[max(-4,min(4,round((note-fragment[0][0])/2))) for note,_,_ in fragment]
            if self.variant==1:intervals=list(reversed(intervals))
            elif self.variant==2:intervals=[-value for value in intervals]
            if len(set(intervals))==1:intervals[-1]+=self.variant+1
            raw=[round((frame-fragment[0][2])/(.5*beat)) for _,_,frame in fragment]
            span=max(1,raw[-1]);slots=[];shapes=[]
            for offset,value in zip(raw,intervals):
                slot=min(ticks-2,round(offset*(ticks-2)/span))
                if slot not in slots:slots.append(slot);shapes.append(value)
            self.slots,self.shapes=tuple(slots),tuple(shapes)
        elapsed=bar-self.start
        if elapsed==1:
            self.label='Band: your turn';return True,None
        if elapsed>=2 or elapsed<0:
            self.start=None;return False,None
        self.label='Band: offering a new idea'
        # Never more than four notes/bar, with a breath before the next bar.
        slots,shapes=self.slots,self.shapes
        if position not in slots:return True,None
        return True,shapes[slots.index(position)]*self.direction

    def play(self,b,beat,held,steps):
        from .backing import PARENT_SCALES
        scale=PARENT_SCALES[b.settings.scale]
        pool=[n for n in range(60,91) if (n-b.settings.key)%12 in scale]
        anchor=min(range(len(pool)),key=lambda i:abs(pool[i]-self.anchor))
        target=pool[max(0,min(len(pool)-1,anchor+steps))]
        # Strong beats land in the current chord; weak beats may pass through
        # the parent scale. Do not retrigger the sustained companion chord.
        available=[n for n in pool if n not in b._voicing and n not in held
                   and (b._index%2 or n%12 in b._pcs)]
        if not available:return
        note=min(available,key=lambda n:(abs(n-target)+(2 if n==self.last_note else 0),n))
        if note in b._song_notes:b.synth.note_off(note)
        if len(b._song_notes)>=2:
            oldest=min(b._song_notes,key=b._song_notes.get)
            b.synth.note_off(oldest);del b._song_notes[oldest]
        duration=max(1,round(beat*.65));b._song_notes[note]=b._clock+duration
        velocity=max(38,min(76,round(b._velocity*(.66+.12*b.settings.density))))
        b._emit(b.synth,note,velocity,duration);self.last_note=note
