"""Finite, wet-only reversed and octave memories of the musician's own audio.

Two overlapping 200 ms Hann grains read a fixed stereo history. Reverse reads
backwards; Prism combines octave-up and octave-down grains in a gentle stereo
spread. Neither return feeds back, invents notes or changes the dry signal.
Prism's input is low-pass filtered before doubling its playback speed.

Only played input can excite the effect. A smoothed peak follower ducks the
returns under fresh notes, letting them emerge in the spaces between phrases.
The caller serializes settings, reset and process; no devices or threads live
here. Internal work is bounded to 241 frames and storage stays fixed.
"""
import math

import numpy as np


SAMPLE_RATE = 48000
TAIL_SECONDS = .6  # Includes the longest read age and the finite input filter.
_CHUNK = 241
_GRAIN = 9600
_HOP = _GRAIN // 2
_REVERSE_LOOKBACK = 4800
_PRISM_LOOKBACK = 14400
_HISTORY = 32768
_FADE = 960
_DUCK_RELEASE = .18
_DUCK_TAPS = 65
_REVERSE_GAIN = .36
_PRISM_GAIN = .24


def _lowpass():
    positions = np.arange(65, dtype=np.float64)-32
    cutoff = 6000 / SAMPLE_RATE
    kernel = 2*cutoff*np.sinc(2*cutoff*positions)*np.blackman(65)
    return kernel/kernel.sum()


class _Amount:
    def __init__(self, target=0.):
        self.start = 0.
        self.target = float(target)
        self.elapsed = 0 if target else _FADE

    @property
    def value(self):
        return self.start+(self.target-self.start)*self.elapsed/_FADE

    @property
    def active(self):
        return self.target != 0 or self.elapsed < _FADE

    def set(self, target):
        if target != self.target:
            self.start = self.value
            self.target = float(target)
            self.elapsed = 0

    def take(self, count):
        progress = np.minimum(self.elapsed+np.arange(1, count+1), _FADE)
        self.elapsed = min(_FADE, self.elapsed+count)
        return self.start+(self.target-self.start)*(progress/_FADE)


class DreamTrails:
    """A deterministic optional return, neutral when both amounts are zero.

    ``active`` remains true while amounts fade to zero. A caller may skip
    ``process`` entirely when inactive; a later enable begins with clean memory.
    Reset keeps the chosen amounts but clears all sound and restarts their fades.
    Output is float64 stereo, with no normalization or final peak clipping; the
    shared effects rack owns its conservative output guard.
    """
    def __init__(self, reverse=0., prism=0.):
        self._require(reverse, prism)
        self._targets = (float(reverse), float(prism))
        self._reverse_history = np.zeros((_HISTORY, 2), dtype=np.float64)
        self._prism_history = np.zeros((_HISTORY, 2), dtype=np.float64)
        self._filter_history = np.zeros((64, 2), dtype=np.float64)
        self._duck_history = np.ones(_DUCK_TAPS-1, dtype=np.float64)
        self._kernel = _lowpass()
        self._duck_kernel = np.full(_DUCK_TAPS, 1/_DUCK_TAPS, dtype=np.float64)
        self.reset()

    @staticmethod
    def _require(*amounts):
        if any(type(value) not in (int, float) or not math.isfinite(value)
               or not 0 <= value <= 1 for value in amounts):
            raise ValueError('Reverse and Prism must be finite amounts from 0 to 1.')

    @property
    def active(self):
        return self._reverse.active or self._prism.active

    def _clear_reverse(self):
        self._reverse_history.fill(0)

    def _clear_prism(self):
        self._prism_history.fill(0)
        self._filter_history.fill(0)

    def _clear(self):
        self._clear_reverse()
        self._clear_prism()
        self._duck_history.fill(1)
        self._envelope = 0.
        self._clock = 0

    def reset(self):
        self._reverse, self._prism = (_Amount(value) for value in self._targets)
        self._clear()

    def set_amounts(self, reverse, prism):
        self._require(reverse, prism)
        if not self.active and (reverse or prism):
            self._clear()
        if reverse and not self._reverse.active:
            self._clear_reverse()
        if prism and not self._prism.active:
            self._clear_prism()
        self._targets = (float(reverse), float(prism))
        self._reverse.set(reverse)
        self._prism.set(prism)

    def _filter(self, incoming):
        joined = np.concatenate((self._filter_history, incoming), axis=0)
        result = np.column_stack([np.convolve(joined[:, channel], self._kernel, 'valid')
                                  for channel in (0, 1)])
        self._filter_history[:] = joined[-64:]
        return result

    def _duck(self, incoming):
        # Exact sample-based release recurrence, vectorized over bounded chunks.
        level = np.max(np.abs(incoming), axis=1)
        decay = np.exp(-np.arange(1, len(incoming)+1)/(SAMPLE_RATE*_DUCK_RELEASE))
        envelope = np.maximum(np.maximum.accumulate(level/decay), self._envelope)*decay
        self._envelope = float(envelope[-1])
        # A short causal smoothing window avoids a sudden gain jump on attack.
        gain = 1/(1+12*envelope)
        joined = np.concatenate((self._duck_history, gain))
        result = np.convolve(joined, self._duck_kernel, 'valid')
        self._duck_history[:] = joined[-len(self._duck_history):]
        return result

    @staticmethod
    def _read(history, positions):
        before = np.floor(positions).astype(np.int64)
        fraction = (positions-before)[:, None]
        return (history[before % _HISTORY]*(1-fraction)
                + history[(before+1) % _HISTORY]*fraction)

    def _grains(self, position, rate, lookback, history):
        latest = (position//_HOP)*_HOP
        result = np.zeros((len(position), 2), dtype=np.float64)
        for offset in (0, _HOP):
            beginning = latest-offset
            age = position-beginning
            window = .5-.5*np.cos(2*np.pi*age/_GRAIN)
            read_at = beginning-lookback+rate*age
            result += self._read(history, read_at)*window[:, None]
        return result

    def process(self, source):
        source = np.asarray(source)
        if (source.ndim != 2 or source.shape[1] != 2
                or not np.issubdtype(source.dtype, np.number)
                or np.issubdtype(source.dtype, np.complexfloating)):
            raise ValueError('Dream trails require real stereo sample frames.')
        output = np.zeros(source.shape, dtype=np.float64)
        if not len(source) or not self.active:
            return output
        for start in range(0, len(source), _CHUNK):
            if not self.active:
                break
            incoming = np.asarray(source[start:start+_CHUNK], dtype=np.float64)
            if not np.isfinite(incoming).all():
                raise ValueError('Dream trails require finite audio samples.')
            count = len(incoming)
            position = self._clock+np.arange(count, dtype=np.int64)
            where = position % _HISTORY
            result = np.zeros((count, 2), dtype=np.float64)
            if self._reverse.active:
                self._reverse_history[where] = incoming
                result += (_REVERSE_GAIN*self._grains(position, -1., _REVERSE_LOOKBACK,
                                                      self._reverse_history)
                           * self._reverse.take(count)[:, None])
                if not self._reverse.active:
                    self._clear_reverse()
            if self._prism.active:
                self._prism_history[where] = self._filter(incoming)
                high = self._grains(position, 2., _PRISM_LOOKBACK, self._prism_history)
                low = self._grains(position, .5, _PRISM_LOOKBACK, self._prism_history)
                spread = np.column_stack((.8*high[:, 0]+.2*low[:, 1],
                                          .2*high[:, 1]+.8*low[:, 0]))
                result += _PRISM_GAIN*spread*self._prism.take(count)[:, None]
                if not self._prism.active:
                    self._clear_prism()
            output[start:start+count] = result*self._duck(incoming)[:, None]
            self._clock += count
            if not self.active:
                self._clear()
        return output
