"""Original stereo chorus and ring modulation; fixed memory, no feedback.

Chorus interpolates a short moving delay; ring modulation multiplies by a sine
carrier. Zero mixes preserve the historical signal exactly. The caller owns DSP.
"""
import numpy as np
from .engine import SR

DEFAULTS = dict(chorus_mix=0., chorus_hz=.35, ring_mix=0., ring_hz=110.)
BOUNDS = dict(chorus_mix=(0,1),chorus_hz=(.05,3),ring_mix=(0,1),ring_hz=(20,1600))


class PlayfulPedals:
    def __init__(self, settings, ramp):
        self.controls={k:ramp(v) for k,v in DEFAULTS.items()}
        self.buffer=np.zeros((4096,2),dtype=np.float64)
        self.clock=0;self.chorus_phase=0.;self.ring_phase=0.
        self.set_settings(settings)

    def set_settings(self,settings):
        for name,control in self.controls.items():control.set(getattr(settings,name))

    def process(self,source):
        if not len(source):return source
        output=np.empty_like(source)
        for start in range(0,len(source),256):
            block=source[start:start+256];n=len(block);c=self.controls
            values={k:v.take(n) for k,v in c.items()}
            positions=self.clock+np.arange(n);self.buffer[positions%4096]=block
            phases=self.chorus_phase+np.cumsum(values['chorus_hz'])*2*np.pi/SR
            self.chorus_phase=float(phases[-1]%(2*np.pi))
            if np.any(values['chorus_mix']):
                delayed=np.empty_like(block)
                for ch,offset in ((0,0),(1,np.pi/2)):
                    read=positions-SR*(.012+.004*np.sin(phases+offset))
                    whole=np.floor(read).astype(np.int64);fraction=read-whole
                    delayed[:,ch]=self.buffer[whole%4096,ch]*(1-fraction)+self.buffer[(whole+1)%4096,ch]*fraction
                mix=.5*values['chorus_mix'][:,None]
                block=block*(1-mix)+delayed*mix
            phases=self.ring_phase+np.cumsum(values['ring_hz'])*2*np.pi/SR
            self.ring_phase=float(phases[-1]%(2*np.pi))
            if np.any(values['ring_mix']):
                mix=values['ring_mix'][:,None]
                block=block*((1-mix)+mix*np.sin(phases)[:,None])
            output[start:start+n]=block;self.clock+=n
        return output
