"""Bounded performance timing evidence, separate from the learned pitch model.

Chord tones within 30 ms are one gesture. Repeated inter-onset patterns (one to
four intervals) establish confidence; recent touch and pace drive band energy.
Only source performances are observed, never generated accompaniment.
"""
from collections import deque
import math
from .engine import SR


class GrooveMemory:
    def __init__(self):self.reset()

    def reset(self):
        self.onsets=deque(maxlen=32);self.confidence=0.;self.energy=0.;self.investment=0.
        self.supporting=False;self.engaged=False;self.active=False;self.velocity=72.
        self.cycle=();self.updated=None;self.expiry=None;self.label='Growing the song'

    def observe(self,frame,velocity):
        if self.onsets and self.expiry is not None and frame-self.onsets[-1][0]>self.expiry:
            self.reset()
        if self.onsets and frame-self.onsets[-1][0]<=round(.03*SR):
            old,value=self.onsets[-1];self.onsets[-1]=(old,max(value,velocity))
        else:self.onsets.append((frame,velocity))

    def update(self,clock,beat,bar_beats,held=()):
        self.expiry=2*bar_beats*beat
        notes=list(self.onsets)[-13:]
        intervals=[b[0]-a[0] for a,b in zip(notes,notes[1:])]
        best=(0.,())
        for size in range(1,5):
            if len(intervals)<max(4,2*size):continue
            pairs=list(zip(intervals[size:],intervals[:-size]))
            score=sum(abs(a-b)<=max(.035*SR,.14*b) and beat*.1<=a<=beat*4 for a,b in pairs)/len(pairs)
            score*=min(1.,len(intervals)/6)
            if score>best[0]:
                cycle=tuple((intervals[-size+i]+intervals[-2*size+i])/2 for i in range(size))
                best=(score,cycle)
        self.confidence,self.cycle=best
        age=clock-notes[-1][0] if notes else float('inf')
        self.active=bool(held) or age<=max(1.25*beat,1.5*max(self.cycle,default=beat))
        self.supporting=self.confidence>=.8 and age<=2*bar_beats*beat
        # Support an engaged musician even before timing prediction is certain.
        # Loose/syncopated riffs are not an instruction to drop the backbeat.
        self.engaged=len(notes)>=4 and (bool(held) or self.active and sum(clock-f<=2*bar_beats*beat for f,_ in notes)>=4)
        recent=notes[-6:]
        self.velocity=sum(v for _,v in recent)/len(recent) if recent else 72.
        # Quarter notes have a pulse; eighths and sixteenths add more drive.
        pace=min(1.,beat/(2.5*sum(intervals[-6:])/len(intervals[-6:]))) if intervals else 0.
        earlier=notes[:-6]
        lift=max(0.,min(1.,(self.velocity-sum(v for _,v in earlier)/len(earlier))/30)) if earlier else 0.
        target=min(1.,.15+.4*pace+.35*self.velocity/127+.1*lift) if self.active and (self.supporting or self.engaged) else 0.
        elapsed=max(0.,(clock-self.updated)/beat) if self.updated is not None else 0.
        self.energy+=(target-self.energy)*(1-math.exp(-elapsed/(1.5 if target>self.energy else 4.)))
        commitment=self.confidence if self.active and self.supporting else .35 if self.engaged else 0.
        self.investment+=(commitment-self.investment)*(1-math.exp(-elapsed/(4 if commitment>self.investment else 8)))
        self.updated=clock
        self.label=('Band: leaning in' if self.energy>=.75 else 'Band: holding your groove') if self.supporting and self.active else (
            'Band: answering your phrase' if self.supporting else 'Growing the song')
        if self.engaged and not self.supporting:self.label='Band: leaning in' if self.energy>=.75 else 'Band: with your playing'

    def space_at(self,frame,beat):
        """Predict an opening for an ornament, without moving the core beat."""
        if not self.onsets:return True
        last=self.onsets[-1][0];window=.18*beat
        if abs(frame-last)<window:return False
        if not self.active or self.confidence<.8 or not self.cycle:return frame-last>beat
        expected=last
        for index in range(32):
            expected+=self.cycle[index%len(self.cycle)]
            if abs(expected-frame)<window:return False
            if expected>frame+window:return True
        return False
