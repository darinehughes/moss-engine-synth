"""Growing Broken Choir grooves, driven by Backing's exact eighth-note clock.

One pending swung sixteenth; no independent transport, threads, I/O or learning.
The bank is prepared before rendering. Pattern and mix edits come from the same
bounded command queue as the other live instrument settings.
"""
from .drums import DrumBank,DrumPattern
from .song_garden import stage_for
from .time_signatures import checked_meter


class GardenRhythm:
    def __init__(self):
        self.bank=DrumBank();self.pattern=DrumPattern()
        self.next=None;self.pending=None;self.step=-1

    def configure(self,pattern):
        self.pattern=pattern;self.bank.configure_mix(pattern)
        if not pattern.grow:self.finish()

    def finish(self):
        self.next=self.pending=None;self.step=-1

    def panic(self):
        self.finish();self.bank.panic()

    def tempo(self,clock,old,new):
        if self.next is not None:self.next=clock+max(1,round((self.next-clock)*old/new))

    def tick(self,backing,beat):
        if not self.pattern.grow:return
        ticks=sum(checked_meter(backing._meter).bass_groups)
        bar,position=divmod(backing._index,ticks)
        busy=sum(frame>backing._clock-round(beat) for _,_,frame in backing.phrase)>=3
        context=(bar,position*2,ticks*2,busy,backing._velocity,backing.settings.density)
        step=backing._index*2
        self.hit_step(step,*context)
        self.pending=(step+1,bar,position*2+1,ticks*2,busy,backing._velocity,backing.settings.density)
        self.next=backing._clock+max(1,round(.25*beat*(1+self.pattern.swing)))

    def due(self,clock):
        if self.next is not None and clock>=self.next:
            pending=self.pending;self.finish()
            if self.pattern.grow:self.hit_step(*pending)

    def hit_step(self,index,bar,position,steps,busy,velocity,density):
        stage=stage_for(bar);cycle=bar%8;p=self.pattern
        self.step=index%len(p.tracks[0])
        levels=(.34,.62,.95,.42)
        # The programmed groove opens gradually. The last bar has no kick or
        # backbeat, making the return to the opening texture audible.
        if stage==0:allowed={3} if position>=steps//2 and position%4==0 else set()
        elif stage==1:allowed={0,3} if cycle==1 else {0,1,3}
        elif stage==2:allowed=set(range(7))
        else:allowed={0,3,6} if cycle==6 else {3,6}
        hits={lane:row[index%len(row)] for lane,row in enumerate(p.tracks) if lane in allowed}
        if stage==1 and position%4:hits.pop(3,None)
        if stage==3:
            if position!=0:hits.pop(0,None);hits.pop(6,None)
            if position%4:hits.pop(3,None)
        if busy:
            # Preserve the pulse but leave space around a busy human phrase.
            hits={lane:v for lane,v in hits.items() if lane==0 or (lane==1 and position%4==0) or (lane==3 and position%4==0)}
        # A short pickup at the end of Bloom, using an already populated lane.
        # Clearing a pattern really means silence; mute flags also govern fills.
        if stage==2 and cycle==5 and position>=steps-2 and not busy and density>=.5:
            lane=next((i for i in (1,5,3) if any(p.tracks[i]) and not p.muted[i]),None)
            if lane is not None:hits[lane]=max(hits.get(lane,0),48 if position==steps-2 else 64)
        touch=.65+.35*velocity/127
        amount=.65+.35*density
        for lane,value in hits.items():
            if value:
                self.bank.hit(lane,max(1,min(110,round(value*levels[stage]*touch*amount))))

    def render(self,frames):
        if not self.bank.voices and not self.bank.gain_remaining:
            self.bank.capture_frame+=frames
            return None
        return self.bank.render(frames)
