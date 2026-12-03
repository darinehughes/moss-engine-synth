"""A reversible musical journey from a stable authored sound.

Pure UI-side mapping into existing validated settings. Echo clocks, compressor,
output gains, instruments, key, tempo, transport and learning history stay put.
The existing processors smooth continuous changes; no audio work happens here.
"""
from dataclasses import replace
import math
from .effects import FXSettings
from .generative import GenerativeSettings
from .duet import DuetSettings


STOPS = ('Hearth', 'Wander', 'Wild', 'Otherworldly')


def stage(amount):
    return STOPS[min(3, int(amount*3+.5))]


def journey(base, amount):
    if (type(amount) not in (int,float) or not math.isfinite(amount)
            or not 0 <= amount <= 1):
        raise ValueError('Get MESI must be between 0 and 1.')
    if (type(base) is not tuple or len(base)!=3 or not all(
            isinstance(v,c) for v,c in zip(base,(FXSettings,GenerativeSettings,DuetSettings)))):
        raise ValueError('Expected effects, generative and companion settings.')
    if amount == 0:
        return base
    fx, gen, duet = base
    # Early motion brings width and air; the far end adds surreal trails.
    # Smoothstep joins the anchors without discrete recipe or time changes.
    def rise(start, end):
        x = max(0.,min(1.,(amount-start)/(end-start)))
        return x*x*(3-2*x)
    air, wild, dream = rise(0,1), rise(.25,1), rise(.55,1)
    changes = {}
    def lift(name, target, strength):
        value = getattr(fx,name)
        ceiling = {'reverb':.60,'delay':.40,'fold_mix':.18}.get(name,.85)
        destination = max(value,min(ceiling,max(target,value+.15*ceiling)))
        changes[name] = value + (destination-value)*strength
    if not gen.lock_reverb:
        for name,target,strength in (
            ('reverb',.42,air),('bloom',.45,air),('cathedral_mix',.35,air),
            ('reverse',.4,dream),('prism',.35,dream),('mist',.22,wild)):
            lift(name,target,strength)
    if not gen.lock_delay:
        for name,target,strength in (
            ('delay',.28,air),('delay_duck',.55,air),('lantern_mix',.32,wild)):
            lift(name,target,strength)
    if not gen.lock_tone:
        for name,target,strength in (
            ('chorus_mix',.35,air),('willies_mix',.3,wild),('fold_mix',.1,wild)):
            lift(name,target,strength)
    # Never enable a bypassed rack merely because a fully locked journey moved.
    edited = any(getattr(fx,k)!=v for k,v in changes.items())
    effects = replace(fx, enabled=fx.enabled or edited, **changes)
    generated = replace(gen, adaptive=gen.adaptive or edited,
                        predictive_fx=gen.predictive_fx or edited,
                        predictive=gen.predictive or duet.enabled,
                        fx_influence=gen.fx_influence+(max(gen.fx_influence,.65)-gen.fx_influence)*air,
                        surprise=gen.surprise+(max(gen.surprise,.6)-gen.surprise)*wild)
    companion = replace(duet,
                        density=duet.density+(max(duet.density,.96)-duet.density)*air,
                        adventure=duet.adventure+(max(duet.adventure,.75)-duet.adventure)*wild) if duet.enabled else duet
    return effects, generated, companion
