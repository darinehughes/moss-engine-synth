"""Performance-only, feed-forward held atmosphere prototype at 48 kHz.

The audio owner serializes every method. ``source`` is the existing post-FX
signal BEFORE this return is added; ``dry`` optionally drives fresh-note
ducking. The class never adds its own return to its recorder. No device,
thread, file, timer, MIDI, or preset serialization lives here.

A one-second float32 stereo ring and a separate frozen copy stay fixed-size.
Two overlapping 400 ms Hann grains move through the frozen recording at its
original pitch. Capture/release fade over 100 ms, level changes over 50 ms,
and the fresh-note duck has a 20 ms attack smoothing / 150 ms release.
The returned bed is wet-only float64; the caller owns the final output guard.
"""
from dataclasses import dataclass
import math

import numpy as np

SAMPLE_RATE = 48000
HISTORY_FRAMES = SAMPLE_RATE
GRAIN_FRAMES = 19200
MIN_HISTORY_FRAMES = GRAIN_FRAMES
RECENT_FRAMES = 36000
_THRESHOLD = 1e-4
_INPUT_LIMIT = .5011872
_MAX_RETURN_GAIN = .4
_CHUNK = 256
_HOP = GRAIN_FRAMES // 2
_FADE = 4800
_LEVEL_FADE = 2400


@dataclass(frozen=True)
class HoldStatus:
    state: str
    ready: bool
    held: bool
    recorded_seconds: float
    level: float


class _Ramp:
    def __init__(self, value, frames):
        self.start = self.target = float(value)
        self.frames = frames
        self.elapsed = frames

    @property
    def value(self):
        return self.start+(self.target-self.start)*self.elapsed/self.frames

    def set(self, value):
        if self.target != value:
            self.start = self.value
            self.target = float(value)
            self.elapsed = 0

    def take(self, frames):
        progress = np.minimum(self.elapsed+np.arange(1, frames+1), self.frames)
        self.elapsed = min(self.frames, self.elapsed+frames)
        return self.start+(self.target-self.start)*progress/self.frames


class SpaceHold:
    """Explicit capture, release and reset of recent played atmosphere.

    ``capture()`` returns False if empty, stale, too short, DC-only, already
    holding, or still fading out. It never arms a later automatic capture.
    ``release()`` fades the frozen return out, leaving recent source history.
    ``reset()`` immediately clears capture and return; use for Stop/bypass/load.
    ``set_level(0..1)`` chooses up to 40% of captured amplitude, never amplifies
    a quiet recording. The default .5 is 20% before fresh-note ducking.
    ``snapshot`` is immutable and safe for the UI to read without audio arrays.

    The caller must process fresh source even while inactive to fill history.
    Inactive process returns exact zeros, preserving every source sample.
    This is buffered Python DSP, not a hard real-time callback guarantee.
    """
    def __init__(self, level=.5):
        self._require_level(level)
        self._history = np.zeros((HISTORY_FRAMES, 2), np.float32)
        self._frozen = np.zeros_like(self._history)
        self._window = .5-.5*np.cos(2*np.pi*np.arange(GRAIN_FRAMES)/GRAIN_FRAMES)
        # Positive, unity-sum low-pass: no filter overshoot or hidden gain.
        self._kernel = np.exp(-np.arange(65)*2*np.pi*2200/SAMPLE_RATE)
        self._kernel /= self._kernel.sum()
        self._filter_history = np.zeros((64, 2), np.float64)
        self._level = _Ramp(level, _LEVEL_FADE)
        self.reset()

    @staticmethod
    def _require_level(value):
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError('Held space level must be between 0 and 1.')

    @staticmethod
    def _audio(value, name):
        result = np.asarray(value)
        if result.ndim != 2 or result.shape[1] != 2 or result.dtype.kind != 'f':
            raise ValueError(name+' must contain floating-point stereo sample frames.')
        if not np.isfinite(result).all():
            raise ValueError(name+' must contain finite samples.')
        return result

    @property
    def active(self):
        return self._held or self._fade.elapsed < self._fade.frames

    @property
    def ready(self):
        return (self._filled >= MIN_HISTORY_FRAMES and self._last_audible is not None
                and self._clock-self._last_audible <= RECENT_FRAMES)

    def _publish(self):
        state = ('holding' if self._held else 'releasing' if self.active
                 else 'ready' if self.ready else 'empty')
        self.snapshot = HoldStatus(state, self.ready and not self.active, self._held,
                                   self._filled/SAMPLE_RATE, self._level.target)

    def reset(self):
        self._history.fill(0)
        self._frozen.fill(0)
        self._filter_history.fill(0)
        self._filled = self._clock = self._phase = self._frozen_length = 0
        self._last_audible = None
        self._held = False
        self._fade = _Ramp(0., _FADE)
        self._level = _Ramp(self._level.target, _LEVEL_FADE)
        self._duck_envelope = 0.
        self._duck_gain = 1.
        self._publish()

    def set_level(self, level):
        self._require_level(level)
        if self.active:self._level.set(level)
        else:self._level = _Ramp(level, _LEVEL_FADE)
        self._publish()

    def capture(self):
        if self.active or not self.ready:return False
        length = self._filled
        first = (self._clock-length) % HISTORY_FRAMES
        count = min(length, HISTORY_FRAMES-first)
        self._frozen[:count] = self._history[first:first+count]
        if count < length:self._frozen[count:length] = self._history[:length-count]
        selected = self._frozen[:length]
        # A static offset is not music. Remove the captured channel means;
        # only attenuate if centering would exceed the conservative ceiling.
        means = selected.mean(axis=0, dtype=np.float64)
        np.subtract(selected, means, out=selected, casting='unsafe')
        peak = float(np.max(np.abs(selected)))
        if peak <= _THRESHOLD:
            self._frozen.fill(0)
            return False
        if peak > _INPUT_LIMIT:selected *= _INPUT_LIMIT/peak
        self._frozen_length = length
        self._phase = 0
        self._filter_history.fill(0)
        self._duck_envelope = 0.;self._duck_gain = 1.
        self._fade = _Ramp(0., _FADE);self._fade.set(1.)
        self._held = True
        self._publish()
        return True

    def release(self):
        if self._held:
            self._held = False
            self._fade.set(0.)
        self._publish()

    def _record(self, source):
        count = len(source)
        first = self._clock % HISTORY_FRAMES
        part = min(count, HISTORY_FRAMES-first)
        incoming = np.clip(source, -_INPUT_LIMIT, _INPUT_LIMIT).astype(np.float32)
        self._history[first:first+part] = incoming[:part]
        if part < count:self._history[:count-part] = incoming[part:]
        audible = np.flatnonzero(np.max(np.abs(incoming), axis=1) > _THRESHOLD)
        if len(audible):self._last_audible = self._clock+int(audible[-1])+1
        self._clock += count
        self._filled = min(HISTORY_FRAMES, self._filled+count)

    def _grains(self, count):
        position = self._phase+np.arange(count, dtype=np.int64)
        newest = position//_HOP
        span = self._frozen_length-GRAIN_FRAMES+1
        result = np.zeros((count, 2), np.float64)
        for previous in (0, 1):
            grain = newest-previous
            age = position-grain*_HOP
            # Deterministic wandering anchors; no changing pitch or wrap seam
            # inside a grain. The pair of Hann windows sums to unity.
            anchor = (grain*7919+113) % span
            result += self._frozen[anchor+age]*self._window[age, None]
        self._phase += count
        return result

    def _filter(self, source):
        joined = np.concatenate((self._filter_history, source), axis=0)
        result = np.column_stack([np.convolve(joined[:, ch], self._kernel, 'valid') for ch in (0, 1)])
        self._filter_history[:] = joined[-64:]
        return result

    def _duck(self, dry):
        count = len(dry)
        level = np.minimum(np.max(np.abs(dry), axis=1), 1.)
        decay = np.exp(-np.arange(1, count+1)/(SAMPLE_RATE*.15))
        envelope = np.maximum(np.maximum.accumulate(level/decay), self._duck_envelope)*decay
        self._duck_envelope = float(envelope[-1])
        desired = 1/(1+12*envelope)
        # Vectorized one-pole gain smoothing, bounded to 256 samples. This
        # recurrence retains exact sample timing across arbitrary host blocks.
        smooth = np.exp(-np.arange(1, count+1)/(SAMPLE_RATE*.020))
        gain = smooth*(self._duck_gain+(1-math.exp(-1/(SAMPLE_RATE*.020)))*np.cumsum(desired/smooth))
        self._duck_gain = float(gain[-1])
        return gain

    def process(self, source, dry=None):
        source = self._audio(source, 'Source')
        dry = source if dry is None else self._audio(dry, 'Dry input')
        if dry.shape != source.shape:raise ValueError('Source and dry input must have identical sample frames.')
        output = np.zeros(source.shape, np.float64)
        for first in range(0, len(source), _CHUNK):
            incoming = source[first:first+_CHUNK]
            self._record(incoming)
            if self.active:
                count = len(incoming)
                bed = self._filter(self._grains(count))
                gain = (_MAX_RETURN_GAIN*self._level.take(count)*self._fade.take(count)
                        *self._duck(dry[first:first+count]))
                output[first:first+count] = bed*gain[:, None]
                if not self.active:
                    self._frozen.fill(0);self._frozen_length = self._phase = 0
                    self._filter_history.fill(0)
        self._publish()
        return output
