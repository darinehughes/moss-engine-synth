"""Stationary snapshots along a musical texture journey; no timers or audio."""
from dataclasses import dataclass, replace
import math
from .effects import FXSettings
from .soundscapes import choose_soundscape


TRAVEL_SECONDS = {'8 seconds': 8., '16 seconds': 16., '32 seconds': 32.}
MOVING_FIELDS = ('reverb', 'delay', 'feedback', 'tone_hz', 'decay_seconds',
                 'stereo_spread', 'bloom', 'drift', 'mist', 'reverse', 'prism',
                 'delay_crossfeed', 'delay_duck', 'cathedral_mix', 'cathedral_seconds', 'lantern_mix')


def unit(value):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError('Choose a position between Here and There.')
    return float(value)


@dataclass(frozen=True)
class SpaceJourney:
    start: FXSettings
    destination: str

    def __post_init__(self):
        if not isinstance(self.start, FXSettings) or not self.start.enabled:
            raise ValueError('Choose an active soundscape first.')
        choose_soundscape(self.start, self.destination)

    def at(self, position):
        position = unit(position)
        if position == 0:return self.start
        target = choose_soundscape(self.start, self.destination)
        values = {}
        for name in MOVING_FIELDS:
            first, last = getattr(self.start, name), getattr(target, name)
            # Perceptual cutoff motion; every other amount moves linearly.
            values[name] = (math.exp(math.log(first)*(1-position)+math.log(last)*position)
                            if name == 'tone_hz' else first+(last-first)*position)
        # Delay times, pattern, gate and every non-space pedal remain fixed.
        return replace(self.start, **values)

    @staticmethod
    def progress(start, elapsed, seconds):
        start = unit(start)
        if (type(elapsed) not in (int, float) or not math.isfinite(elapsed)
                or type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds <= 0):
            raise ValueError('Choose a finite travel time.')
        fraction = max(0., min(1., elapsed/seconds))
        eased = fraction*fraction*(3-2*fraction)
        return start+(1-start)*eased
