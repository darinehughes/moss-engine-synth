"""Pure Dry/Full wet-strength control for one selected Awesome treatment.

This is not an A/B parameter morph: Compare owns restoring the original pair.
Keeping the candidate's echo times and pattern fixed avoids timing sweeps while
scrubbing. Locks protect automatic recipe edits; this manual overall mix can
scale wet levels even in locked groups. No processor, model, or transport runs.
"""
from dataclasses import replace
import math

from .effects import FXSettings
from .generative import GenerativeSettings


def scale_awesome(pair, amount):
    """Return (FXSettings, GenerativeSettings) at wet strength 0..1.

    Full returns the supplied tuple unchanged. Dry disables the effects and
    zeros reverb, delay, and adaptive FX influence. Other sound parameters and
    all predictive/learning settings survive, including seed, locks and Freeze.
    An explicitly bypassed candidate is never enabled by changing this mix.
    """
    if (type(pair) is not tuple or len(pair) != 2
            or not isinstance(pair[0], FXSettings)
            or not isinstance(pair[1], GenerativeSettings)):
        raise ValueError('Expected an (FXSettings, GenerativeSettings) tuple.')
    if (type(amount) not in (int, float) or not math.isfinite(amount)
            or not 0 <= amount <= 1):
        raise ValueError('Awesome mix must be between 0 and 1.')
    if amount == 1:
        return pair
    effects, generative = pair
    amount = float(amount)
    return (
        replace(effects, enabled=effects.enabled and amount > 0,
                reverb=effects.reverb * amount, delay=effects.delay * amount,
                bloom=effects.bloom * amount, mist=effects.mist * amount,
                reverse=effects.reverse * amount, prism=effects.prism * amount,
                chorus_mix=effects.chorus_mix * amount, ring_mix=effects.ring_mix * amount,
                cathedral_mix=effects.cathedral_mix * amount, lantern_mix=effects.lantern_mix * amount,
                fuzz_mix=effects.fuzz_mix * amount, tremolo_depth=effects.tremolo_depth * amount,
                fold_mix=effects.fold_mix * amount, crumb_mix=effects.crumb_mix * amount,
                willies_mix=effects.willies_mix * amount, comp_mix=effects.comp_mix * amount),
        replace(generative, fx_influence=generative.fx_influence * amount),
    )
