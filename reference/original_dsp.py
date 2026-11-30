"""Verbatim original DSP functions. See PROVENANCE.json; no score/file actions."""

import numpy as np

SR = 48000

def hz(note):
    return 440.0*2.0**((note-69)/12)

def envelope(t, duration, attack, release):
    # Half-cosine transitions start and end at zero derivative.
    a=np.clip(t/attack,0,1)
    r=np.clip((duration-t)/release,0,1)
    return (0.5-0.5*np.cos(np.pi*a))*(0.5-0.5*np.cos(np.pi*r))

def render_pad(note, duration, phase, brightness):
    t=np.arange(round(duration*SR),dtype=np.float32)/SR
    f=hz(note)
    # Soft harmonic partials, tiny slowly evolving detuning; no noise bed.
    y=np.zeros_like(t)
    for harmonic, amplitude in ((1,1.0),(2,.115),(3,.065),(4,.022),(5,.012)):
        for detune,gain in ((-.00115,.32),(0,.36),(.00091,.32)):
            movement=.045*np.sin(2*np.pi*(.045+harmonic*.002)*t+phase)
            y+=amplitude*gain*np.sin(2*np.pi*f*harmonic*(1+detune)*t+phase+movement)
    breath=.83+.12*np.sin(2*np.pi*.031*t+phase)+.05*np.sin(2*np.pi*.077*t+phase/2)
    y*=envelope(t,duration,min(5,duration*.25),min(8,duration*.35))*breath
    # Highest notes have less weight, making room for intelligible narration.
    return y/(1.214)*brightness

def render_key(note, duration, phase):
    t=np.arange(round(duration*SR),dtype=np.float32)/SR
    y=np.zeros_like(t);f=hz(note)
    for harmonic,amplitude,decay in ((1,1,2.65),(2,.21,1.45),(3,.065,.8),(4,.018,.45)):
        y+=amplitude*np.sin(2*np.pi*f*harmonic*t+phase)*np.exp(-t/decay)
    # A rounded, felt-like onset and fully faded tail, not a hard square blip.
    y*=(1-np.exp(-t/.018))*envelope(t,duration,.006,1.2)
    return y/1.294

def render_glass(note,duration,phase):
    t=np.arange(round(duration*SR),dtype=np.float32)/SR
    f=hz(note);y=np.zeros_like(t)
    for ratio,amplitude,decay in ((1,1,3.2),(2.756,.17,1.7),(5.404,.035,.9),(8.933,.008,.45)):
        y+=amplitude*np.sin(2*np.pi*f*ratio*t+phase)*np.exp(-t/decay)
    y*=(1-np.exp(-t/.006))*envelope(t,duration,.003,1.6)
    return y/1.213

def marimba(note, duration, phase):
    t = np.arange(round(duration * SR), dtype=np.float32) / SR
    f = 440 * 2 ** ((note - 69) / 12)
    # Soft mallet / damped wooden bar: brief upper modes, a warm body knock,
    # stable fundamental and no beating detuned partial or decorative vibrato.
    # The previous long, bright 4x mode made the attack sound metallic.
    decay = .78 * (261.6256 / f) ** .45
    y = np.sin(2*np.pi*f*t) * np.exp(-t/decay)
    y += .16 * np.sin(2*np.pi*f*4.0*t + phase) * np.exp(-t/.045)
    y += .015 * np.sin(2*np.pi*f*10.2*t + phase*.3) * np.exp(-t/.014)
    y += .08 * np.sin(2*np.pi*f*.53*t) * np.exp(-t/.022)
    y += .05 * np.sin(2*np.pi*f*2*t + phase*.2) * np.exp(-t/.055)
    attack = 1 - np.exp(-t/.007)
    release = np.clip((duration-t)/.20, 0, 1)
    return (y * attack * (.5-.5*np.cos(np.pi*release)) / 1.22).astype(np.float32)
