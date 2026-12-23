"""Five dry instrument buses and one spatial return. All ramps use frame time."""
from dataclasses import dataclass
from math import isfinite
import numpy as np
from .engine import SR

PARTS = ('You', 'Sequence', 'Harmony', 'Bass', 'Drums', 'Space')
STEMS = ('Lead', 'Sequence', 'Harmony', 'Bass', 'Drums')
UNITY = (1.,)*len(PARTS)
FADE = round(.020*SR)


@dataclass(frozen=True)
class BandSettings:
    levels: tuple = UNITY
    follow_tempo: bool = False

    def __post_init__(self):
        if (type(self.levels) is not tuple or len(self.levels)!=len(PARTS)
                or any(type(x) not in (int,float) or not isfinite(x) or not 0<=x<=1 for x in self.levels)
                or type(self.follow_tempo) is not bool):
            raise ValueError('Choose six band levels between zero and one and a tempo mode.')

    @classmethod
    def decode(cls,data):
        if type(data) is not dict or set(data)!={'levels','follow_tempo'} or type(data['levels']) is not list:
            raise ValueError('Incomplete band settings.')
        return cls(tuple(data['levels']), data['follow_tempo'])


class BandMix:
    def __init__(self):
        self.target = self.current = UNITY
        self.ramps = [None]*len(PARTS)
        self.smoothing = [0]*len(PARTS)
        self.last = list(UNITY)
        self.peaks = (0.,)*len(PARTS)
        self._peak = list(self.peaks)
        self.stems = {}
        self.record = True
        self.frames = 0

    def begin(self, frames):
        self.frames = frames
        self.stems = {}
        self._peak = [0.]*len(PARTS)
        levels = self.target
        for i, target in enumerate(levels):
            if target != self.current[i]:
                self.smoothing[i] = FADE
            remaining = self.smoothing[i]
            if remaining:
                n = min(frames,remaining)
                curve = np.full(frames,target,np.float32)
                curve[:n] = self.last[i] + (target-self.last[i])*np.arange(1,n+1)/remaining
                self.last[i] = float(curve[-1])
                self.smoothing[i] -= n
                self.ramps[i] = curve
            else:
                self.ramps[i] = None
        self.current = levels

    def process(self, group, offset, audio):
        if not len(audio) or offset<0 or offset+len(audio)>self.frames:
            return audio
        curve = self.ramps[group]
        level = self.current[group]
        peak = float(np.max(np.abs(audio)))
        if peak and self.record and group<len(STEMS):
            if group not in self.stems:
                self.stems[group] = np.zeros((self.frames,2),np.float32)
            self.stems[group][offset:offset+len(audio)] += audio
        self._peak[group] = max(self._peak[group],peak*level)
        if curve is not None:
            return audio*curve[offset:offset+len(audio),None]
        return audio if level==1 else audio*level

    def finish(self):
        decay = .05**(self.frames/SR)
        self.peaks = tuple(max(old*decay,peak) for old,peak in zip(self.peaks,self._peak))
        self.frames = 0
        return self.stems
