"""14-bit channel pitch bend with a continuous phase integral at 48 kHz.

Only the serialized render owner advances these clocks. The ramp is analytic,
so changing audio block lengths cannot restart the glide or oscillator phase.
"""
import numpy as np
from .engine import SR

CENTER = 8192
SEMITONES = 2.0
RAMP_FRAMES = round(.010*SR)


def valid_bend(value,channel):
    return type(value) is int and 0<=value<=16383 and type(channel) is int and 0<=channel<16


class PitchWheel:
    def __init__(self):
        self.reset()

    def reset(self):
        self.value=CENTER;self.clock=self.origin=0
        self.area=0.;self.start=self.target=1.;self.active=False

    def _integral(self,position):
        age=position-self.origin
        ramp=np.minimum(age,RAMP_FRAMES)
        return (self.area+self.start*ramp+(self.target-self.start)*ramp*(ramp-1)/(2*RAMP_FRAMES)
                +self.target*np.maximum(age-RAMP_FRAMES,0))

    def set(self,value):
        if value==self.value:return
        area=float(self._integral(self.clock))
        current=self.start+(self.target-self.start)*min((self.clock-self.origin)/RAMP_FRAMES,1.)
        self.area=area;self.origin=self.clock;self.start=current
        distance=value-CENTER
        self.target=2**(SEMITONES*(distance/(8192 if distance<0 else 8191))/12)
        self.value=value;self.active=True

    def curve(self,frames):
        result=self._integral(np.arange(self.clock,self.clock+frames,dtype=np.float64)) if self.active else None
        self.clock+=frames
        return result
