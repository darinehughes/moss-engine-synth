"""Bounded, optional wet-only Bloom, Drift, and Mist textures at 48 kHz.

Bloom uses a damped four-line feedback diffusion network and warm FIR return.
Drift is slow attenuation-only stereo panning of wet audio, with no pitch change.
Mist is seeded band-limited noise following played input; its envelope expires
after 600 ms without excitation. None of these textures touches the dry signal.
"""
import math
import numpy as np


_SR = 48000
_CHUNK = 241
_FADE = round(.020 * _SR)
_BLOOM_LENGTHS = (4001, 5419, 7243, 9473)
_DIFFUSER_LENGTHS = ((263, 331), (431, 557))
_MIST_RELEASE = round(.6 * _SR)
_MIST_THRESHOLD = 1e-5
_SEED = 731_081


class _Amount:
    def __init__(self, target=0):
        self.start = 0.0
        self.target = float(target)
        self.elapsed = _FADE if not target else 0

    @property
    def value(self):
        return self.target if self.elapsed == _FADE else self.start + (self.target-self.start)*self.elapsed/_FADE

    @property
    def active(self):
        return self.target != 0 or self.elapsed < _FADE

    def set(self, target):
        if target != self.target:
            self.start = self.value
            self.target = float(target)
            self.elapsed = 0

    def take(self, count):
        progress = np.minimum(self.elapsed + np.arange(1, count+1), _FADE)
        result = self.start + (self.target-self.start)*(progress/_FADE)
        self.elapsed = min(_FADE, self.elapsed+count)
        return result


def _lowpass(cutoff, taps=65):
    positions = np.arange(taps, dtype=np.float64)-(taps-1)/2
    kernel = 2*cutoff/_SR*np.sinc(2*cutoff/_SR*positions)*np.blackman(taps)
    return kernel/kernel.sum()


class Atmosphere:
    """Serialized block processor; neutral amounts return the wet input exactly.

    No devices, threads, files, sample-rate conversion, or external dependencies.
    Storage is fixed after construction. Work arrays are bounded by 241 frames.
    Bloom's network RT60 is 2.4 s; four seconds is a conservative export tail.
    """
    def __init__(self, bloom=0, drift=0, mist=0):
        self._require(bloom, drift, mist)
        self._targets = (float(bloom), float(drift), float(mist))
        self._lines = [np.zeros(length, dtype=np.float64) for length in _BLOOM_LENGTHS]
        self._line_gains = np.asarray([10**(-3*(length/_SR)/2.4) for length in _BLOOM_LENGTHS])
        self._damping_history = np.zeros((7, 4), dtype=np.float64)
        self._diffusers = [[np.zeros(length, dtype=np.float64) for length in pair]
                           for pair in _DIFFUSER_LENGTHS]
        self._bloom_kernel = _lowpass(2300)
        self._mist_kernel = _lowpass(1700)-_lowpass(180)
        self._bloom_history = np.zeros((64, 2), dtype=np.float64)
        self._mist_history = np.zeros((64, 2), dtype=np.float64)
        self.reset()

    @staticmethod
    def _require(*amounts):
        if any(type(value) not in (int, float) or not math.isfinite(value)
               or not 0 <= value <= 1 for value in amounts):
            raise ValueError('Bloom, Drift, and Mist must be finite amounts from 0 to 1.')

    def set_amounts(self, bloom, drift, mist):
        self._require(bloom, drift, mist)
        self._targets = (float(bloom), float(drift), float(mist))
        for control, target in zip((self._bloom, self._drift, self._mist), self._targets):
            control.set(target)

    def _clear_bloom(self):
        for line in self._lines:
            line.fill(0)
        for pair in self._diffusers:
            for line in pair:
                line.fill(0)
        self._damping_history.fill(0)
        self._bloom_history.fill(0)

    def _clear_mist(self):
        self._mist_history.fill(0)
        self._envelope = 0.0
        self._last_activity = -_MIST_RELEASE-1
        self._rng = np.random.default_rng(_SEED)

    def reset(self):
        self._clock = 0
        self._bloom, self._drift, self._mist = (_Amount(value) for value in self._targets)
        self._clear_bloom()
        self._clear_mist()

    @staticmethod
    def _filter(values, kernel, history):
        joined = np.concatenate((history, values), axis=0)
        result = np.column_stack([np.convolve(joined[:, channel], kernel, 'valid') for channel in (0, 1)])
        history[:] = joined[-len(history):]
        return result

    def _bloom_return(self, source, position):
        previous = np.column_stack([line[position % len(line)] for line in self._lines])
        joined = np.concatenate((self._damping_history, previous), axis=0)
        damped = np.column_stack([np.convolve(joined[:, index], np.full(8, .125), 'valid')
                                 for index in range(4)])
        self._damping_history[:] = joined[-7:]
        a, b, c, d = damped.T
        # Orthogonal feedback mixing, followed by strictly sub-unity decay.
        feedback = .5*np.column_stack((a+b+c+d, a-b+c-d, a+b-c-d, a-b-c+d))
        injection = .18*np.column_stack((source[:, 0], source[:, 1],
                                          .7*source[:, 0]+.3*source[:, 1],
                                          .3*source[:, 0]+.7*source[:, 1]))
        for index, line in enumerate(self._lines):
            line[position % len(line)] = injection[:, index] + feedback[:, index]*self._line_gains[index]
        wash = .35*np.column_stack((previous[:, 0]+previous[:, 2], previous[:, 1]+previous[:, 3]))
        for pair in self._diffusers:
            for channel, line in enumerate(pair):
                indices = position % len(line)
                delayed = line[indices].copy()
                diffused = delayed-.65*wash[:, channel]
                line[indices] = wash[:, channel]+.65*diffused
                wash[:, channel] = diffused
        return self._filter(wash, self._bloom_kernel, self._bloom_history)

    def _mist_return(self, source, position):
        level = np.max(np.abs(source), axis=1)
        excited = level >= _MIST_THRESHOLD
        level = np.where(excited, level, 0)
        last_seen = np.maximum.accumulate(np.where(excited, position, self._last_activity))
        audible = position-last_seen <= _MIST_RELEASE
        decay = np.exp(-np.arange(1, len(source)+1)/(_SR*.05))
        envelope = np.maximum(np.maximum.accumulate(level/decay), self._envelope)*decay
        envelope = np.where(audible, envelope, 0)
        self._envelope = float(envelope[-1])
        self._last_activity = int(last_seen[-1])
        noise = self._rng.standard_normal((len(source), 2))
        breath = self._filter(noise, self._mist_kernel, self._mist_history)
        # A fixed soft ceiling keeps the breath very quiet even after loud input.
        return .003*np.tanh(breath*(.12*envelope[:, None])/.003)

    def process(self, source, wet):
        source, wet = np.asarray(source), np.asarray(wet)
        if source.shape != wet.shape or source.ndim != 2 or source.shape[1] != 2:
            raise ValueError('Atmosphere requires matching stereo source and wet frames.')
        if not len(source):
            return wet
        if not any(control.active for control in (self._bloom, self._drift, self._mist)):
            self._clock += len(source)
            return wet
        result = np.empty_like(wet, dtype=np.float64)
        for start in range(0, len(source), _CHUNK):
            count = min(_CHUNK, len(source)-start)
            position = self._clock+np.arange(count)
            incoming = source[start:start+count]
            current = wet[start:start+count].copy()
            if self._bloom.active:
                current += self._bloom_return(incoming, position)*self._bloom.take(count)[:, None]
                if not self._bloom.active:
                    self._clear_bloom()
            if self._mist.active:
                current += self._mist_return(incoming, position)*self._mist.take(count)[:, None]
                if not self._mist.active:
                    self._clear_mist()
            if self._drift.active:
                depth = self._drift.take(count)
                motion = np.sin(2*np.pi*.083*(position/_SR))
                # Only attenuate the side away from the orbit; never boost it.
                current[:, 0] *= 1-.85*depth*np.maximum(motion, 0)
                current[:, 1] *= 1-.85*depth*np.maximum(-motion, 0)
            result[start:start+count] = current
            self._clock += count
        return result
