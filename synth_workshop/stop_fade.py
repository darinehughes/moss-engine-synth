"""Sample-aligned final-mix fade, owned exclusively by the render worker."""
import numpy as np
from .engine import SR


class StopFade:
    def __init__(self):self.reset()

    def reset(self):
        self.position=0;self.length=0;self.start=1.;self.target=1.;self.gain=1.

    @property
    def stopping(self):return self.length>0 and self.target==0.

    def begin(self):
        if self.stopping:return
        self.position=0;self.length=round(1.2*SR);self.start=self.gain;self.target=0.

    def resume(self):
        if not self.stopping and self.gain==1.:return
        self.position=0;self.length=round(.02*SR);self.start=self.gain;self.target=1.

    def process(self,audio):
        if not self.length:return (audio if self.gain==1. else audio*self.gain),False
        positions=np.minimum(np.arange(len(audio))+self.position+1,self.length)
        blend=.5-.5*np.cos(np.pi*positions/self.length)
        gains=self.start+(self.target-self.start)*blend
        result=(audio*gains[:,None]).astype(np.float32)
        self.gain=float(gains[-1]);self.position+=len(audio)
        finished=self.position>=self.length
        stopped=finished and self.target==0.
        if finished:self.length=0
        return result,stopped
