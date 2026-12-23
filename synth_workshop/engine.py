"""Bounded offline 48 kHz rendering. No UI, audio devices, or file side effects.

DSP adapted from the original coastal-score functions archived in reference/.
All scheduling and silence are expressed in complete sample frames.
"""
from dataclasses import dataclass
import math
import threading
import numpy as np
from .presets import Preset
from .palette import palette_voice
from .expanded_voices import VOICES, expanded_voice
from .horizon_voice import HORIZONS, horizon_voice

SR = 48000
MAX_SECONDS = 30
PEAK_CEILING = 10 ** (-6 / 20)
MARIMBA_TRIM_DB = -3.0
DURATIONS = {'marimba': 2.5, 'key': 4.0, 'glass': 4.0, 'pad': 6.0, 'pluck': 3.0, 'bass': 3.0, 'reed': 5.0}
DURATIONS.update({key: 4. if key=='tine' else 6. for key in VOICES})
DURATIONS.update({kind: 8. for kind in HORIZONS})
ROOM_TAPS = ((.113, .11, False), (.191, .09, True), (.307, .075, True),
             (.449, .055, False), (.683, .04, True), (.997, .027, False), (1.413, .018, True))


class RenderCancelled(Exception):
    pass


@dataclass(frozen=True)
class NoteEvent:
    note: int
    start: float = 0.0
    duration: float = 2.5
    velocity: int = 72
    pan: float = 0.0
    phase: float = .4

    def __post_init__(self):
        if type(self.note) is not int or not 36 <= self.note <= 96:
            raise ValueError('Notes must be MIDI 36–96.')
        if type(self.velocity) is not int or not 1 <= self.velocity <= 127:
            raise ValueError('Velocity must be 1–127.')
        for value in (self.start, self.duration, self.pan, self.phase):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError('Note timing, pan, and phase must be finite numbers.')
        if not 0 <= self.start <= MAX_SECONDS or not .001 <= self.duration <= 12:
            raise ValueError('Note timing is outside the bounded preview range.')
        if not -1 <= self.pan <= 1:
            raise ValueError('Pan must be between -1 and 1.')


@dataclass
class RenderResult:
    audio: np.ndarray
    peak_dbfs: float
    attenuation_db: float

    @property
    def seconds(self):
        return len(self.audio) / SR


def hz(note):
    return 440.0 * 2.0 ** ((note - 69) / 12)


def envelope(t, duration, attack, release):
    a = np.clip(t / attack, 0, 1)
    r = np.clip((duration - t) / release, 0, 1)
    return (.5 - .5 * np.cos(np.pi * a)) * (.5 - .5 * np.cos(np.pi * r))


def _horizon_note(preset, event):
    t = np.arange(round(event.duration*SR), dtype=np.float64)/SR
    mid, side = horizon_voice(preset, t, event.note, t, event.velocity)
    release = np.clip((event.duration-t)/min(1.3, event.duration*.35), 0, 1)
    window = .5-.5*np.cos(np.pi*release)
    return (mid*window).astype(np.float32), (side*window).astype(np.float32)


def render_voice(preset: Preset, event: NoteEvent):
    if preset.instrument in HORIZONS:
        return _horizon_note(preset, event)[0]
    dtype = np.float64 if preset.instrument in VOICES else np.float32
    t = np.arange(round(event.duration * SR), dtype=dtype) / SR
    f, phase, duration = hz(event.note), event.phase, event.duration
    attack = preset.attack_ms / 1000
    b, d = preset.brightness, preset.decay
    if preset.instrument in VOICES:
        y = expanded_voice(preset, t, f, phase, velocity=event.velocity)
        release = np.clip((duration-t)/min(.4,duration*.35), 0, 1)
        return (y*(.5-.5*np.cos(np.pi*release))).astype(np.float32)
    if preset.instrument in ('pluck', 'bass', 'reed'):
        y = palette_voice(preset, t, f, phase)
        release = np.clip((duration-t)/.25, 0, 1)
        return (y*(.5-.5*np.cos(np.pi*release))).astype(np.float32)
    if preset.instrument == 'marimba':
        decay = .78 * (261.6256 / f) ** .45 * d
        y = np.sin(2*np.pi*f*t) * np.exp(-t/decay)
        # Upper modes always remain short; no detuning, shimmer, or vibrato.
        y += .16*b * np.sin(2*np.pi*f*4.0*t + phase) * np.exp(-t/.045)
        y += .015*b * np.sin(2*np.pi*f*10.2*t + phase*.3) * np.exp(-t/.014)
        y += .08*preset.mallet * np.sin(2*np.pi*f*.53*t) * np.exp(-t/.022)
        y += .05*b * np.sin(2*np.pi*f*2*t + phase*.2) * np.exp(-t/.055)
        release = np.clip((duration-t)/.20, 0, 1)
        return (y * (1-np.exp(-t/attack)) * (.5-.5*np.cos(np.pi*release)) / 1.22).astype(np.float32)
    y = np.zeros_like(t)
    if preset.instrument in ('key', 'glass'):
        modes = (((1, 1, 2.65), (2, .21, 1.45), (3, .065, .8), (4, .018, .45))
                 if preset.instrument == 'key' else
                 ((1, 1, 3.2), (2.756, .17, 1.7), (5.404, .035, .9), (8.933, .008, .45)))
        for ratio, amplitude, decay in modes:
            y += amplitude*(1 if ratio == 1 else b) * np.sin(2*np.pi*f*ratio*t+phase) * np.exp(-t/(decay*d))
        key = preset.instrument == 'key'
        y *= (1-np.exp(-t/attack)) * envelope(t, duration, .006 if key else .003, 1.2 if key else 1.6)
        return y / (1.294 if key else 1.213)
    for harmonic, amplitude in ((1, 1.0), (2, .115), (3, .065), (4, .022), (5, .012)):
        for detune, gain in ((-.00115, .32), (0, .36), (.00091, .32)):
            movement = .045*np.sin(2*np.pi*(.045+harmonic*.002)*t+phase)
            y += amplitude*(1 if harmonic == 1 else b)*gain*np.sin(2*np.pi*f*harmonic*(1+detune)*t+phase+movement)
    breath = .83+.12*np.sin(2*np.pi*.031*t+phase)+.05*np.sin(2*np.pi*.077*t+phase/2)
    y *= envelope(t, duration, min(attack, duration*.45), min(8*d, duration*.35*d))*breath
    return y / 1.214


def cancel_check(cancel):
    if cancel is not None and cancel.is_set():
        raise RenderCancelled()


def render(preset, events, cancel: threading.Event | None = None):
    events = tuple(events)
    if not 1 <= len(events) <= 64:
        raise ValueError('A preview needs 1–64 notes.')
    tail = .251 if preset.instrument == 'marimba' else 1.413
    total = max(e.start + e.duration for e in events) + (tail if preset.room else 0) + .05
    if total > MAX_SECONDS:
        raise ValueError('Preview exceeds the 30-second limit.')
    audio = np.zeros((round(total*SR), 2), dtype=np.float32)
    # Constant event gain; no loudness normalization. Master can only attenuate.
    trim = 10 ** (MARIMBA_TRIM_DB/20) if preset.instrument == 'marimba' else 1.0
    for event in events:
        cancel_check(cancel)
        if preset.instrument in HORIZONS:
            mid, side = _horizon_note(preset, event)
            mono = mid * (event.velocity/127)
            side *= event.velocity/127
            left, right = mono+side, mono-side
        else:
            mono = render_voice(preset, event) * (event.velocity/127) * trim
            left = right = mono
        if preset.instrument == 'marimba':
            taps = ((0, 1, event.pan), (.071, .055*preset.room, -event.pan),
                    (.139, .035*preset.room, event.pan*.4), (.251, .015*preset.room, -event.pan))
        else:
            taps = ((0, 1, event.pan),) + tuple((delay, gain*preset.room, -event.pan if swap else event.pan)
                                               for delay, gain, swap in ROOM_TAPS)
        for delay, gain, pan in taps:
            if not gain:
                continue
            start = round((event.start + delay)*SR)
            end = min(len(audio), start + len(mono))
            angle = (pan+1)*np.pi/4
            audio[start:end, 0] += (mono if delay else left)[:end-start] * (gain*np.cos(angle))
            audio[start:end, 1] += (mono if delay else right)[:end-start] * (gain*np.sin(angle))
    cancel_check(cancel)
    audio *= 10 ** (preset.output_db/20)
    if not np.isfinite(audio).all():
        raise ValueError('Renderer produced non-finite samples.')
    peak = float(np.max(np.abs(audio)))
    attenuation_db = 0.0
    if peak > PEAK_CEILING:
        attenuation_db = 20*math.log10(PEAK_CEILING/peak)
        audio *= PEAK_CEILING/peak
        peak = PEAK_CEILING
    return RenderResult(audio, 20*math.log10(max(peak, 1e-12)), attenuation_db)


def make_preview(preset, root=60, shape='Single note', bpm=96):
    if not isinstance(bpm, (int, float)) or not math.isfinite(bpm) or not 60 <= bpm <= 160:
        raise ValueError('Tempo must be 60–160 BPM.')
    duration = DURATIONS[preset.instrument]
    shapes = {'Single note': (0,), 'Major chord': (0, 4, 7),
              'Minor chord': (0, 3, 7), 'Suspended chord': (0, 2, 7),
              'Little coastal phrase': (0, 7, 2, 4, 9, 7, 2, 0)}
    if shape not in shapes:
        raise ValueError('Unknown preview shape.')
    phrase = shape == 'Little coastal phrase'
    return tuple(NoteEvent(root + offset, i*60/bpm/2 if phrase else 0, duration,
                           72 if i % 3 else 76, 0, .4)
                 for i, offset in enumerate(shapes[shape]))
