"""Stereo-linked feed-forward compressor; no devices, threads or lookahead.

Original implementation of the standard soft-knee curve and branching attack /
release smoothing in the log-gain domain. Reference: Giannoulis, Massberg & Reiss,
JAES 2012, section 2. https://joshreiss.github.io/documents/2012/
GiannoulisMassbergReiss-dynamicrangecompression-JAES2012.pdf

The audio owner supplies finite stereo chunks (at most 1024 frames), serializes
updates, and applies the final MES peak guard. Shared gain preserves stereo
balance. Parallel dry and wet paths have identical timing. There is no auto gain.
"""
import numpy as np
from .engine import SR

DEFAULTS={'comp_mix':0.,'comp_threshold_db':-36.,'comp_ratio':3.,'comp_attack_ms':5.,
          'comp_release_ms':160.,'comp_knee_db':6.,'comp_makeup_db':0.}
BOUNDS={'comp_mix':(0,1),'comp_threshold_db':(-60,0),'comp_ratio':(1,20),
        'comp_attack_ms':(.2,100),'comp_release_ms':(20,2000),
        'comp_knee_db':(0,24),'comp_makeup_db':(-12,12)}
RECIPES={
    'Feather Touch':dict(comp_mix=.85,comp_threshold_db=-34.,comp_ratio=3.,comp_attack_ms=12.,comp_release_ms=240.,comp_knee_db=12.,comp_makeup_db=6.),
    'Hearth Simmer':dict(comp_mix=1.,comp_threshold_db=-34.,comp_ratio=2.,comp_attack_ms=20.,comp_release_ms=180.,comp_knee_db=9.,comp_makeup_db=2.),
    "Mamalosa's Dream":dict(comp_mix=.8,comp_threshold_db=-38.,comp_ratio=4.,comp_attack_ms=12.,comp_release_ms=350.,comp_knee_db=9.,comp_makeup_db=4.),
    'Bloodclaatt Comp':dict(comp_mix=.65,comp_threshold_db=-42.,comp_ratio=10.,comp_attack_ms=.5,comp_release_ms=100.,comp_knee_db=3.,comp_makeup_db=5.),
}


def reduction_curve(level_db,threshold,ratio,knee):
    """Positive reduction in dB; quadratic knee joins both slopes continuously."""
    over=level_db-threshold
    amount=1-1/ratio
    hard=np.maximum(over,0)*amount
    width=np.maximum(knee,1e-12)
    soft=amount*(over+knee*.5)**2/(2*width)
    return np.where((knee>0)&(abs(over)<=knee*.5),soft,hard)


class Compressor:
    def __init__(self,settings,ramp):
        self.controls={name:ramp(getattr(settings,name)) for name in DEFAULTS}
        self.controls['comp_mix']=ramp(0.)
        self.controls['comp_mix'].set(settings.comp_mix)
        self.envelope=0.
        self.gain_reduction_db=0.

    def set_settings(self,settings):
        for name,control in self.controls.items():control.set(getattr(settings,name))

    def process(self,source):
        count=len(source)
        if not count:return source
        c=self.controls
        if not c['comp_mix'].target and not c['comp_mix'].remaining:
            self.envelope=self.gain_reduction_db=0.
            for control in c.values():
                if control.remaining:control.take(count)
            return source
        values={name:control.take(count) for name,control in c.items()}
        level=20*np.log10(np.maximum(np.max(abs(source),axis=1),1e-12))
        wanted=reduction_curve(level,values['comp_threshold_db'],values['comp_ratio'],values['comp_knee_db'])
        attack=np.exp(-1/(SR*.001*values['comp_attack_ms']))
        release=np.exp(-1/(SR*.001*values['comp_release_ms']))
        reduction=np.empty(count,dtype=np.float64)
        state=self.envelope
        # The recursive state uses one bounded scalar iteration per sample.
        # Coefficients, curve, output and mixing are vectorized outside this loop.
        for i in range(count):
            target=float(wanted[i]);a=float(attack[i] if target>state else release[i])
            state=target+a*(state-target)
            reduction[i]=state
        self.envelope=state
        gain=10**((values['comp_makeup_db']-reduction)/20)
        mix=values['comp_mix']
        # Meter shows compressor reduction before makeup/parallel blending.
        self.gain_reduction_db=float(np.max(reduction)) if np.any(mix) else 0.
        return source*((1-mix)+mix*gain)[:,None]
