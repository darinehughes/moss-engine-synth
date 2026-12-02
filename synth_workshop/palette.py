"""Original additive voices, shared by live and offline renderers at 48 kHz.

Finite partials are omitted above Nyquist. No samples, randomness, device access
or block-local oscillator phase. The existing four voices remain untouched.
"""
import numpy as np


def palette_voice(preset, t, frequency, phase=.4, *, phase_time=None):
    osc_t=t if phase_time is None else phase_time
    y = np.zeros_like(t)
    if preset.instrument == 'pluck':
        modes = ((1, 1, 1.5), (2, .38, .8), (3, .20, .4),
                 (4, .09, .22), (5, .04, .13), (7, .015, .08))
    elif preset.instrument == 'bass':
        modes = ((1, 1, 2.8), (2, .20, .7), (3, .08, .3), (4, .025, .15))
    elif preset.instrument == 'reed':
        modes = ((1, 1, 5), (3, .27, 4), (5, .11, 3), (7, .045, 2), (9, .02, 1))
    else:
        raise ValueError('Unknown palette voice.')
    for ratio, amplitude, decay in modes:
        if frequency*ratio >= 24000:
            continue
        color = 1 if ratio == 1 else preset.brightness
        # Mallet doubles as articulation: upper partials decay more quickly.
        articulation = 1 if ratio == 1 else .65 + .35*preset.mallet
        y += amplitude*color*np.sin(2*np.pi*frequency*ratio*osc_t+phase) * np.exp(
            -t*articulation/(decay*preset.decay))
    if preset.instrument == 'reed':
        y *= .94 + .06*np.sin(2*np.pi*.73*t)
    y *= (1-np.exp(-t/(preset.attack_ms/1000)))
    # Fixed normalization preserves playing dynamics and headroom.
    return y / (1 + 2*sum(mode[1] for mode in modes[1:]))
