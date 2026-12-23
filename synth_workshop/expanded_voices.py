"""Expanded instruments shared by live notes and offline export.

No I/O, random state, or block-relative phase during rendering. Harmonic oscillators are
limited below Nyquist with headroom for the existing two-semitone pitch wheel.
Time and integrated pitch time are separate: bending never restarts articulation.
The travelling players include two preloaded acoustic string multisamples.
"""
import numpy as np
from .travelling_voices import PLAYERS, HELD, player_voice
from .horizon_voice import HORIZONS

VOICES = {
    'tine': ("Bram's electric tines", 4.),
    'organ': ('Sacred Riddim organ', 6.),
    'choir': ('Broken Choir vowels', 240.),
    'bowed': ('Voyager bowed strings', 160.),
    'brass': ('Utgrad brass', 38.),
    'pulse': ('Night Lens pulse', 8.),
}
VOICES.update({kind: (name,attack) for kind,(name,attack,_,_) in PLAYERS.items()})
SUSTAINED = frozenset(('pad', 'organ', 'choir', 'bowed', 'brass', 'pulse')) | HELD | frozenset(HORIZONS)
RELEASES = {'tine': .38, 'organ': .16, 'choir': .85, 'bowed': .65,
            'brass': .24, 'pulse': .28}
RELEASES.update({kind: spec[2] for kind,spec in PLAYERS.items()})
RELEASES.update({kind: spec[2] for kind,spec in HORIZONS.items()})
_TOP = 21000. / 2**(2/12)


def expanded_voice(p, t, frequency, phase=.4, *, phase_time=None, velocity=72):
    """Return a bounded mono voice; release, velocity gain and room live outside.

    Brightness opens harmonics. Character (stored as mallet for compatibility)
    changes tine bite, drawbars, vowels, bow ensemble, brass bite or pulse width.
    Decay controls tine decay or the movement/articulation of sustained voices.
    """
    if p.instrument in PLAYERS:
        return player_voice(p, t, frequency, phase, phase_time=phase_time, velocity=velocity)
    t = np.asarray(t, dtype=np.float64)
    clock = t if phase_time is None else np.asarray(phase_time, dtype=np.float64)
    theta = 2*np.pi*frequency*clock + phase
    b, c, d = p.brightness, p.mallet, p.decay
    touch = .35 + .65*velocity/127
    attack = 1-np.exp(-t/(p.attack_ms/1000))
    y = np.zeros_like(t)
    if p.instrument == 'tine':
        # Struck tine body and a short, velocity-sensitive FM hammer. Reserve
        # bandwidth for at least six modulation sidebands, including pitch bend.
        index = min(2.6, max(0., (_TOP/frequency-1)/12))
        modulation = index*b/2*(.2+.8*c/2)*touch*np.exp(-t/(.16*d))
        body = np.sin(theta + modulation*np.sin(2*theta)) * np.exp(-t/(2.4*d))
        y = .82*body
        for ratio, gain, decay in ((3., .10, .42), (7., .04, .06)):
            if ratio*frequency < _TOP:
                y += gain*b*touch*np.sin(ratio*theta)*np.exp(-t/(decay*d))
    elif p.instrument == 'organ':
        # Drawbar mixture: sub-octave, fifth and upper stops; held without decay.
        for ratio, gain in ((.5,.24),(1.,.62),(1.5,.14),(2.,.22),(3.,.16),(4.,.12),(6.,.06)):
            if ratio*frequency < _TOP:
                color = 1. if ratio <= 1 else b*(.3+.7*c/2)
                y += gain*color*np.sin(ratio*theta)
        if frequency*2 < _TOP:
            y += .14*touch*np.sin(2*theta)*np.exp(-t/(.075*d))
        y /= 1.65
    elif p.instrument == 'choir':
        # Harmonic source shaped by three broad moving vowel resonances.
        # Fixed normalization (not per-note peak normalization) retains dynamics.
        vowel = c/2
        centers = (350+450*vowel, 900+1000*vowel, 2500+350*vowel)
        drift = .045*np.sin(2*np.pi*.17*t/d)
        for h in range(1, 29):
            hz = frequency*h
            if hz >= _TOP:break
            weight = sum(g*np.exp(-.5*((hz-center)/(width))**2)
                         for center,width,g in zip(centers,(180,280,420),(1.,.65,.35)))
            amp = (.14/h + b*weight/np.sqrt(h))
            y += amp*np.sin(h*theta + drift*h)
        y *= (.94+.06*np.sin(2*np.pi*.43*t))/2.7
    elif p.instrument == 'bowed':
        # Two finite saw-like harmonic strings, subtly detuned. The initial bow
        # scrape brightens the onset, then relaxes into a sustained ensemble.
        detune = .0005+.002*c/2
        scrape = 1+.6*touch*np.exp(-t/(.12*d))
        for h in range(1, 17):
            if frequency*h*(1+detune) >= _TOP:break
            amp = (1 if h==1 else b)*np.exp(-h/(4+5*b))/(h**.85)
            y += amp*(np.sin(h*theta*(1-detune)) + np.sin(h*theta*(1+detune)))*.5
        y *= scrape/1.8
    elif p.instrument == 'brass':
        # A tongued, velocity-sensitive harmonic filter sweep; full held body.
        opening = (1-np.exp(-t/.025))*np.exp(-t/(.28*d))
        cutoff = 2+3*b + (3+7*c/2)*b*touch*opening
        for h in range(1, 25):
            if frequency*h >= _TOP:break
            amp = np.exp(-(h/cutoff)**2)/h
            y += amp*np.sin(h*theta)
        y *= (.72+.28*np.exp(-t/(.4*d)))/1.8
    elif p.instrument == 'pulse':
        # Finite Fourier pulse with moving duty cycle: hollow to nasal to wide.
        duty = .22+.12*c/2 + .10*np.sin(2*np.pi*(.12+.22*c)*t/d)
        for h in range(1, 25):
            if frequency*h >= _TOP:break
            rolloff = np.exp(-h/(2.5+8*b))
            y += (2/np.pi)*np.sin(np.pi*h*duty)/h*rolloff*np.cos(h*theta-np.pi*h*duty)
        y *= 1.25
    else:
        raise ValueError('Unknown expanded instrument.')
    return (y*attack).astype(np.float32)
