"""Growing Broken Choir grooves, driven by Backing's exact eighth-note clock.

One pending swung sixteenth; no independent transport, threads, I/O or learning.
The bank is prepared before rendering. Pattern and mix edits come from the same
bounded command queue as the other live instrument settings.
"""
from .drums import DrumBank,DrumPattern
from .song_garden import stage_for
from .time_signatures import checked_meter
from .groove_memory import GrooveMemory
from .jam_styles import PHRASING, style_for


class GardenRhythm:
    def __init__(self):
        self.bank=DrumBank();self.pattern=DrumPattern()
        self.next=None;self.pending=None;self.step=-1
        self.performance=GrooveMemory();self.predictive=False
        self.motion=(0.,0.,0.,0,False)
        self.band_leading=False
        self.style=None
        self.phrasing=None
        self.section=''

    def configure(self,pattern):
        self.pattern=pattern;self.bank.configure_mix(pattern)
        if not pattern.grow:self.finish()

    def finish(self):
        self.next=self.pending=None;self.step=-1

    def panic(self):
        self.finish();self.bank.panic()
        self.performance.reset();self.predictive=False
        self.motion=(0.,0.,0.,0,False)
        self.band_leading=False
        self.style=None
        self.phrasing=None
        self.section=''

    def tempo(self,clock,old,new):
        if self.next is not None:
            self.next=clock+max(0,round((self.next-clock)*old/new))
            if self.pending is not None:
                self.pending=(*self.pending[:-2],self.next,self.pending[-1]*old/new)

    def tick(self,backing,beat,held=(),step_frames=None):
        self.style=style_for(backing.settings.behavior)
        self.phrasing=PHRASING.get(backing.settings.behavior)
        self.section=backing.form.section
        self.band_leading=backing.handoff.phase=='leading'
        ticks=sum(checked_meter(backing._meter).bass_groups)
        self.performance.update(backing._clock,beat,ticks*.5,held)
        age=(backing._clock-backing._last_input)/beat if backing._last_input is not None else 0.
        self.motion=(self.performance.investment,age,backing._clock/beat,len(self.performance.onsets),bool(held))
        self.predictive=backing._plan is not None and any(backing._plan.use)
        if not self.pattern.grow:return
        bar,position=divmod(backing._index,ticks)
        busy=sum(frame>backing._clock-round(beat) for frame,_ in self.performance.onsets)>=3
        velocity=self.performance.velocity if self.performance.supporting or self.performance.engaged else backing._velocity
        context=(bar,position*2,ticks*2,busy,velocity,backing.settings.density,backing._clock,beat)
        step=backing._index*2
        self.hit_step(step,*context)
        # Keep the intervening sixteenth inside the actual long/short eighth.
        # An unswung count retains the original fractional-beat rounding.
        span=step_frames if step_frames and step_frames!=round(beat*.5) else .5*beat
        self.next=backing._clock+max(1,round(.5*span*(1+self.pattern.swing)))
        self.pending=(step+1,bar,position*2+1,ticks*2,busy,velocity,backing.settings.density,self.next,beat)

    def due(self,clock):
        if self.next is not None and clock>=self.next:
            pending=self.pending;self.finish()
            if self.pattern.grow:self.hit_step(*pending)

    def hit_step(self,index,bar,position,steps,busy,velocity,density,frame,beat):
        stage=stage_for(bar,self.section);cycle=bar%8;p=self.pattern
        self.step=index%len(p.tracks[0])
        if self.section=='Final chord' and position:return
        levels=(.34,.62,.95,.42)
        support=self.performance.supporting or self.performance.engaged or self.band_leading
        level=levels[stage]
        # The programmed groove opens gradually. The last bar has no kick or
        # backbeat, making the return to the opening texture audible.
        if stage==0:allowed={3} if position>=steps//2 and position%4==0 else set()
        elif stage==1:allowed={0,3} if cycle==1 else {0,1,3}
        elif stage==2:allowed=set(range(7))
        else:allowed={0,3,6} if cycle==6 else {3,6}
        if support and stage!=2:
            allowed={0,1,3};level=max(level,.95)
            if self.performance.energy>=.65:allowed=set(range(7))
        if self.style is not None:
            # Enter an audible circle on the first played note. Its defining
            # pattern survives quiet bars; secondary percussion grows around it.
            allowed=set(range(7)) if stage==2 or support and self.performance.energy>=.65 else set(self.style.foundation)
            level=max(level,.72 if stage==3 else .68)
        hits={lane:row[index%len(row)] for lane,row in enumerate(p.tracks) if lane in allowed}
        # Repetition is commitment even at a soft touch. Develop populated lanes
        # with real notes instead of enabling empty lanes or merely turning up.
        investment=self.performance.investment
        def add(lane,value):
            if any(p.tracks[lane]) and not p.muted[lane]:hits[lane]=max(hits.get(lane,0),value)
        if (self.phrasing and bar%2 and density>=.35
                and self.section not in ('Breakdown','Outro','Final chord')):
            for lane,slot,velocity_hint in self.phrasing.ornaments:
                if position==round(slot*steps/(2*self.style.ticks)):
                    add(lane,velocity_hint)
        if self.style is None and support and self.performance.active and density>=.35:
            if investment>.3 and position%4==3:add(3,45)
            if investment>.65 and position%4==1 and bar%2:add(3,55)
            if investment>.65 and position==steps-3 and bar%2:add(1,42)
            if investment>.8 and position==steps-2 and bar%2:add(0,62)
        if self.style is None and stage==1 and not support and position%4:hits.pop(3,None)
        if self.style is None and stage==3 and not support:
            if position!=0:hits.pop(0,None);hits.pop(6,None)
            if position%4:hits.pop(3,None)
        # Busy playing NEVER deletes programmed kick, backbeat or hat hits.
        # Prediction only governs optional ornaments, not the core transport.
        space=self.performance.space_at(frame,beat) if self.predictive else not busy
        # A short pickup at the end of Bloom, using an already populated lane.
        # Clearing a pattern really means silence; mute flags also govern fills.
        fill_bar=cycle==5 or (self.predictive and self.performance.energy>=.75 and cycle in (3,4))
        if stage==2 and fill_bar and position>=steps-2 and space and density>=.5:
            lane=next((i for i in (1,5,3) if any(p.tracks[i]) and not p.muted[i]),None)
            if lane is not None:hits[lane]=max(hits.get(lane,0),48 if position==steps-2 else 64)
        touch=.65+.35*velocity/127
        amount=.65+.35*density
        for lane,value in hits.items():
            if value:
                self.bank.hit(lane,max(1,min(110,round(value*level*touch*amount*(1+.22*self.performance.energy)))))

    def render(self,frames):
        if not self.bank.voices and not self.bank.gain_remaining:
            self.bank.capture_frame+=frames
            return None
        return self.bank.render(frames)
