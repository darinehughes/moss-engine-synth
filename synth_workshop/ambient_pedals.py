"""Original wet-only cathedral diffusion and distant scattered lantern echoes.

The damped orthogonal network follows MESI's original Atmosphere topology.
Fixed buffers, bounded blocks, sub-unity feedback; no generated notes or devices.
"""
import numpy as np
from .engine import SR

DEFAULTS={'cathedral_mix':0.,'cathedral_seconds':10.,'lantern_mix':0.,'lantern_ms':900.}
BOUNDS={'cathedral_mix':(0,1),'cathedral_seconds':(3,18),'lantern_mix':(0,1),'lantern_ms':(250,1400)}
_LENGTHS=(8923,10427,12689,15331)
_RATIOS=(.7,1.37,2.11,2.93)
_CHUNK=241


class AmbientPedals:
    def __init__(self,settings,ramp,taps):
        self.lines=[np.zeros(n) for n in _LENGTHS]
        self.diffusers=[np.zeros(n) for n in (379,487)]
        self.damping=np.zeros((7,4));self.history=np.zeros((round(4.2*SR)+1,2))
        self.cathedral=ramp(0);self.lantern=ramp(0);self.clock=0;self.envelope=0.
        self.gains=[ramp(10**(-3*n/SR/settings.cathedral_seconds)) for n in _LENGTHS]
        self.taps=[taps(round(settings.lantern_ms/1000*SR*v)) for v in _RATIOS]
        self.set_settings(settings)

    @property
    def active(self):
        return any(r.target or r.remaining for r in (self.cathedral,self.lantern))

    def set_settings(self,s):
        self.cathedral.set(s.cathedral_mix);self.lantern.set(s.lantern_mix)
        for n,gain in zip(_LENGTHS,self.gains):gain.set(10**(-3*n/SR/s.cathedral_seconds))
        for ratio,tap in zip(_RATIOS,self.taps):tap.set(round(s.lantern_ms/1000*SR*ratio))

    def _cathedral(self,x,pos):
        previous=np.column_stack([line[pos%len(line)] for line in self.lines])
        joined=np.concatenate((self.damping,previous))
        damped=np.column_stack([np.convolve(joined[:,i],np.full(8,.125),'valid') for i in range(4)])
        self.damping[:]=joined[-7:]
        a,b,c,d=damped.T
        feedback=.5*np.column_stack((a+b+c+d,a-b+c-d,a+b-c-d,a-b-c+d))
        injection=.12*np.column_stack((x[:,0],x[:,1],.7*x[:,0]+.3*x[:,1],.3*x[:,0]+.7*x[:,1]))
        for i,(line,gain) in enumerate(zip(self.lines,self.gains)):
            line[pos%len(line)]=injection[:,i]+feedback[:,i]*gain.take(len(x))
        out=.3*np.column_stack((previous[:,0]+previous[:,2],previous[:,1]+previous[:,3]))
        for ch,line in enumerate(self.diffusers):
            indices=pos%len(line);old=line[indices].copy()
            current=old-.65*out[:,ch];line[indices]=out[:,ch]+.65*current;out[:,ch]=current
        return out

    def _lantern(self,x,pos):
        self.history[pos%len(self.history)]=x
        out=np.zeros_like(x)
        for i,(tap,weight) in enumerate(zip(self.taps,(.4,.28,.19,.13))):
            echo=tap.read(self.history,pos)
            out+=weight*(echo[:,::-1] if i%2 else echo)
        decay=np.exp(-np.arange(1,len(x)+1)/(SR*.22))
        envelope=np.maximum(np.maximum.accumulate(np.max(abs(x),axis=1)/decay),self.envelope)*decay
        self.envelope=float(envelope[-1])
        sway=np.sin(2*np.pi*.06*pos/SR)
        out[:,0]*=1-.3*np.maximum(sway,0);out[:,1]*=1-.3*np.maximum(-sway,0)
        return out*(.42/(1+9*envelope))[:,None]

    def process(self,source):
        result=np.zeros_like(source,dtype=np.float64)
        for start in range(0,len(source),_CHUNK):
            x=source[start:start+_CHUNK];pos=self.clock+np.arange(len(x));out=result[start:start+len(x)]
            if self.cathedral.target or self.cathedral.remaining:
                out+=self._cathedral(x,pos)*self.cathedral.take(len(x))[:,None]
                if not self.cathedral.target and not self.cathedral.remaining:
                    for line in self.lines+self.diffusers:line.fill(0)
                    self.damping.fill(0)
            if self.lantern.target or self.lantern.remaining:
                out+=self._lantern(x,pos)*self.lantern.take(len(x))[:,None]
                if not self.lantern.target and not self.lantern.remaining:
                    self.history.fill(0);self.envelope=0.
            self.clock+=len(x)
        return result
