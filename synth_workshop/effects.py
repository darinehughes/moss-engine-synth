"""Bounded fuzz, tremolo, stereo space, echo, and wet-return filtering for MES.

No devices or threads are used. Four parallel feedback combs and two allpass
diffusers per channel create the reverberant return. Echo and reverb use fixed
delay storage. Their feedback is strictly below unity. A windowed-sinc FIR tones
the wet return; a continuous soft gate reduces very quiet excitation into the
effects, not the dry signal. This is not a speech/noise-removal processor.

The caller serializes process(), set_settings(), and reset(). Enabling fades the
wet gains in over 20 ms. Disabling is an exact dry bypass and flushes old tails.
Delay-time changes crossfade fixed taps over 20 ms instead of scanning a moving
read head. A retarget during that fade defers only the latest requested delay.
Optional stereo echo patterns use normalized stationary taps at musical step
multiples. Zero spread preserves the classic return; dry audio is never widened.
"""
from dataclasses import dataclass
import math
import numpy as np
from .engine import SR, PEAK_CEILING
from .atmosphere import Atmosphere
from .dream_trails import DreamTrails
from .space_hold import SpaceHold
from .pedal_effects import PedalEffects
from .playful_pedals import PlayfulPedals, BOUNDS as PLAYFUL_BOUNDS
from .compressor import Compressor, BOUNDS as COMP_BOUNDS
from .ambient_pedals import AmbientPedals,BOUNDS as AMBIENT_BOUNDS
from .loafian_pedals import LoafianPedals,BOUNDS as LOAFIAN_BOUNDS


@dataclass(frozen=True)
class FXSettings:
    enabled: bool = False
    reverb: float = .35
    delay: float = .2
    delay_ms: float = 375.0
    feedback: float = .35
    tone_hz: float = 4500.0
    noise_cut_db: float = -75.0
    decay_seconds: float = 3.5
    stereo_spread: float = 0.0
    echo_pattern: str = 'pingpong'
    bloom: float = 0.0
    drift: float = 0.0
    mist: float = 0.0
    reverse: float = 0.0
    prism: float = 0.0

    fuzz_mix: float = 0.0
    fuzz_drive: float = .35
    fuzz_tone_hz: float = 5000.0
    fuzz_level_db: float = -6.0
    tremolo_depth: float = 0.0
    tremolo_hz: float = 4.0
    tremolo_stereo: float = 0.0
    delay_right_ratio: float = 1.0
    delay_crossfeed: float = 0.0
    delay_duck: float = 0.0

    chorus_mix: float = 0.0
    chorus_hz: float = .35
    ring_mix: float = 0.0
    ring_hz: float = 110.0
    cathedral_mix: float = 0.0
    cathedral_seconds: float = 10.0
    lantern_mix: float = 0.0
    lantern_ms: float = 900.0

    fold_mix: float = 0.0
    fold_drive: float = .4
    crumb_mix: float = 0.0
    crumb_bits: float = 8.0
    willies_mix: float = 0.0
    willies_hz: float = .23

    comp_mix: float = 0.0
    comp_threshold_db: float = -36.0
    comp_ratio: float = 3.0
    comp_attack_ms: float = 5.0
    comp_release_ms: float = 160.0
    comp_knee_db: float = 6.0
    comp_makeup_db: float = 0.0

    def __post_init__(self):
        if type(self.enabled) is not bool:
            raise ValueError('Effects enabled must be a boolean.')
        bounds = {'reverb': (0, .65), 'delay': (0, .5), 'delay_ms': (40, 2400),
                  'feedback': (0, .9), 'tone_hz': (300, 18000),
                  'noise_cut_db': (-90, -35), 'decay_seconds': (.5, 8),
                  'stereo_spread': (0, 1), 'bloom': (0, 1),
                  'drift': (0, 1), 'mist': (0, 1), 'reverse': (0, 1), 'prism': (0, 1),
                  'fuzz_mix': (0, 1), 'fuzz_drive': (0, 1), 'fuzz_tone_hz': (500, 12000),
                  'fuzz_level_db': (-24, 0), 'tremolo_depth': (0, 1), 'tremolo_hz': (.1, 20),
                  'tremolo_stereo': (0, 1), 'delay_right_ratio': (.25, 2),
                  'delay_crossfeed': (0, 1), 'delay_duck': (0, 1)}
        bounds.update(COMP_BOUNDS)
        bounds.update(PLAYFUL_BOUNDS)
        bounds.update(AMBIENT_BOUNDS)
        bounds.update(LOAFIAN_BOUNDS)
        for field, (low, high) in bounds.items():
            value = getattr(self, field)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f'{field} must be numeric.')
            if not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f'{field} must be between {low} and {high}.')
        if type(self.echo_pattern) is not str or self.echo_pattern not in ('pingpong', 'cascade', 'orbit', 'scatter', 'dub'):
            raise ValueError('Unknown echo pattern.')


def deep_sea():
    """An explicit sound preset; selecting a visual theme need not enable it."""
    return FXSettings(enabled=True, reverb=.55, decay_seconds=6.0, delay=.24,
                      delay_ms=525, feedback=.48, tone_hz=2400, noise_cut_db=-72)


_SMOOTH = round(.020*SR)
_CHUNK = 1024
_FIR_TAPS = 255
_DELAY_SIZE = round(3*2.400*SR)+1
_ECHO_RATIOS = (.5, 1.0, 1.5, 2.0, 2.5, 3.0)
# Positive weights sum to one per output channel. The feedback loop stays on
# the original main tap; spatial returns therefore cannot compound feedback.
_ECHO_WEIGHTS = {
    'scatter': ((.4, 0, .1, .3, 0, .2), (0, .3, .1, 0, .4, .2)),
    'dub': ((0, .7, 0, 0, 0, .3), (0, 0, .5, 0, .5, 0)),
    'pingpong': ((0, 1, 0, 0, 0, 0), (0, .10, 0, .90, 0, 0)),
    'cascade': ((.20, .50, 0, .30, 0, 0), (0, .20, .40, 0, .40, 0)),
    'orbit': ((0, .45, 0, .15, 0, .40), (0, .05, .45, 0, .50, 0)),
}
_COMB_LENGTHS = ((1423, 1543), (1789, 1861), (1999, 2081), (2137, 2251))
_DIFFUSER_LENGTHS = ((241, 307), (347, 419))
_NETWORK_CHUNK = min(min(pair) for pair in _DIFFUSER_LENGTHS)
_DIFFUSER_FEEDBACK = .6
_LIMIT = float(np.nextafter(np.float32(PEAK_CEILING), np.float32(0)))


class _Ramp:
    def __init__(self, value):
        self.value = self.target = float(value)
        self.remaining = 0
        self.step = 0.0

    def set(self, target):
        if target == self.target:
            return
        self.target = float(target)
        self.remaining = _SMOOTH
        self.step = (self.target-self.value)/_SMOOTH

    def take(self, count):
        result = np.full(count, self.target, dtype=np.float64)
        if self.remaining:
            advancing = min(count, self.remaining)
            result[:advancing] = self.value + self.step*np.arange(1, advancing+1)
            self.remaining -= advancing
            self.value = self.target if not self.remaining else float(result[advancing-1])
        return result


class _DelayTaps:
    """At most two stationary read taps and one deferred target, in frames.

    A convex crossfade also keeps the feedback return bounded. Progress uses an
    integer sample count so fade completion and pending changes do not depend on
    the caller's block partition or the reverb network's internal chunk sizes.
    """
    def __init__(self, samples):
        self.current = self.target = self.pending = int(samples)
        self.elapsed = _SMOOTH

    @property
    def remaining(self):
        return _SMOOTH - self.elapsed

    def _start_pending(self):
        if not self.remaining and self.pending != self.current:
            self.target = self.pending
            self.elapsed = 0

    def set(self, samples):
        self.pending = int(samples)
        self._start_pending()

    def advance(self, count):
        """Keep dormant spatial taps aligned without reading/allocating audio."""
        while count and self.remaining:
            advancing = min(count, self.remaining)
            self.elapsed += advancing
            count -= advancing
            if not self.remaining:
                self.current = self.target
                self._start_pending()

    def read(self, history, positions):
        if not self.remaining:
            return history[(positions - self.current) % len(history)]
        result = np.empty((len(positions), 2), dtype=np.float64)
        offset = 0
        while offset < len(positions):
            if not self.remaining:
                result[offset:] = history[(positions[offset:] - self.current) % len(history)]
                break
            count = min(len(positions) - offset, self.remaining)
            where = positions[offset:offset + count]
            before = history[(where - self.current) % len(history)]
            after = history[(where - self.target) % len(history)]
            blend = ((self.elapsed + np.arange(1, count + 1)) / _SMOOTH)[:, None]
            result[offset:offset + count] = before * (1 - blend) + after * blend
            offset += count
            self.elapsed += count
            if not self.remaining:
                self.current = self.target
                self._start_pending()
        return result


def _lowpass_kernel(cutoff):
    positions = np.arange(_FIR_TAPS, dtype=np.float64)-(_FIR_TAPS-1)/2
    normalized = cutoff/SR
    kernel = 2*normalized*np.sinc(2*normalized*positions)*np.blackman(_FIR_TAPS)
    return kernel/kernel.sum()


class StereoEffects:
    """Serial block processor with fixed buffers and conservative final peak guard.

    process accepts arbitrary block lengths, including empty blocks. Its only
    full-size allocation is the returned stereo array; internal work is chunked.
    Bypass returns input samples unchanged. Fuzz deliberately adds saturation
    and harmonic energy; its level control attenuates its return. The final
    peak guard only clips excessive peaks and never normalizes quiet input.
    """
    def __init__(self, settings=None):
        self.settings = self._require(settings if settings is not None else FXSettings())
        self._delay = np.zeros((_DELAY_SIZE, 2), dtype=np.float64)
        self._combs = [[np.zeros(length, dtype=np.float64) for length in pair] for pair in _COMB_LENGTHS]
        self._diffusers = [[np.zeros(length, dtype=np.float64) for length in pair] for pair in _DIFFUSER_LENGTHS]
        self._filter_history = np.zeros((_FIR_TAPS-1, 2), dtype=np.float64)
        self._atmosphere = Atmosphere()
        self._dreams = DreamTrails()
        self._hold = SpaceHold()
        self.last_peak_limited = False
        self.reset()

    @staticmethod
    def _require(settings):
        if not isinstance(settings, FXSettings):
            raise ValueError('Expected validated FXSettings.')
        return settings

    def _comb_gain(self, delay):
        # A recirculating impulse falls 60 dB over the chosen decay duration.
        return 10**(-3*(delay/SR)/self.settings.decay_seconds)

    def reset(self):
        self._delay.fill(0)
        for bank in (self._combs, self._diffusers):
            for pair in bank:
                for line in pair:
                    line.fill(0)
        self._filter_history.fill(0)
        self._atmosphere.set_amounts(self.settings.bloom, self.settings.drift, self.settings.mist)
        self._atmosphere.reset()
        self._dreams.set_amounts(self.settings.reverse, self.settings.prism)
        self._dreams.reset()
        self._hold.reset()
        self._compressor = Compressor(self.settings, _Ramp)
        self._pedals = PedalEffects(self.settings, _Ramp)
        self._playful = PlayfulPedals(self.settings, _Ramp)
        self._loafian = LoafianPedals(self.settings, _Ramp)
        self._ambient = AmbientPedals(self.settings,_Ramp,_DelayTaps)
        self._right_taps = _DelayTaps(round(self.settings.delay_ms*SR/1000*self.settings.delay_right_ratio))
        self._crossfeed = _Ramp(self.settings.delay_crossfeed)
        self._duck = _Ramp(self.settings.delay_duck)
        self._duck_envelope = 0.
        self._clock = 0
        self._reverb_mix = _Ramp(0)
        self._delay_mix = _Ramp(0)
        if self.settings.enabled:
            self._reverb_mix.set(self.settings.reverb)
            self._delay_mix.set(self.settings.delay)
        self._feedback = _Ramp(self.settings.feedback)
        self._delay_taps = _DelayTaps(round(self.settings.delay_ms*SR/1000))
        self._spatial_taps = [_DelayTaps(round(self.settings.delay_ms*SR/1000*ratio))
                              for ratio in _ECHO_RATIOS]
        self._stereo_spread = _Ramp(0)
        if self.settings.enabled:
            self._stereo_spread.set(self.settings.stereo_spread)
        self._pattern_from = self._pattern_to = np.asarray(_ECHO_WEIGHTS[self.settings.echo_pattern], dtype=np.float64)
        self._pattern_blend = _Ramp(1)
        self._comb_gains = [[_Ramp(self._comb_gain(length)) for length in pair] for pair in _COMB_LENGTHS]
        self._filter_from = self._filter_to = _lowpass_kernel(self.settings.tone_hz)
        self._filter_blend = _Ramp(1)
        self.last_peak_limited = False

    def set_settings(self, settings):
        settings = self._require(settings)
        old = self.settings
        if settings == old:
            return
        self.settings = settings
        if settings.enabled != old.enabled:
            self.reset()
            return
        self._reverb_mix.set(settings.reverb if settings.enabled else 0)
        self._delay_mix.set(settings.delay if settings.enabled else 0)
        self._feedback.set(settings.feedback)
        self._compressor.set_settings(settings)
        self._pedals.set_settings(settings)
        self._playful.set_settings(settings)
        self._loafian.set_settings(settings)
        self._right_taps.set(round(settings.delay_ms*SR/1000*settings.delay_right_ratio))
        self._crossfeed.set(settings.delay_crossfeed)
        self._duck.set(settings.delay_duck)
        self._atmosphere.set_amounts(settings.bloom, settings.drift, settings.mist)
        self._dreams.set_amounts(settings.reverse, settings.prism)
        self._ambient.set_settings(settings)
        self._delay_taps.set(round(settings.delay_ms*SR/1000))
        for tap, ratio in zip(self._spatial_taps, _ECHO_RATIOS):
            tap.set(round(settings.delay_ms*SR/1000*ratio))
        self._stereo_spread.set(settings.stereo_spread)
        if settings.echo_pattern != old.echo_pattern:
            blend = self._pattern_blend.value
            self._pattern_from = (1-blend)*self._pattern_from + blend*self._pattern_to
            self._pattern_to = np.asarray(_ECHO_WEIGHTS[settings.echo_pattern], dtype=np.float64)
            self._pattern_blend = _Ramp(0)
            self._pattern_blend.set(1)
        for ramps, lengths in zip(self._comb_gains, _COMB_LENGTHS):
            for ramp, length in zip(ramps, lengths):
                ramp.set(self._comb_gain(length))
        if settings.tone_hz != old.tone_hz:
            blend = self._filter_blend.value
            self._filter_from = (1-blend)*self._filter_from + blend*self._filter_to
            self._filter_to = _lowpass_kernel(settings.tone_hz)
            self._filter_blend = _Ramp(0)
            self._filter_blend.set(1)

    def _network(self, source):
        count = len(source)
        position = self._clock + np.arange(count)
        threshold = 10**(self.settings.noise_cut_db/20)
        level_squared = np.max(source*source, axis=1)
        soft_gate = level_squared/(level_squared+threshold*threshold)
        excitation = source*soft_gate[:, None]

        # Read all taps before writing the current chunk. The minimum delay is
        # longer than each chunk, so no per-sample Python recursion is necessary.
        echo = self._delay_taps.read(self._delay, position)
        if self.settings.delay_right_ratio != 1 or self._right_taps.remaining:
            right = self._right_taps.read(self._delay, position)
            echo = echo.copy()
            echo[:, 1] = right[:, 1]
        else:
            self._right_taps.advance(count)
        spatial = self._stereo_return(echo, position)
        feedback_echo = echo
        if self._crossfeed.target or self._crossfeed.remaining:
            cross = self._crossfeed.take(count)[:, None]
            feedback_echo = echo*(1-cross)+echo[:, ::-1]*cross
        self._delay[position % _DELAY_SIZE] = excitation + feedback_echo*self._feedback.take(count)[:, None]
        # Peak follower with 150 ms release, vectorized and block invariant.
        if self._duck.target or self._duck.remaining:
            release = np.exp(-np.arange(1, count+1)/(SR*.150))
            envelope = np.maximum.accumulate(np.maximum(np.sqrt(level_squared)/release, self._duck_envelope))*release
            self._duck_envelope = float(envelope[-1])
            spatial = spatial/(1+20*envelope[:, None]*self._duck.take(count)[:, None])

        room = np.zeros((count, 2), dtype=np.float64)
        spread = .8*excitation + .2*excitation[:, ::-1]
        for pair, ramps in zip(self._combs, self._comb_gains):
            for channel, (line, gain) in enumerate(zip(pair, ramps)):
                indices = position % len(line)
                previous = line[indices].copy()
                line[indices] = spread[:, channel]*.2 + previous*gain.take(count)
                room[:, channel] += previous*.25
        for pair in self._diffusers:
            for channel, line in enumerate(pair):
                indices = position % len(line)
                previous = line[indices].copy()
                value = previous-_DIFFUSER_FEEDBACK*room[:, channel]
                line[indices] = room[:, channel]+_DIFFUSER_FEEDBACK*value
                room[:, channel] = value
        self._clock += count
        return room*self._reverb_mix.take(count)[:, None] + spatial*self._delay_mix.take(count)[:, None]

    def _stereo_return(self, echo, position):
        count = len(position)
        if self._stereo_spread.target == 0 and not self._stereo_spread.remaining:
            for tap in self._spatial_taps:
                tap.advance(count)
            if self._pattern_blend.remaining:
                self._pattern_blend.take(count)
            return echo
        # A mono-summed wet input gets distinct left/right rhythmic arrivals;
        # the original stereo dry signal and classic return remain available.
        mono = np.empty((count, len(_ECHO_RATIOS)), dtype=np.float64)
        for index, (ratio, tap) in enumerate(zip(_ECHO_RATIOS, self._spatial_taps)):
            if ratio == 1:
                delayed = echo
                tap.advance(count)
            else:
                delayed = tap.read(self._delay, position)
            mono[:, index] = .5*(delayed[:, 0] + delayed[:, 1])
        patterned = mono @ self._pattern_to.T
        if self._pattern_blend.remaining:
            blend = self._pattern_blend.take(count)[:, None]
            patterned = (mono @ self._pattern_from.T)*(1-blend) + patterned*blend
        spread = self._stereo_spread.take(count)[:, None]
        return echo*(1-spread) + patterned*spread

    def _filter(self, wet):
        joined = np.concatenate((self._filter_history, wet), axis=0)
        current = np.column_stack([np.convolve(joined[:, ch], self._filter_to, mode='valid') for ch in (0, 1)])
        if self._filter_blend.remaining:
            previous = np.column_stack([np.convolve(joined[:, ch], self._filter_from, mode='valid') for ch in (0, 1)])
            blend = self._filter_blend.take(len(wet))[:, None]
            current = previous*(1-blend)+current*blend
        self._filter_history[:] = joined[-(_FIR_TAPS-1):]
        return current

    @property
    def gain_reduction_db(self):
        return self._compressor.gain_reduction_db if self.settings.enabled else 0.

    @property
    def held_space_status(self):
        return self._hold.snapshot

    def capture_space(self):
        """Audio-owner operation; never arm a future automatic capture."""
        return self.settings.enabled and self._hold.capture()

    def release_space(self):
        self._hold.release()

    def reset_space(self):
        self._hold.reset()

    def set_held_space_level(self, value):
        self._hold.set_level(value)

    def process(self, audio):
        values = np.asarray(audio)
        if values.ndim != 2 or values.shape[1] != 2 or values.dtype.kind != 'f':
            raise ValueError('Effects require floating-point stereo sample frames.')
        if not np.isfinite(values).all():
            raise ValueError('Effects require finite samples.')
        self.last_peak_limited = False
        if not self.settings.enabled:
            return values.copy()
        output = np.empty(values.shape, dtype=np.float32)
        for start in range(0, len(values), _CHUNK):
            count = min(_CHUNK, len(values)-start)
            source = np.clip(values[start:start+count], -_LIMIT, _LIMIT).astype(np.float64)
            source = self._compressor.process(source)
            source = self._pedals.process(source)
            source = self._playful.process(source)
            if self._loafian.active:source = self._loafian.process(source)
            wet = np.empty((count, 2), dtype=np.float64)
            for offset in range(0, count, _NETWORK_CHUNK):
                wet[offset:offset+_NETWORK_CHUNK] = self._network(source[offset:offset+_NETWORK_CHUNK])
            wet = self._atmosphere.process(source, wet)
            if self._dreams.active:wet += self._dreams.process(source)
            if self._ambient.active:wet += self._ambient.process(source)
            spatial = self._filter(wet)
            mix = getattr(self,'band_mix',None)
            result = source+(mix.process(5,start,spatial) if mix is not None else spatial)
            # Record the existing mix before the held return is added. It can
            # never feed itself or the FX network. Skip addition while inactive
            # to preserve the exact historical source samples.
            held = self._hold.active
            bed = self._hold.process(result, dry=values[start:start+count])
            if held:result += mix.process(5,start,bed) if mix is not None else bed
            self.last_peak_limited |= bool(np.any(np.abs(result) > _LIMIT))
            np.clip(result, -_LIMIT, _LIMIT, out=result)
            output[start:start+count] = result
        return output
