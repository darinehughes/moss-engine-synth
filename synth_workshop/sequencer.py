"""Bounded, device-free metered sequencer. UI requests; audio owns the clock."""
from dataclasses import dataclass, asdict
import math
import threading
import numpy as np
from .engine import SR, NoteEvent
from .realtime import RealtimeSynth
from .time_signatures import checked_meter

DIVISIONS = {'1/4': 1., '1/8': .5, '1/16': .25}


@dataclass(frozen=True)
class Step:
    note: int | None = None
    velocity: int = 72

    def __post_init__(self):
        if self.note is not None and (type(self.note) is not int or not 36 <= self.note <= 96):
            raise ValueError('Step notes must be MIDI 36–96, or a rest.')
        if type(self.velocity) is not int or not 1 <= self.velocity <= 127:
            raise ValueError('Step velocity must be 1–127.')


@dataclass(frozen=True)
class SequencePattern:
    steps: tuple[Step, ...] = tuple(Step(n) for n in
        (60, None, 64, None, 67, None, 72, 67, 60, None, 63, None, 67, 70, 67, None))
    division: str = '1/16'
    gate: float = .65
    swing: float = 0.
    meter: str = '4/4'

    def __post_init__(self):
        size=checked_meter(self.meter).steps
        if type(self.steps) is not tuple or len(self.steps) != size or any(not isinstance(s, Step) for s in self.steps):
            raise ValueError(f'A {self.meter} sequence must contain exactly {size} validated steps.')
        if type(self.division) is not str or self.division not in DIVISIONS:
            raise ValueError('Unknown sequencer step division.')
        for name, low, high in (('gate', .1, .95), ('swing', 0, .45)):
            value = getattr(self, name)
            if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f'Sequence {name} must be between {low} and {high}.')

    def boundary(self, index, bpm):
        return round((index + (self.swing if index % 2 else 0))*SR*60/bpm*DIVISIONS[self.division])

    def to_dict(self):
        return {'version': 2, 'steps': [asdict(s) for s in self.steps],
                'division': self.division, 'gate': self.gate, 'swing': self.swing,'meter':self.meter}

    @property
    def bars(self):return round(len(self.steps)*DIVISIONS[self.division]/checked_meter(self.meter).quarters)

    def grid_lines(self):
        """Step positions of bar and musical beat lines, including split steps."""
        meter=checked_meter(self.meter);positions=[]
        unit=.5/DIVISIONS[self.division]
        for bar in range(self.bars):
            position=bar*meter.quarters/DIVISIONS[self.division]
            for beat,group in enumerate(meter.beat_groups):
                positions.append((position,beat==0,bar+1))
                position+=group*unit
        positions.append((float(len(self.steps)),True,self.bars+1))
        return tuple(positions)

    @classmethod
    def from_dict(cls, value):
        fields={'version','steps','division','gate','swing'}
        if type(value) is dict and value.get('version')==2:fields.add('meter')
        if type(value) is not dict or set(value)!=fields or type(value['version']) is not int or value['version'] not in (1,2):
            raise ValueError('Unknown or incomplete sequence format.')
        meter=value.get('meter','4/4')
        if type(value['steps']) is not list or len(value['steps']) != checked_meter(meter).steps:
            raise ValueError('Sequence length does not match its meter.')
        steps=[]
        for step in value['steps']:
            if type(step) is not dict or set(step) != {'note','velocity'}:
                raise ValueError('Invalid sequence step.')
            steps.append(Step(**step))
        return cls(tuple(steps), value['division'], value['gate'], value['swing'],meter)


def checked_tempo(bpm):
    if type(bpm) not in (int,float) or not math.isfinite(bpm) or not 60 <= bpm <= 160:
        raise ValueError('Sequencer tempo must be 60–160 BPM.')
    return float(bpm)


def sequence_events(pattern, bpm):
    bpm = checked_tempo(bpm)
    events=[]
    for i, step in enumerate(pattern.steps):
        if step.note is not None:
            begin, end = pattern.boundary(i,bpm), pattern.boundary(i+1,bpm)
            gate=max(1,round((end-begin)*pattern.gate))
            events.append(NoteEvent(step.note,begin/SR,gate/SR,step.velocity))
    return tuple(events)


class Sequencer:
    """Separate voice pool prevents generated note-offs cutting MIDI-held notes.

    Block-local note events can drive Duet, but never train the human-performance
    learner. Pattern/tempo edits take effect at the next loop boundary. Start
    and Stop are explicit, coalesced requests; loading a pattern never starts it.
    """
    def __init__(self, preset=None, synth=None):
        self.synth = synth if synth is not None else RealtimeSynth(preset, max_voices=8)
        self.pattern = SequencePattern()
        self.bpm = 96.
        self._lock = threading.Lock()
        self._request = self._edit = self._pending = None
        self._running = False
        self._loop = True
        self._clock = self._index = 0
        self._off = self._note = None
        self.snapshot = (False, -1, False)
        self.block_events=()
        self.block_start=(None,72,96.,'4/4')
        self.playing_steps=16
        self._velocity=72

    def configure(self, pattern, bpm):
        if not isinstance(pattern, SequencePattern):
            raise ValueError('Expected a sequence pattern.')
        bpm = checked_tempo(bpm)
        with self._lock:
            self._edit = (pattern, bpm)

    def play(self, pattern, bpm, *, loop=True):
        if not isinstance(pattern, SequencePattern) or type(loop) is not bool:
            raise ValueError('Expected a sequence pattern and boolean loop flag.')
        bpm = checked_tempo(bpm)
        with self._lock:
            self._request = ('play', pattern, bpm, loop)
            self._edit = None

    def stop(self):
        with self._lock:
            self._request = ('stop',)

    def _commands(self):
        with self._lock:
            request, edit = self._request, self._edit
            self._request = self._edit = None
        if request:
            self.synth.panic()
            self._running = request[0] == 'play'
            self._off = self._note = None
            self._clock = self._index = 0
            self._pending = None
            if self._running:
                _, self.pattern, self.bpm, self._loop = request
        if edit:
            if self._running:
                self._pending = edit
            else:
                self.pattern, self.bpm = edit
        return request

    def render(self, frames, preset=None):
        if type(frames) is not int or not 1 <= frames <= 16384:
            raise ValueError('Sequence blocks must contain 1–16384 frames.')
        request=self._commands()
        events=[(0,'reset',None,0,self.bpm,self.pattern.meter)] if request else []
        self.block_start=(self._note,self._velocity,self.bpm,self.pattern.meter)
        if preset is not None and preset != self.synth.preset:
            self.synth.set_preset(preset)
        result=np.empty((frames,2),np.float32)
        offset=0
        while offset < frames:
            if self._off is not None and self._clock >= self._off:
                events.append((offset,'off',self._note,0,self.bpm,self.pattern.meter))
                self.synth.note_off(self._note)
                self._off = self._note = None
            if self._running and self._clock >= self.pattern.boundary(self._index,self.bpm):
                if self._index and self._index % len(self.pattern.steps) == 0:
                    if not self._loop:
                        self._running = False
                    elif self._pending:
                        self.pattern,self.bpm = self._pending
                        events.append((offset,'tempo',None,0,self.bpm,self.pattern.meter))
                        self._pending = None
                        self._clock = self._index = 0
                if self._running:
                    step=self.pattern.steps[self._index%len(self.pattern.steps)]
                    begin=self.pattern.boundary(self._index,self.bpm)
                    end=self.pattern.boundary(self._index+1,self.bpm)
                    if step.note is not None:
                        events.append((offset,'on',step.note,step.velocity,self.bpm,self.pattern.meter))
                        self._velocity=step.velocity
                        self.synth.note_on(step.note,step.velocity)
                        self._note=step.note
                        self._off=begin+max(1,round((end-begin)*self.pattern.gate))
                    self._index+=1
            count=frames-offset
            if self._running:
                count=min(count,self.pattern.boundary(self._index,self.bpm)-self._clock)
            if self._off is not None:
                count=min(count,self._off-self._clock)
            result[offset:offset+count]=self.synth.render(count)
            self._clock+=count
            offset+=count
        self.playing_steps=len(self.pattern.steps)
        self.snapshot=(self._running,(self._index-1)%self.playing_steps if self._running else -1,self._pending is not None)
        self.block_events=tuple(events)
        return result
