"""Tempo evidence from the player's gestures only, on the existing sample clock."""
from collections import deque
from math import log2
from statistics import median
from .engine import SR


class Pulse:
    """Keep the clock running through rests. Only repeated timing earns a change."""
    def __init__(self):
        self.enabled = False
        self.reset(96.)

    def reset(self, bpm):
        self.bpm = self.base = float(bpm)
        self.last = None
        self.intervals = deque(maxlen=8)
        self.locked = False
        self.target = self.bpm
        self.corrected = None
        self.correction = 0.

    def observe(self, frame):
        if not self.enabled:
            return
        previous = self.last
        if previous is not None and frame - previous < .065 * SR:
            return  # A rolled chord is one pulse observation.
        self.last = frame
        if previous is None:
            return
        delta = (frame - previous) / SR
        if delta > 2.1 or delta < .105:
            self.intervals.clear()
            self.locked = False
            return
        self.intervals.append(delta)
        if len(self.intervals) < 4:
            return
        # Compare quarter/eighth/subdivision hypotheses against the whole
        # recent phrase. Prefer the current pulse when half time is ambiguous.
        gaps = tuple(self.intervals)[-6:]
        subdivisions = (.25, .5, .75, 1., 1.5, 2., 3., 4.)
        candidates = []
        for gap in gaps:
            for factor in (.25, .5, 1., 2.):
                bpm = 60 * factor / gap
                if not 59.5 <= bpm <= 161:
                    continue
                consistent = []
                for interval in gaps:
                    beats = interval * bpm/60
                    division = min(subdivisions, key=lambda d: abs(d-beats))
                    if abs(beats-division) <= .06*division+.018:
                        consistent.append(60*division/interval)
                if len(consistent) >= max(4,len(gaps)-1):
                    estimate = median(consistent)
                    distance=abs(log2(estimate/self.bpm))
                    # Prefer a direct pulse when the half-time alternative is ambiguous.
                    candidates.append((len(consistent), -distance+(.08 if factor==1 else 0.), estimate))
        if not candidates:
            self.locked = False
            return
        estimate = min(160., max(60., max(candidates)[2]))
        self.locked = True
        if abs(estimate-self.bpm) > .65:
            self.target = estimate
        self.bpm += max(-4., min(4., .65*(self.target-self.bpm)))
        if abs(self.target-self.bpm) < .3:
            self.bpm = self.target

    def tempo(self, frame, backing):
        if not self.locked or self.last is None or frame-self.last > 2.1*SR:
            return self.bpm
        # Ease the ensemble into phase without skipping or repeating a hit.
        # Never move a deadline directly, especially the next drum subdivision.
        if backing._next is None:
            return self.bpm
        if self.corrected != self.last:
            self.corrected = self.last
            eighth = SR*30/self.bpm
            offset = (backing.next_bar_frame()-self.last+eighth*.5) % eighth - eighth*.5
            self.correction = max(-.035,min(.035,offset/(8*eighth)))
        return min(160.,max(60.,self.bpm*(1+self.correction)))
