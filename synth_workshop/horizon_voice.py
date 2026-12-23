"""Stereo acoustic instruments with an evolving, pitch-linked synth layer.

All zones are prepared once on the application thread. The render path uses
only immutable arrays and the existing pitch integral, including across bends.
"""
import json
import math
from pathlib import Path
import wave
import numpy as np

# Display, attack ms, key-up seconds, General MIDI fallback program.
HORIZONS = {
    'tideglass': ("Angler's tide piano", 3., 1.15, 0),
    'velvet': ("Voyager's velvet strings", 45., 1.48, 48),
    'sanctuary': ("Moss sanctuary organ", 18., 1.32, 19),
    'undertow': ("Nella's undertow flute", 24., 1.65, 73),
}
# Primary recording, answering recording, octave of the answer, bloom time,
# relative strength of the second recording, stereo beating and upper partial.
_SCORES = {
    'tideglass': ('piano', 'bow', 0, .89, 1.04, .00150, 2.),
    'velvet': ('bow', 'air', 12, 1.45, .68, .00255, 3.),
    'sanctuary': ('pipe', 'felt', 12, .24, .85, .00097, 4.),
    'undertow': ('air', 'bow', -12, 1.22, 1.02, .00189, 2.),
}
_DIRECTORY = Path(__file__).with_name('horizons')
_RATE = 48000


def _load_zones():
    records = json.loads((_DIRECTORY / 'source.json').read_text(encoding='utf8'))['recordings']
    banks = {name: [] for name in ('felt', 'hammer', 'air', 'bow', 'pipe')}
    for record in records:
        note = record['midi']
        start, end = record['start'], record['end']
        with wave.open(str(_DIRECTORY / record['sample']), 'rb') as src:
            if (src.getframerate(), src.getnchannels(), src.getsampwidth()) != (_RATE, 2, 2):
                raise ValueError('Horizons requires 48 kHz stereo PCM16 recordings.')
            frames = src.getnframes()
            if not (0 <= start < end <= frames or start == end == 0):
                raise ValueError('Invalid acoustic sustain loop.')
            data = np.frombuffer(src.readframes(frames), '<i2').reshape(frames, 2)
        # One extra interpolation frame either wraps or finishes in silence.
        audio = np.zeros((2, (end or frames) + 1), np.float32)
        l, r = data[:end or frames].T.astype(np.float32)
        audio[0, :-1], audio[1, :-1] = (l+r)/65536., (l-r)/65536.
        if end:
            audio[:, end] = audio[:, start]
        audio.flags.writeable = False
        banks[record['voice']].append((note, record['tuning_semitones'], start, end, audio))
    zones = {}
    for name, bank in banks.items():
        for note in range(24, 109):
            # Keep the true played pitch past the acoustic range. A low flute
            # breath stretches naturally instead of jumping back up an octave.
            root, correction, start, end, data = min(bank, key=lambda b: (abs(note-b[0]), b[0]))
            zones[name, note] = (_RATE * 2.**((note-root-correction)/12), start, end, data)
    return zones, len(records)


_ZONES, RECORDINGS = _load_zones()


def _read(bank, note, clock):
    rate, start, end, data = _ZONES[bank, note]
    x = clock * rate
    if end:
        if x[-1] >= end:
            x = np.where(x < end, x, start + (x-start) % (end-start))
    else:
        np.minimum(x, data.shape[1]-2, out=x)
    i = x.astype(np.intp)
    a = x-i
    def channel(row):
        value = row[i]
        return value + (row[i+1]-value)*a
    return channel(data[0]), channel(data[1])


def horizon_voice(p, t, note, clock, velocity, morph=None):
    """Return mid and side before velocity, key release, room and output gain.

    At zero the character control isolates the recording. At the far end a
    pitched second instrument unfolds into a slowly rotating stereo halo.
    """
    bank, answer, shift, rise, strength, spread, partial = _SCORES[p.instrument]
    touch = velocity / 127.
    color = p.brightness
    depth = (p.mallet if morph is None else morph) * .5
    if bank == 'piano':
        # Crossfade adjacent dynamics with constant power, approaching the
        # firm recording only on an accented strike.
        u = min(1., max(0., (velocity-45.)/62. + .12*(color-1.)))
        a, b = math.cos(u*math.pi/2), math.sin(u*math.pi/2)
        mid, side = _read('felt', note, clock)
        loud, wide = _read('hammer', note, clock)
        mid, side = a*mid+b*loud, a*side+b*wide
    else:
        mid, side = _read(bank, note, clock)
    layer, field = _read(answer, note+shift, clock)
    f = 440.*2.**((note-69)/12.)
    theta = (2*math.pi*f)*clock
    # The string, air or piano layer and the oscillators have separate clocks
    # for pitch and movement. Change colour slowly even on a long held chord.
    motion = (2*math.pi*(.064+.0013*(note % 12))/p.decay)*t + note*.73
    bloom = 1.-np.exp(-t/(rise*p.decay))
    opening = 1.-np.exp(-t/(p.attack_ms*.001))
    breath = .82+.18*np.sin(motion)
    swelled = (.14+.86*bloom) if answer != 'felt' else (.55+.45*bloom)
    blend = strength*(.7+.3*touch)*swelled*breath
    # A slow unison pair creates width without delaying one channel. Keep a
    # centred fundamental as the higher harmonics move.
    drift = theta*spread + .43*np.sin(1.73*motion)
    body = .207*np.sin(theta)
    if p.instrument == 'undertow' and f >= 125:
        body += .119*np.sin(.5*theta)
    halo = (.19 + .81*bloom) * (.79+.21*np.cos(.81*motion))
    top = .054*color*(.5+.5*touch)*np.sin(partial*theta+.55*np.sin(motion))
    synth_mid = body + .215*np.sin(theta)*np.cos(drift) + top
    synth_side = .208*np.cos(theta)*np.sin(drift) + .049*color*np.cos(2*theta+.78*motion)
    direct = 1.36-.83*depth
    gain = opening*(1.22-.26*touch)
    mid = gain*(mid*direct+depth*(blend*layer+halo*synth_mid))
    side = gain*(side*direct+depth*(blend*field+halo*synth_side))
    return mid, side
