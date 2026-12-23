"""Bounded performance timing evidence, separate from the learned pitch model.

Chord tones within 30 ms are one gesture. Repeated inter-onset patterns (one to
four intervals) establish confidence; recent touch and pace drive band energy.
Only source performances are observed, never generated accompaniment.
"""
from collections import deque
import math
from .engine import SR


class GrooveMemory:
    def __init__(self):
        self.touch_reference=72.
        self.reset()

    def reset(self):
        self.onsets=deque(maxlen=32);self.confidence=0.;self.energy=0.;self.investment=0.
        self.supporting=False;self.engaged=False;self.active=False;self.velocity=72.
        self.cycle=();self.updated=None;self.expiry=None;self.label='Growing the song'
        self.beat=None;self.remembered=();self.remembered_at=None;self.remembered_investment=0.
        self.recall_candidate=False;self.recall_used=False;self.returning=False;self.return_until=0

    def observe(self,frame,velocity):
        if self.onsets and self.expiry is not None:
            pause=(max(1.5*self.beat,1.75*max(self.remembered)*self.beat)
                   if self.remembered and self.remembered_investment>=.5 else self.expiry)
            if frame-self.onsets[-1][0]>min(self.expiry,pause):
                # Separate phrases before the rest becomes a bogus rhythmic
                # interval. Keep only a bounded, temporary groove fingerprint.
                self.onsets.clear();self.confidence=0.;self.cycle=()
                self.supporting=self.engaged=self.active=False
                self.recall_candidate=bool(self.remembered and frame-self.remembered_at<=4*self.expiry)
                self.recall_used=False;self.returning=False;self.return_until=0
        if self.onsets and frame-self.onsets[-1][0]<=round(.03*SR):
            old,value=self.onsets[-1];self.onsets[-1]=(old,max(value,velocity))
        else:self.onsets.append((frame,velocity))

    def update(self,clock,beat,bar_beats,held=()):
        self.expiry=2*bar_beats*beat;self.beat=beat
        if self.remembered_at is not None and clock-self.remembered_at>4*self.expiry:
            self.remembered=();self.remembered_at=None;self.remembered_investment=0.;self.recall_candidate=False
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
        original_confidence=self.confidence
        if self.recall_candidate and len(intervals)>=max(2,len(self.remembered)):
            recent=intervals[-6:];size=len(self.remembered)
            phase=next((p for p in range(size) if all(
                abs(value-self.remembered[(p+i)%size]*beat)<=max(.035*SR,.14*self.remembered[(p+i)%size]*beat)
                for i,value in enumerate(recent))),None)
            if phase is None:self.recall_candidate=False
            else:
                self.confidence=max(self.confidence,.85)
                if original_confidence<.8:
                    self.cycle=tuple(self.remembered[(phase+len(recent)+i)%size]*beat for i in range(size))
                if not self.recall_used:
                    self.investment=max(self.investment,.6*self.remembered_investment)
                    self.return_until=clock+2*beat;self.recall_used=True
                if original_confidence>=.8:self.recall_candidate=False
        age=clock-notes[-1][0] if notes else float('inf')
        self.active=bool(held) or age<=max(1.25*beat,1.5*max(self.cycle,default=beat))
        self.supporting=self.confidence>=.8 and age<=2*bar_beats*beat
        # Support an engaged musician even before timing prediction is certain.
        # Loose/syncopated riffs are not an instruction to drop the backbeat.
        enough=len(notes)>=4 or self.recall_used and len(notes)>=3
        self.engaged=enough and (bool(held) or self.active and sum(clock-f<=2*bar_beats*beat for f,_ in notes)>=4)
        recent=notes[-6:]
        self.velocity=sum(v for _,v in recent)/len(recent) if recent else 72.
        # Quarter notes have a pulse; eighths and sixteenths add more drive.
        pace=min(1.,beat/(2.5*sum(intervals[-6:])/len(intervals[-6:]))) if intervals else 0.
        earlier=notes[:-6]
        lift=max(0.,min(1.,(self.velocity-sum(v for _,v in earlier)/len(earlier))/30)) if earlier else 0.
        touch=max(1.,min(127.,self.velocity+.65*(72-self.touch_reference)))
        target=min(1.,.15+.4*pace+.35*touch/127+.1*lift) if self.active and (self.supporting or self.engaged) else 0.
        elapsed=max(0.,(clock-self.updated)/beat) if self.updated is not None else 0.
        self.energy+=(target-self.energy)*(1-math.exp(-elapsed/(1.5 if target>self.energy else 4.)))
        commitment=self.confidence if self.active and self.supporting else .35 if self.engaged else 0.
        self.investment+=(commitment-self.investment)*(1-math.exp(-elapsed/(4 if commitment>self.investment else 8)))
        if original_confidence>=.8 and self.active and notes and age<=self.expiry:
            self.remembered=tuple(v/beat for v in best[1]);self.remembered_at=notes[-1][0]
            self.remembered_investment=self.investment
        self.returning=self.recall_used and self.active and clock<self.return_until
        self.updated=clock
        self.label=('Band: leaning in' if self.energy>=.75 else 'Band: holding your groove') if self.supporting and self.active else (
            'Band: answering your phrase' if self.supporting else 'Growing the song')
        if self.engaged and not self.supporting:self.label='Band: leaning in' if self.energy>=.75 else 'Band: with your playing'
        if self.returning:self.label='Band: back in your groove'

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
