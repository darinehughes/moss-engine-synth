"""Final listening gain, after all tone/effect processing. No auto normalization.

Stereo-linked, memoryless soft peak guard adds no latency. A 20 ms gain ramp
avoids jumps while moving Volume. Unity is an exact legacy bypass.
"""
import math
import numpy as np
from .engine import PEAK_CEILING,SR

LIMIT=float(np.nextafter(np.float32(PEAK_CEILING),np.float32(0)))


def checked_gain(db):
    if type(db) not in (int,float) or not math.isfinite(db) or not -48<=db<=18:
        raise ValueError('Listening level must be between -48 and +18 dB.')
    return float(db)


class ListeningOutput:
    def __init__(self,db=0):
        self.gain=self.target=10**(checked_gain(db)/20)
        self.remaining=0;self.step=0.
        self.limited=False

    def set_gain(self,db):
        target=10**(checked_gain(db)/20)
        if target!=self.target:
            self.target=target;self.remaining=round(.02*SR)
            self.step=(target-self.gain)/self.remaining

    def process(self,audio):
        source=np.asarray(audio)
        if source.ndim!=2 or source.shape[1]!=2 or source.dtype.kind!='f' or not np.isfinite(source).all():
            raise ValueError('Listening output needs finite stereo frames.')
        self.limited=False
        if self.target==1 and not self.remaining:return source.copy()
        count=min(len(source),self.remaining)
        gains=np.full(len(source),self.target)
        if count:
            gains[:count]=self.gain+self.step*np.arange(1,count+1)
            self.remaining-=count;self.gain=self.target if not self.remaining else gains[count-1]
        out=source.astype(np.float64)*gains[:,None]
        peak=np.max(abs(out),axis=1);knee=LIMIT*.8;active=peak>knee
        if np.any(active):
            self.limited=True
            ceiling=knee+(LIMIT-knee)*(-np.expm1(-(peak[active]-knee)/(LIMIT-knee)))
            out[active]*=(ceiling/peak[active])[:,None]
        return np.clip(out,-LIMIT,LIMIT).astype(np.float32)
