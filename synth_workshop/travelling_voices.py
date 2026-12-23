"""Instrument models for the travelling players, shared by live and offline notes.

Only module initialization reads the two small multisample banks. Playback uses
the existing integrated pitch clock, including on wheel glides. All synthesis
is a function of absolute time, with no random sequence or block-local state.
"""
from pathlib import Path
import json
import math
import wave
import numpy as np

# Factory label, default attack (ms), key-up release (seconds), GM program.
PLAYERS = {
    'nylon': ("Nella's nylon guitar", 2.5, .34, 24),
    'electric': ("PitGoat electric", 3., .29, 27),
    'sitar': ("Voyager sitar", 3., .52, 104),
    'handpan': ("Angler's handpan", 3.5, .60, 114),
    'kalimba': ("Kali's kalimba", 2., .26, 108),
    'sax': ("Bram's alto sax", 22., .15, 65),
    'flute': ("Fen's bamboo flute", 35., .25, 73),
    'harmonica': ("Moss mouth harp", 12., .12, 22),
    'harp': ("Sable's concert harp", 2., .65, 46),
    'pizz': ("Pip's pizzicato", 2., .20, 45),
}
HELD = frozenset(('sax', 'flute', 'harmonica'))
_TOP = 20500 / 2**(2/12)


def _load_strings():
    directory = Path(__file__).with_name('samples')
    banks = {'harp': [], 'pizz': []}
    for record in json.loads((directory/'source.json').read_text(encoding='utf-8'))['recordings']:
        kind, note = record['voice'], record['midi']
        with wave.open(str(directory/f'{kind}-{note}.wav'), 'rb') as src:
            if (src.getnchannels(), src.getsampwidth(), src.getframerate()) != (1, 2, 48000):
                raise ValueError('Expected 48 kHz mono 16-bit string samples.')
            samples = np.frombuffer(src.readframes(src.getnframes()), dtype='<i2')
        # The guard samples give linear interpolation a silent endpoint.
        samples = np.pad(samples.astype(np.float32) / 32768., (0, 2))
        samples.flags.writeable = False
        hz = 440 * 2**((note + record['tuning_semitones'] - 69)/12)
        banks[kind].append((note, hz, samples))
    # A bend always follows the selected recording, even across a zone boundary.
    return {kind: tuple(min(bank, key=lambda item: abs(note-item[0])) for note in range(36,97))
            for kind, bank in banks.items()}


_STRINGS = _load_strings()


def _strings(p, t, clock, theta, hz, touch):
    note = round(69 + 12*math.log2(hz/440))
    _, root, data = _STRINGS[p.instrument][min(60,max(0,note-36))]
    position = np.clip(clock*(48000*hz/root), 0, len(data)-2)
    left = position.astype(np.intp)
    fraction = position-left
    def read(i):
        return (1-fraction)*data[i] + fraction*data[i+1]
    direct = read(left)
    # Fixed, centred treble shelf. Never restart a filter at a block boundary.
    mellow = .5*direct + .25*(read(np.maximum(0,left-3))+read(np.minimum(len(data)-2,left+3)))
    shade = p.brightness*(.18+.32*touch)
    sound = mellow + shade*(direct-mellow)
    harp = p.instrument == 'harp'
    sound *= np.exp(-t*max(0.,1/p.decay-1)*(.9 if harp else 3.2))
    # A sympathetic course adds depth above a long harp decay. Pizzicato gets
    # a shorter, more percussive body, with less bite on a light touch.
    ring = .095*p.mallet*(.6+.4*touch)*np.sin(theta)*np.exp(-t/((1.6 if harp else .24)*p.decay))
    return 1.25*sound + ring


def _courses(p, t, theta, hz, touch):
    # Modal solution of a plucked stiff string. Position controls the pluck
    # nodes, bending stiffness stretches high modes and losses shorten them.
    electric = p.instrument == 'electric'
    sitar = p.instrument == 'sitar'
    point = (.27 if electric else .34) - .11*p.mallet
    stiffness = .00008 if electric else .00021 if sitar else .000028
    length = (2.35 if electric else 1.55 if sitar else 1.08)*p.decay
    length *= (261.6256/hz)**.21
    if electric:
        theta = theta + min(1.1,hz*.0018)*touch*(1-np.exp(-t/.055))
    y = np.zeros_like(t)
    for n in range(1, 15):
        ratio = n*math.sqrt((1+stiffness*n*n)/(1+stiffness))
        if ratio*hz >= _TOP:
            break
        weight = math.sin(math.pi*n*point)/math.sin(math.pi*point)
        weight /= n**(1.32 if sitar else 1.46 if electric else 1.75)
        if n>1:
            weight *= p.brightness*(.28+.72*touch)
        if electric:
            # Magnetic pickup emphasizes the upper mids and rejects individual
            # harmonics at its nodes. Pick pressure briefly stretches the pitch.
            weight *= math.sin(n*.48)/math.sin(.48)
        elif sitar and n>1:
            weight *= 1.3
        y += weight*np.sin(ratio*theta)*np.exp(-t*((1+.045*n*n)/length))
    if sitar:
        # A bright bridge rasp falls behind the main string. Sympathetic
        # octave and fifth courses rise as the pluck relaxes.
        buzz = p.brightness*p.mallet*touch*np.exp(-t/(.29*p.decay))
        y += (.22*np.sin(5.01*theta)+.14*np.sin(7.02*theta))*buzz
        response = (1-np.exp(-t/.072))*np.exp(-t/(2.3*p.decay))
        y += response*(.26*np.sin(1.499*theta)+.19*np.sin(2.004*theta))
        return y*.51
    if electric:
        return y*.41
    # Soundboard's air and top-plate modes are fixed while the string bends.
    body = .12*np.sin(2*np.pi*104*t)+.08*np.sin(2*np.pi*209*t)
    return y*.69 + body*np.exp(-t/.068)*touch


def _metal(p, t, theta, touch):
    if p.instrument == 'handpan':
        # Steel dome with two paired octave modes and a twelfth.
        modes = ((1,.68,1.64),(1.997,.22,1.12),(2.003,.18,1.03),
                 (3.01,.26,.69),(4.29,.075,.094),(5.54,.042,.032))
    else:
        # Cantilever tine with rapidly damped, inharmonic high modes.
        modes = ((1,.71,.62),(2.008,.11,.19),(5.93,.41,.085),(8.21,.13,.041))
    y = np.zeros_like(t)
    for ratio, gain, sustain in modes:
        color = 1 if ratio==1 else p.brightness*(.3+.7*touch)*(.32+.68*p.mallet)
        y += gain*color*np.sin(ratio*theta)*np.exp(-t/(sustain*p.decay))
    return y


def _wind(p, t, theta, hz, touch):
    # Finite breath spectrum with slowly beating partials. Vibrato enters late
    # so the player has a clear pitch and distinct transients in fast phrases.
    opening = 1-np.exp(-t/(.23*p.decay))
    shimmer = opening*np.sin(2*np.pi*(4.65+.44*touch)*t)
    theta = theta + min(.29,hz*.0006)*p.mallet*shimmer
    if p.instrument == 'flute':
        cloud = sum(np.sin(r*theta) for r in (2.847,3.151,3.793,4.159,5.285,5.43))
        air = (.02+.07*np.exp(-t/.082))*p.mallet*cloud
        body = .66*np.sin(theta) + (.09+.21*opening)*touch*p.brightness*np.sin(2*theta)
        return (body + .046*p.brightness*np.sin(3*theta) + air)*(.965+.035*shimmer)
    sax = p.instrument == 'sax'
    y = np.zeros_like(t)
    # Reed and bore resonances, or a pair of beating free reeds. The brief
    # upward scoop follows articulation, independently of the pitch wheel.
    if sax:
        theta = theta - min(1.65,hz*.0035)*p.mallet*(1-np.exp(-t/.04))
    for n in range(1, 12):
        if n*hz*1.005 >= _TOP:
            break
        if sax:
            formant = math.exp(-.5*((n*hz-860)/390)**2)
            gain = (.33+.77*formant)/n**.58
            partial = np.sin(n*theta + .17*n*n)
        else:
            gain = (1. if n%2 else .68)/n**.72
            partial = .55*np.sin(n*theta)+.45*np.sin(n*theta*(1+.0017*p.mallet))
        y += gain*(1 if n==1 else p.brightness*(.3+.7*touch))*partial
    edge = (.86+.14*opening+.14*touch*np.exp(-t/(.11*p.decay)))
    return y*edge*(.71 if sax else .52)


def player_voice(p, t, frequency, phase, *, phase_time=None, velocity=72):
    t = np.asarray(t, dtype=np.float64)
    clock = t if phase_time is None else np.asarray(phase_time, dtype=np.float64)
    theta = 2*np.pi*frequency*clock + phase
    touch = velocity/127
    if p.instrument in _STRINGS:
        y = _strings(p, t, clock, theta, frequency, touch)
    elif p.instrument in HELD:
        y = _wind(p, t, theta, frequency, touch)
    elif p.instrument in ('handpan', 'kalimba'):
        y = _metal(p, t, theta, touch)
    else:
        y = _courses(p, t, theta, frequency, touch)
    return (y*(1-np.exp(-t/(p.attack_ms/1000)))).astype(np.float32)
