"""Serial fuzz and tremolo; no threads or devices. Zero amounts are exact bypass."""
import numpy as np
from .engine import SR


def _tone(hz):
    t = np.arange(63, dtype=np.float64)-31
    kernel = 2*hz/SR*np.sinc(2*hz/SR*t)*np.blackman(63)
    return kernel/kernel.sum()


class PedalEffects:
    def __init__(self, settings, ramp):
        self.ramp = ramp
        self.reset(settings)

    def reset(self, settings):
        self.settings = settings
        self.controls = {name: self.ramp(getattr(settings, name)) for name in
                         ('fuzz_mix', 'fuzz_drive', 'fuzz_level_db', 'tremolo_depth',
                          'tremolo_hz', 'tremolo_stereo')}
        for name in ('fuzz_mix', 'tremolo_depth'):
            self.controls[name] = self.ramp(0)
            self.controls[name].set(getattr(settings, name))
        self.history = np.zeros((62, 2))
        self.kernel_from = self.kernel_to = _tone(settings.fuzz_tone_hz)
        self.blend = self.ramp(1)
        self.phase = 0.

    def set_settings(self, settings):
        if settings.fuzz_tone_hz != self.settings.fuzz_tone_hz:
            amount = self.blend.value
            self.kernel_from = self.kernel_from*(1-amount)+self.kernel_to*amount
            self.kernel_to = _tone(settings.fuzz_tone_hz)
            self.blend = self.ramp(0)
            self.blend.set(1)
        for name, control in self.controls.items():
            control.set(getattr(settings, name))
        self.settings = settings

    def process(self, source):
        count = len(source)
        c = self.controls
        # Defaults take the original sample path with no new signal processing.
        if c['fuzz_mix'].target or c['fuzz_mix'].remaining:
            mix = c['fuzz_mix'].take(count)[:, None]
            drive = 2+62*c['fuzz_drive'].take(count)[:, None]
            wet = .28*np.tanh(source*drive)
            joined = np.concatenate((self.history, wet))
            filtered = np.column_stack([np.convolve(joined[:, ch], self.kernel_to, 'valid') for ch in (0, 1)])
            if self.blend.remaining:
                old = np.column_stack([np.convolve(joined[:, ch], self.kernel_from, 'valid') for ch in (0, 1)])
                blend = self.blend.take(count)[:, None]
                filtered = old*(1-blend)+filtered*blend
            self.history[:] = joined[-62:]
            filtered *= 10**(c['fuzz_level_db'].take(count)[:, None]/20)
            source = source*(1-mix)+filtered*mix
        else:
            self.history.fill(0)
            for control in (c['fuzz_drive'], c['fuzz_level_db'], self.blend):
                if control.remaining:
                    control.take(count)
        if c['tremolo_depth'].target or c['tremolo_depth'].remaining:
            depth = c['tremolo_depth'].take(count)[:, None]
            phases = self.phase + np.cumsum(c['tremolo_hz'].take(count))*2*np.pi/SR
            self.phase = float(phases[-1] % (2*np.pi))
            stereo = c['tremolo_stereo'].take(count)*np.pi
            wave = np.column_stack((np.sin(phases), np.sin(phases+stereo)))
            source = source*(1-depth*(.5+.5*wave))
        else:
            for control in (c['tremolo_hz'], c['tremolo_stereo']):
                if control.remaining:
                    control.take(count)
        return source
