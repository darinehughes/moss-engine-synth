"""Gentle phrase-aware FX targets, calculated off the audio worker.

No new effects are enabled, no tempo taps or gains move, and existing locks win.
Targets derive from the authored base, so experimentation cannot accumulate.
"""
from dataclasses import replace
import math


def explore(target,base,settings,motion):
    investment,age,beat,gestures,held=motion
    if (not base.enabled or not (settings.adaptive or settings.predictive_fx)
            or not settings.fx_influence or gestures<4):return target
    # Space is observable; boredom is not. Wait for a real gap, taper long idle
    # periods, and retain the recognizable sound under an invested performance.
    space=0. if held else min(1.,max(0.,(age-3)/5))*max(0.,min(1.,(48-age)/16))
    playing=max(0.,1-age/3) if not held else 1.
    amount=settings.fx_influence*(.35*investment*playing+.65*space)
    if not amount:return target
    phase=beat/12+settings.seed%7
    colours=(.5+.5*math.sin(phase),.5+.5*math.sin(phase+2.1),.5+.5*math.sin(phase+4.2))
    changes={}
    if not settings.lock_reverb:
        for name,colour in zip(('prism','reverse','bloom'),colours):
            if getattr(base,name)>0:
                changes[name]=min(1.,getattr(target,name)+.45*amount*colour)
    if not settings.lock_tone and base.chorus_mix>0:
        changes['chorus_mix']=min(1.,target.chorus_mix+.25*amount*colours[1])
    if not settings.lock_delay and base.delay>0:
        changes['delay']=min(.5,target.delay+.12*amount*colours[2])
    return replace(target,**changes) if changes else target
