"""Device-free MIDI routing and sample-frame arpeggiation for MES.

Native callbacks and Tk only enqueue commands. The audio worker owns the synth,
held-note state, and arp clock. Importing this module never opens a device.
"""
from collections import OrderedDict, deque
from dataclasses import dataclass, replace
import math
import threading
import numpy as np
from .engine import NoteEvent, SR, PEAK_CEILING
from .duet import Duet, DuetSettings, SCALES
from .presets import BOUNDS, Preset, factory
from .expanded_voices import SUSTAINED

DIVISIONS = {'1/4': 1.0, '1/8': .5, '1/16': .25}
DIRECTIONS = ('Up', 'Down', 'Up & down', 'As played')
PARAMETERS = tuple(BOUNDS)
HOLD_TARGET = 'hold_space'
MAPPING_TARGETS = (*PARAMETERS, HOLD_TARGET)
CONFIG_COMMANDS = frozenset(('preset', 'pulse', 'arp', 'prediction', 'duet', 'scale_guard', 'garden_pattern', 'audition', 'channel', 'mappings', 'clear_mapping'))
MAX_BLOCK_FRAMES = 16384


@dataclass(frozen=True)
class ArpSettings:
    enabled: bool = False
    bpm: float = 96.0
    division: str = '1/8'
    direction: str = 'Up'
    octaves: int = 1
    gate: float = .65
    latch: bool = False

    def __post_init__(self):
        if type(self.enabled) is not bool or type(self.latch) is not bool:
            raise ValueError('Arp enabled and latch must be booleans.')
        if type(self.octaves) is not int or not 1 <= self.octaves <= 3:
            raise ValueError('Arp octave range must be 1–3.')
        for value in (self.bpm, self.gate):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError('Arp tempo and gate must be finite numbers.')
        if not 60 <= self.bpm <= 160 or not .1 <= self.gate <= .95:
            raise ValueError('Arp tempo must be 60–160 BPM and gate 10–95%.')
        if self.division not in DIVISIONS or self.direction not in DIRECTIONS:
            raise ValueError('Unknown arp division or direction.')

    @property
    def step_frames(self):
        return SR*60/self.bpm*DIVISIONS[self.division]


def _notes(notes):
    result = []
    for note in notes:
        if type(note) is not int or not 36 <= note <= 96:
            raise ValueError('Preview notes must be MIDI 36–96.')
        if note not in result:
            result.append(note)
    if len(result) > 32:
        raise ValueError('At most 32 preview notes are supported.')
    return result


def arp_pattern(notes, settings):
    """Shared pitch ordering for the live arp and editable export guide."""
    pitches = _notes(notes)
    expanded = list(dict.fromkeys(n+12*o for o in range(settings.octaves)
                                  for n in pitches if n+12*o <= 96))
    if settings.direction != 'As played':
        expanded.sort(reverse=settings.direction == 'Down')
    if settings.direction == 'Up & down' and len(expanded) > 2:
        expanded += expanded[-2:0:-1]
    return tuple(expanded)


def _validate_prediction(plan):
    if plan is None:
        return None
    from .generative import PredictionPlan
    if not isinstance(plan, PredictionPlan):
        raise ValueError('Expected an immutable prediction plan or None.')
    return plan


def choose_arp_step(pitches, index, last_pitch, prediction=None):
    """Bounded choice from allowed pitches; all model work happens elsewhere."""
    normal = pitches[index % len(pitches)]
    if prediction is None or not prediction.use or not prediction.use[index % len(prediction.use)]:
        return normal, 1.0
    slot = index % len(prediction.use)
    if last_pitch is None:
        return normal, prediction.rhythms[slot]
    target = last_pitch + prediction.intervals[slot]
    return min(pitches, key=lambda pitch: abs(pitch-target)), prediction.rhythms[slot]


def make_arp_events(notes, settings, bars=2, velocity=72, prediction=None):
    """Finite snapshot of the live arp's seeded pitch and sample-frame schedule."""
    if not isinstance(settings, ArpSettings):
        raise ValueError('Expected ArpSettings.')
    if type(bars) is not int or not 1 <= bars <= 4:
        raise ValueError('Arp export must be 1–4 bars.')
    if type(velocity) is not int or not 1 <= velocity <= 127:
        raise ValueError('Velocity must be 1–127.')
    prediction = _validate_prediction(prediction)
    pattern = arp_pattern(notes, settings)
    if not pattern:
        raise ValueError('Choose at least one note for the arpeggiator.')
    music_frames = round(bars*4*60/settings.bpm*SR)
    events, units, last_pitch = [], 0.0, None
    while (start := round(units*settings.step_frames)) < music_frames:
        if len(events) == 64:
            raise ValueError('Arp export exceeds the 64-note preview limit.')
        pitch, scale = choose_arp_step(pattern, len(events), last_pitch, prediction)
        gate_frames = min(music_frames-start, max(1, round(settings.step_frames*scale*settings.gate)))
        events.append(NoteEvent(pitch, start/SR, gate_frames/SR, velocity))
        units += scale
        last_pitch = pitch
    return tuple(events)


def _validated_mappings(data):
    if not isinstance(data, dict) or set(data) != {'schema_version', 'mappings'}:
        raise ValueError('Expected a MES MIDI mapping document.')
    if type(data['schema_version']) is not int or data['schema_version'] not in (1, 2):
        raise ValueError('Unsupported MIDI mapping version.')
    targets = PARAMETERS if data['schema_version'] == 1 else MAPPING_TARGETS
    entries = data['mappings']
    if not isinstance(entries, list) or len(entries) > len(targets):
        raise ValueError('Invalid MIDI mapping list.')
    result = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {'parameter', 'channel', 'cc'}:
            raise ValueError('Invalid MIDI mapping entry.')
        parameter, channel, cc = entry['parameter'], entry['channel'], entry['cc']
        if parameter not in targets or type(channel) is not int or not 0 <= channel < 16:
            raise ValueError('Invalid MIDI mapping target or channel.')
        if type(cc) is not int or not 0 <= cc < 120 or cc == 64:
            raise ValueError('Sustain and channel-mode controls cannot be learned.')
        if parameter in result or (channel, cc) in result.values():
            raise ValueError('MIDI mappings must use unique targets and controls.')
        result[parameter] = (channel, cc)
    return result


class MidiRuntime:
    def __init__(self, preset=None, synth=None, queue_limit=256, *, on_note=None, on_advance=None, on_control=None):
        self.preset = preset or factory()
        if not isinstance(self.preset, Preset):
            raise ValueError('Expected a MES preset.')
        if synth is None:
            from .realtime import RealtimeSynth
            synth = RealtimeSynth(self.preset)
        if type(queue_limit) is not int or not 8 <= queue_limit <= 4096:
            raise ValueError('MIDI queue capacity must be 8–4096.')
        self.synth = synth
        self.duet = Duet()
        self.scale_guard = False  # UI opts in; offline/native callers retain their existing behavior.
        if any(hook is not None and not callable(hook) for hook in (on_note, on_advance, on_control)):
            raise ValueError('Observation hooks must be callable or None.')
        self._on_note, self._on_advance = on_note, on_advance
        # Performance actions run on the render owner, never the native MIDI
        # callback or UI poll. The caller supplies only owner-safe DSP work.
        self._on_control = on_control
        self._hold_down = False
        self._hold_armed = True
        self._queue_limit = queue_limit
        self._commands = deque()
        self._queue_lock = threading.Lock()
        self._emergency = False
        self._overloaded = False
        self._notices = OrderedDict()
        self._notice_lock = threading.Lock()
        self._mapping_lock = threading.Lock()
        self._revision_lock = threading.Lock()
        self._preset_revision = 0
        self._applied_revision = 0
        self._mappings = {}
        self._learning = None
        self._channel = None
        self._physical = {}
        self._sustained = {}
        self._latched = {}
        self._preview = {}
        self._pedals = set()
        self._sequence = 0
        self._clock = 0
        self.arp = ArpSettings()
        from .pulse import Pulse
        self.pulse = Pulse()
        self.pulse_allowed = True
        self.prediction = None
        self.audition='Together'
        self._listen_gain=np.ones(2)
        self._listen_target=np.ones(2)
        self._listen_step=np.zeros(2)
        self._listen_remaining=0
        self._arp_origin = None
        self._arp_step = 0
        self._arp_index = 0
        self._arp_off = None
        self._arp_active = None
        self._arp_last_pitch = None

    @property
    def active_voice_count(self):
        return self.synth.active_voice_count

    @property
    def preset_revision(self):
        """Latest accepted UI preset request; notices from older revisions are stale."""
        with self._revision_lock:
            return self._preset_revision

    def _notify(self, kind, **values):
        # Retain both edges of a tap between UI polls, while still coalescing
        # repeated edges and bounding the queue. Final edge stays last.
        key = (kind, values.get('parameter'), values.get('channel'), values.get('note'), values.get('on'))
        with self._notice_lock:
            self._notices.pop(key, None)
            self._notices[key] = dict(type=kind, **values)
            while len(self._notices) > 128:
                self._notices.popitem(last=False)

    def poll_notifications(self):
        with self._notice_lock:
            values = list(self._notices.values())
            self._notices.clear()
        return values

    def _enqueue(self, kind, *values):
        with self._queue_lock:
            if self._overloaded:
                return False
            if len(self._commands) >= self._queue_limit:
                self._commands = deque(command for command in self._commands if command[0] in CONFIG_COMMANDS)
                self._emergency = True
                self._overloaded = True
                self._notify('overflow', message='MIDI input overflow; held notes were cleared.')
                return False
            self._commands.append((kind, values))
        return True

    def submit_message(self, packed):
        if type(packed) is not int or not 0 <= packed <= 0xffffffff:
            return False
        return self._enqueue('midi', packed)

    def set_preset(self, preset):
        if not isinstance(preset, Preset):
            raise ValueError('Expected a MES preset.')
        with self._revision_lock:
            revision = self._preset_revision + 1
            accepted = self._enqueue('preset', preset, revision)
            if accepted:
                self._preset_revision = revision
            return accepted

    def set_arp(self, settings):
        if not isinstance(settings, ArpSettings):
            raise ValueError('Expected ArpSettings.')
        return self._enqueue('arp', settings)

    def set_prediction(self, plan):
        return self._enqueue('prediction', _validate_prediction(plan))

    def set_scale_guard(self, enabled):
        if type(enabled) is not bool:
            raise ValueError('Safe keys must be on or off.')
        return self._enqueue('scale_guard', enabled)

    def _allows_note(self, note):
        harmony = self.duet.settings
        return not self.scale_guard or (note-harmony.key)%12 in SCALES[harmony.scale]

    def set_duet(self, settings):
        if not isinstance(settings, DuetSettings):
            raise ValueError('Expected duet settings.')
        return self._enqueue('duet', settings)

    def set_garden_pattern(self,pattern):
        from .drums import DrumPattern
        if not isinstance(pattern,DrumPattern):raise ValueError('Expected a drum pattern.')
        return self._enqueue('garden_pattern',pattern)

    def set_band_lead(self, enabled):
        if type(enabled) is not bool:
            raise ValueError('Band lead must be a boolean.')
        # A performance gesture, deliberately excluded from CONFIG_COMMANDS:
        # Stop/overflow must discard queued handoffs rather than rearm them.
        return self._enqueue('band_lead',enabled)

    def _human_onset(self, note, velocity):
        if self.following_pulse:
            self.pulse.observe(self._clock)
        if self.duet.settings.follow=='My playing':self.duet.observe(note, velocity, self._clock)
        self._observe(self._on_note, note, velocity, self._clock)

    @property
    def following_pulse(self):
        from .jam_styles import GROWING_BEHAVIORS
        d=self.duet.settings
        return (self.pulse_allowed and self.pulse.enabled and d.enabled and d.follow=='My playing'
                and d.mode=='Chords & bass' and d.behavior in GROWING_BEHAVIORS)

    def follow_tempo(self,enabled):
        if type(enabled) is not bool:raise ValueError('Choose a tempo mode.')
        return self._enqueue('pulse',enabled)

    def finish_song(self):
        return self._enqueue('finish_song')

    def set_audition(self,mode):
        if mode not in ('Together','Lead only','Partner only'):raise ValueError('Unknown listening mode.')
        return self._enqueue('audition',mode)

    def _observe(self, callback, *values):
        if callback is not None:
            try:
                callback(*values)
            except Exception:
                # A learning/monitoring failure must never stop the audio stream.
                self._notify('observation_error', message='A performance observation could not be processed.')

    def set_preview_notes(self, notes, velocity=72):
        pitches = tuple(_notes(notes))
        if type(velocity) is not int or not 1 <= velocity <= 127:
            raise ValueError('Velocity must be 1–127.')
        return self._enqueue('preview', pitches, velocity)

    def clear_preview_notes(self):
        return self._enqueue('preview', (), 72)

    def set_channel(self, channel):
        if channel is not None and (type(channel) is not int or not 0 <= channel < 16):
            raise ValueError('MIDI channel must be None or 0–15.')
        return self._enqueue('channel', channel)

    def begin_learn(self, parameter):
        if parameter not in MAPPING_TARGETS:
            raise ValueError('Unknown MIDI Learn parameter.')
        return self._enqueue('learn', parameter)

    def cancel_learn(self):
        return self._enqueue('learn', None)

    def clear_mapping(self, parameter):
        if parameter not in MAPPING_TARGETS:
            raise ValueError('Unknown MIDI mapping parameter.')
        return self._enqueue('clear_mapping', parameter)

    def load_mappings(self, data):
        return self._enqueue('mappings', _validated_mappings(data))

    def export_mappings(self):
        with self._mapping_lock:
            return {'schema_version': 2 if HOLD_TARGET in self._mappings else 1,
                    'mappings': [dict(parameter=parameter, channel=channel, cc=cc)
                    for parameter, (channel, cc) in sorted(self._mappings.items())]}

    @property
    def learning_target(self):
        with self._mapping_lock:
            return self._learning

    def mapping_for(self, target):
        if target not in MAPPING_TARGETS:
            raise ValueError('Unknown MIDI mapping parameter.')
        with self._mapping_lock:
            return self._mappings.get(target)

    def _reset_hold(self, *, require_release=True):
        self._hold_down = False
        self._hold_armed = not require_release
        self._observe(self._on_control, HOLD_TARGET, 'reset')

    def _hold_cc(self, value):
        down = value >= 64
        if not down:
            release = self._hold_down and self._hold_armed
            self._hold_down = False
            self._hold_armed = True
            if release:self._observe(self._on_control, HOLD_TARGET, 'release')
        elif not self._hold_down:
            self._hold_down = True
            # Failed capture still consumes this edge: never arm a later
            # automatic capture as more playing arrives under a held pedal.
            if self._hold_armed:self._observe(self._on_control, HOLD_TARGET, 'capture')

    def panic(self):
        # Stop sound, not edits: settings queued while audio was idle still apply.
        with self._queue_lock:
            self._commands = deque(command for command in self._commands if command[0] in CONFIG_COMMANDS)
            self._emergency = True

    def _panic_now(self):
        self.pulse.reset(self.arp.bpm)
        self.synth.panic()
        self.duet.panic()
        self._physical.clear()
        self._sustained.clear()
        self._latched.clear()
        self._preview.clear()
        self._pedals.clear()
        self._arp_origin = self._arp_off = self._arp_active = None
        self._arp_last_pitch = None
        self._arp_step = self._arp_index = 0
        with self._mapping_lock:
            self._learning = None
        self._reset_hold()
        self._notify('learn_cancelled')
        self._notify('panic')

    def _reset_arp(self):
        if self._arp_active is not None:
            channel, note = self._arp_active
            self.synth.note_off(note, channel)
        self._arp_origin = self._arp_off = self._arp_active = None
        self._arp_last_pitch = None
        self._arp_step = self._arp_index = 0

    def _effective(self):
        result = dict(self._latched if self.arp.enabled and self.arp.latch else self._sustained)
        result.update(self._physical)
        result.update(self._preview)
        return {key:value for key,value in result.items() if self._allows_note(key[1])}

    def _direct_keys(self):
        return {(0 if ch == 16 else ch, note) for ch, note in self._effective()}

    def _next_sequence(self):
        self._sequence += 1
        return self._sequence

    def _prune_scale_input(self, *, legato=False):
        if not self.scale_guard:
            return
        removed = set()
        for collection in (self._physical, self._sustained, self._latched, self._preview):
            for key in tuple(collection):
                if not self._allows_note(key[1]):
                    removed.add(key);collection.pop(key)
        if not removed:
            return
        if self.arp.enabled:
            self._reset_arp()
        elif legato:
            for channel,note in removed:
                self.synth.note_off(note,0 if channel==16 else channel)
        else:
            channels = {0 if ch == 16 else ch for ch, note in removed}
            for channel in channels:
                self.synth.all_notes_off(channel)
                if channel in self._pedals:
                    self.synth.sustain(channel, True)
            for (ch, note), (velocity, _) in self._effective().items():
                channel = 0 if ch == 16 else ch
                if channel in channels:
                    self.synth.note_on(note, velocity, channel)
                    if (ch, note) in self._sustained and (ch, note) not in self._physical:
                        self.synth.note_off(note, channel)
        for channel, note in removed:
            if channel != 16:
                self._notify('note', note=note, velocity=0, channel=channel, on=False)

    def _change_preview(self, notes, velocity):
        notes = tuple(note for note in notes if self._allows_note(note))
        before = self._direct_keys()
        previous = self._preview
        self._preview = {(16, note): previous.get((16, note), (velocity, self._next_sequence())) for note in notes}
        for note in notes:
            if (16, note) not in previous:
                self._human_onset(note, velocity)
        after = self._direct_keys()
        if not self.arp.enabled or self.duet.settings.enabled:
            for channel, note in before-after:
                self.synth.note_off(note, channel)
            for channel, note in after-before:
                self.synth.note_on(note, velocity, channel)
        elif not after:
            self._reset_arp()

    def _note(self, channel, note, velocity):
        if not 36 <= note <= 96:
            return
        key = (channel, note)
        on = velocity > 0
        if on:
            if not self._allows_note(note):
                return  # Reject before capture, learning, latch, or band observation.
            self._human_onset(note, velocity)
            if self.arp.enabled and self.arp.latch and not self._physical and not self._sustained:
                self._latched.clear()
            value = (velocity, self._next_sequence())
            self._physical[key] = value
            self._sustained.pop(key, None)
            if self.arp.enabled and self.arp.latch:
                self._latched[key] = value
            if not self.arp.enabled or self.duet.settings.enabled:
                self.synth.note_on(note, velocity, channel)
        else:
            value = self._physical.pop(key, None)
            if value is not None and channel in self._pedals:
                self._sustained[key] = value
            else:
                self._sustained.pop(key, None)
            if (not self.arp.enabled or self.duet.settings.enabled) and not (channel == 0 and (16, note) in self._preview):
                self.synth.note_off(note, channel)
            if self.arp.enabled and not self._effective():
                self._reset_arp()
        self._notify('note', note=note, velocity=velocity, channel=channel, on=on)

    def _release_channel(self, channel, immediate=False):
        self._notify('notes_cleared',channel=channel)
        self.duet.panic()
        for collection in (self._physical, self._sustained, self._latched):
            for key in tuple(collection):
                if key[0] == channel:
                    collection.pop(key)
        self._pedals.discard(channel)
        self.synth.sustain(channel, False)
        self.synth.all_notes_off(channel, immediate=immediate)
        if self.arp.enabled:
            self._reset_arp()

    def _bend(self,channel,value):
        # Keep lightweight injected synth/test adapters compatible. Production
        # RealtimeSynth and its capture observer both implement pitch_bend.
        bend=getattr(self.synth,'pitch_bend',None)
        if bend is not None:bend(value,channel)

    def _cc(self, channel, cc, value):
        if cc == 64 or cc >= 120:
            with self._mapping_lock:
                learning_hold = self._learning == HOLD_TARGET
            if learning_hold:
                self._notify('hold_learning_reserved', parameter=HOLD_TARGET, channel=channel, cc=cc)
        if cc == 64:
            if value >= 64:
                self._pedals.add(channel)
            else:
                self._pedals.discard(channel)
                for key in tuple(self._sustained):
                    if key[0] == channel:
                        self._sustained.pop(key)
            if not self.arp.enabled:
                self.synth.sustain(channel, value >= 64)
            elif not self._effective():
                self._reset_arp()
            self._notify('sustain', channel=channel, down=value >= 64)
            return
        if cc >= 120:
            if cc == 121:
                self._cc(channel, 64, 0)
                self._bend(channel,8192)
            elif cc == 120 or cc >= 123:
                self._release_channel(channel, immediate=cc == 120)
            if cc != 122:
                with self._mapping_lock:
                    held_mapping = self._mappings.get(HOLD_TARGET)
                if held_mapping is not None and held_mapping[0] == channel:
                    self._reset_hold()
            return
        learned_hold = reset_hold = learning_conflict = False
        with self._mapping_lock:
            target = next((p for p, control in self._mappings.items() if control == (channel, cc)), None)
            if self._learning is not None:
                parameter = self._learning
                if target is not None and target != parameter and HOLD_TARGET in (target, parameter):
                    # Protect a musician's established knob/pedal assignment.
                    # Ordinary knob-to-knob reassignment keeps its old behavior.
                    self._notify('hold_learning_conflict', parameter=parameter,
                                 existing_parameter=target, channel=channel, cc=cc)
                    learning_conflict = True
                else:
                    learned_hold = parameter == HOLD_TARGET
                    reset_hold = learned_hold and HOLD_TARGET in self._mappings
                    self._mappings = {p: control for p, control in self._mappings.items() if control != (channel, cc)}
                    self._mappings[parameter] = (channel, cc)
                    self._learning = None
                    self._notify('learned', parameter=parameter, channel=channel, cc=cc)
                    target = parameter
        if learning_conflict:
            # Learning must not strand an existing bed when its pedal comes up.
            # New presses stay consumed, and owner callbacks run outside the lock.
            if target == HOLD_TARGET:
                if value < 64:self._hold_cc(value)
                elif not self._hold_down:
                    self._hold_down = True
                    self._hold_armed = False
            return
        if learned_hold:
            if reset_hold:self._reset_hold()
            # Learning identifies the control; that gesture must not capture.
            # A learning press must be released before a fresh press can act.
            self._hold_down = value >= 64
            self._hold_armed = not self._hold_down
            return
        if target == HOLD_TARGET:
            self._hold_cc(value)
        elif target is not None:
            low, high = BOUNDS[target]
            if target == 'attack_ms' and self.preset.instrument not in SUSTAINED:
                high = 120
            mapped = low + (high-low)*value/127
            self.preset = self.preset.changed(**{target: mapped})
            self.synth.set_preset(self.preset)
            self._notify('parameter', parameter=target, value=mapped, revision=self._applied_revision)

    def _midi(self, packed):
        status, first, second = packed & 255, (packed >> 8) & 255, (packed >> 16) & 255
        if status == 255:
            self._panic_now()
            return
        if first > 127 or second > 127:
            return
        kind, channel = status & 0xf0, status & 15
        if self._channel is not None and self._channel != channel:
            return
        if kind == 0x90:
            self._note(channel, first, second)
        elif kind == 0x80:
            self._note(channel, first, 0)
        elif kind == 0xb0:
            self._cc(channel, first, second)
        elif kind == 0xe0:
            self._bend(channel,first | (second<<7))

    def _commands_now(self):
        with self._queue_lock:
            panic, commands = self._emergency, list(self._commands)
            self._emergency = False
            self._overloaded = False
            self._commands.clear()
        if panic:
            self._panic_now()
        for kind, values in commands:
            if kind == 'midi':
                self._midi(*values)
            elif kind == 'preset':
                self.preset = values[0]
                self._applied_revision = values[1]
                self.synth.set_preset(self.preset)
            elif kind == 'preview':
                self._change_preview(*values)
            elif kind == 'prediction':
                self.prediction = values[0]
            elif kind == 'audition':
                self.audition=values[0]
                target=np.array((self.audition!='Partner only',self.audition!='Lead only'),dtype=float)
                if not np.array_equal(target,self._listen_target):
                    self._listen_target=target;self._listen_remaining=round(.02*SR)
                    self._listen_step=(target-self._listen_gain)/self._listen_remaining
            elif kind == 'scale_guard':
                self.scale_guard = values[0]
                self._prune_scale_input()
            elif kind == 'duet':
                if values[0].enabled and self.arp.enabled:
                    self._panic_now()
                    self.arp = replace(self.arp, enabled=False, latch=False)
                self.duet.configure(values[0])
                self._prune_scale_input()
                if values[0].enabled and values[0].follow=='My playing' and self.duet._input is None:
                    held=self._effective()
                    if held:
                        (channel,note),(velocity,order)=max(held.items(),key=lambda item:item[1][1])
                        self.duet.observe(note,velocity,self._clock)
            elif kind == 'garden_pattern':
                self.duet.backing.rhythm.configure(values[0])
            elif kind == 'finish_song':
                self.duet.backing.request_ending()
            elif kind == 'pulse':
                self.pulse.enabled=values[0]
                self.pulse.reset(self.arp.bpm)
            elif kind == 'band_lead':
                self.duet.backing.handoff.request(self.duet.backing,values[0])
            elif kind == 'channel':
                if self._channel != values[0]:
                    self._panic_now()
                    self._channel = values[0]
            elif kind == 'arp':
                settings = values[0]
                if settings.enabled and self.duet.settings.enabled:
                    self.duet.configure(replace(self.duet.settings, enabled=False))
                if settings.bpm != self.arp.bpm:self.pulse.reset(settings.bpm)
                if settings != self.arp and not settings.enabled and not self.arp.enabled:
                    self.arp=settings  # Timing edits must not retrigger held lead notes.
                if settings != self.arp:
                    # Restart the arp's voices, preserving the musician's
                    # current wheel position across tempo/mode changes.
                    self.synth.all_notes_off(immediate=True)
                    self._reset_arp()
                    self.arp = settings
                    if not settings.enabled or not settings.latch:
                        self._latched.clear()
                    elif not self._latched:
                        self._latched.update(self._physical)
                        self._latched.update(self._sustained)
                    if not settings.enabled:
                        for channel in self._pedals:
                            self.synth.sustain(channel, True)
                        for (channel, note), (velocity, _) in self._effective().items():
                            self.synth.note_on(note, velocity, 0 if channel == 16 else channel)
            elif kind in ('learn', 'clear_mapping', 'mappings'):
                reset_hold = False
                with self._mapping_lock:
                    if kind == 'learn':
                        self._learning = values[0]
                        if values[0] is None:
                            self._notify('learn_cancelled')
                    elif kind == 'clear_mapping':
                        self._mappings.pop(values[0], None)
                        reset_hold = values[0] == HOLD_TARGET
                        if reset_hold and self._learning == HOLD_TARGET:
                            self._learning = None
                            self._notify('learn_cancelled')
                        self._notify('mapping_cleared', parameter=values[0])
                    else:
                        reset_hold = HOLD_TARGET in self._mappings or HOLD_TARGET in values[0]
                        self._mappings = dict(values[0])
                        self._learning = None
                        self._notify('mappings_loaded')
                if reset_hold:
                    # Reloading mappings never restores a pressed pedal. An
                    # earlier Stop still requires release, even when it kept
                    # this configuration command in the queue.
                    require_release = self._hold_down or not self._hold_armed or kind == 'clear_mapping'
                    self._reset_hold(require_release=require_release)

    def _pattern(self):
        held = self._effective()
        ordered = sorted(held.items(), key=lambda item: item[1][1])
        # If channels share a pitch, the most recently pressed source wins.
        source = {note: (0 if channel == 16 else channel, velocity) for (channel, note), (velocity, _) in ordered}
        base = list(dict.fromkeys(note for (channel, note), value in ordered))
        pitches = arp_pattern(base, self.arp)
        result = []
        for pitch in pitches:
            root = next(n for n in base if any(n+12*o == pitch for o in range(self.arp.octaves)))
            channel, velocity = source[root]
            result.append((channel, pitch, velocity))
        return result

    def render(self, frames, *, sequencer=None, audition=None):
        if audition not in (None,'Together','Lead only','Partner only'):
            raise ValueError('Unknown duet audition mix.')
        audio = self._render_main(frames)
        sequence=None if sequencer is None else sequencer.render(frames,self.preset)
        if self.duet.settings.follow=='Sequencer' and sequencer is not None:
            companion=self._sequence_partner(frames,sequencer)
        else:
            held = frozenset(note for channel,note in (*self._physical, *self._sustained, *self._preview)) if self.duet.settings.follow=='My playing' else ()
            tempo = self.pulse.tempo(self._clock-frames,self.duet.backing) if self.following_pulse else self.arp.bpm
            companion = self.duet.render(frames, bpm=tempo, held=held, prediction=self.prediction,
                                         master_db=self.preset.output_db)
        if sequence is not None:audio=audio+sequence
        if audition=='Lead only':return np.clip(audio,-PEAK_CEILING,PEAK_CEILING)
        if audition=='Partner only':return np.clip(companion,-PEAK_CEILING,PEAK_CEILING)
        if audition is None:
            count=min(frames,self._listen_remaining)
            if count:
                gains=self._listen_gain+self._listen_step*np.arange(1,count+1)[:,None]
                audio[:count]*=gains[:,0,None];companion[:count]*=gains[:,1,None]
                self._listen_gain=gains[-1];self._listen_remaining-=count
            if count<frames:
                audio[count:]*=self._listen_target[0];companion[count:]*=self._listen_target[1]
        if sequence is not None or np.any(companion):
            audio = np.clip(audio+companion, -PEAK_CEILING, PEAK_CEILING)
        return audio

    def _sequence_partner(self,frames,sequencer):
        # Same audio owner, exact offsets. These events bypass the human learner.
        note,velocity,bpm,meter=sequencer.block_start
        held=set() if note is None else {note}
        if note is not None and self.duet._input is None:self.duet.observe(note,velocity,self.duet._clock)
        result=np.empty((frames,2),np.float32);offset=0
        for boundary,kind,note,velocity,tempo,new_meter in (*sequencer.block_events,(frames,'end',None,0,bpm,meter)):
            if boundary>offset:
                result[offset:boundary]=self.duet.render(boundary-offset,bpm=bpm,held=held,meter=meter,
                    prediction=self.prediction,master_db=self.preset.output_db)
                offset=boundary
            if kind=='reset':
                self.duet.panic();held.clear()
            elif kind=='on':
                held.add(note);self.duet.observe(note,velocity,self.duet._clock)
            elif kind=='off':held.discard(note)
            bpm,meter=tempo,new_meter
        return result

    def _render_main(self, frames):
        if type(frames) is not int or not 1 <= frames <= MAX_BLOCK_FRAMES:
            raise ValueError('Realtime blocks must contain 1–16384 complete frames.')
        self._commands_now()
        if not self.arp.enabled or self.duet.settings.enabled:
            result = self.synth.render(frames)
            self._clock += frames
            self._observe(self._on_advance, self._clock)
            return result
        pattern = self._pattern()
        if not pattern:
            self._reset_arp()
            result = self.synth.render(frames)
            self._clock += frames
            self._observe(self._on_advance, self._clock)
            return result
        if self._arp_origin is None:
            self._arp_origin = self._clock
            self._arp_step = self._arp_index = 0
        end, parts = self._clock + frames, []
        while self._clock < end:
            if self._arp_off is not None and self._arp_off <= self._clock:
                channel, note = self._arp_active
                self.synth.note_off(note, channel)
                self._arp_off = self._arp_active = None
            next_step = self._arp_origin + round(self._arp_step*self.arp.step_frames)
            if next_step <= self._clock:
                pitches = tuple(entry[1] for entry in pattern)
                note, scale = choose_arp_step(pitches, self._arp_index, self._arp_last_pitch, self.prediction)
                channel, note, velocity = next(entry for entry in pattern if entry[1] == note)
                self.synth.note_on(note, velocity, channel)
                self._arp_active = (channel, note)
                self._arp_last_pitch = note
                self._arp_off = self._clock + max(1, round(self.arp.step_frames*scale*self.arp.gate))
                self._arp_step += scale
                self._arp_index += 1
                next_step = self._arp_origin + round(self._arp_step*self.arp.step_frames)
            boundary = min(end, next_step, self._arp_off if self._arp_off is not None else end)
            count = boundary-self._clock
            if count > 0:
                parts.append(self.synth.render(count))
                self._clock = boundary
        self._observe(self._on_advance, self._clock)
        return parts[0] if len(parts) == 1 else np.concatenate(parts, axis=0)
