"""Original wavefolding, bit reduction and stereo wandering. No feedback or devices.

All controls use the rack's existing ramps. Zero mixes preserve the input exactly;
each wet path is bounded, silent on silence, and uses fixed-size vector blocks.
"""
import numpy as np
from .engine import SR

DEFAULTS = dict(fold_mix=0., fold_drive=.4, crumb_mix=0., crumb_bits=8.,
                willies_mix=0., willies_hz=.23)
BOUNDS = dict(fold_mix=(0,1), fold_drive=(0,1), crumb_mix=(0,1),
              crumb_bits=(4,16), willies_mix=(0,1), willies_hz=(.05,6))


class LoafianPedals:
    def __init__(self, settings, ramp):
        self.controls = {name:ramp(value) for name,value in DEFAULTS.items()}
        self.phase = 0.
        self.set_settings(settings)

    @property
    def active(self):
        return any(self.controls[name].target or self.controls[name].remaining
                   for name in ('fold_mix','crumb_mix','willies_mix'))

    def set_settings(self, settings):
        for name, control in self.controls.items():
            control.set(getattr(settings,name))

    def process(self, source):
        if not len(source) or not self.active:
            return source
        output = np.empty_like(source)
        for start in range(0,len(source),256):
            block = source[start:start+256]
            n = len(block)
            v = {name:ramp.take(n) for name,ramp in self.controls.items()}
            if np.any(v['fold_mix']):
                # Symmetric triangle fold, bounded at +/- .22 without DC bias.
                drive = 4 + 36*v['fold_drive']
                folded = .22*(2/np.pi)*np.arcsin(np.sin(block*drive[:,None]))
                mix = v['fold_mix'][:,None]
                block = block*(1-mix)+folded*mix
            if np.any(v['crumb_mix']):
                steps = np.exp2(v['crumb_bits']-1)[:,None]
                crushed = np.round(block*steps)/steps
                mix = v['crumb_mix'][:,None]
                block = block*(1-mix)+crushed*mix
            phases = self.phase + np.cumsum(v['willies_hz'])*2*np.pi/SR
            self.phase = float(phases[-1]%(2*np.pi))
            if np.any(v['willies_mix']):
                sway = .49*np.sin(phases)
                gains = np.column_stack((np.sqrt(.5-sway),np.sqrt(.5+sway)))
                mix = v['willies_mix'][:,None]
                block = block*((1-mix)+mix*gains)
            output[start:start+n] = block
        return output
