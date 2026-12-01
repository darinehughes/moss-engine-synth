"""Small local performance learner; no devices, network, or generated-note input.

The audio thread only publishes bounded human-onset observations and its frame
clock. A modest worker derives activity and immutable 64-step prediction plans.
The learner keeps at most 256 weighted interval/rhythm transitions in 75 bins
and 256 weighted transitions between interval/rhythm pairs;
halving counts at capacity gives recent playing more influence. It does not
record MIDI performances. Saved models contain these statistics, never pitches,
timestamps, held notes, or audio. Version 2 additionally stores interval/rhythm
pair counts and the last interval context; version 1 models still load. The settings seed reproduces the same plan.

FX targets always start from the user's stable base. StereoEffects supplies the
audible smoothing. This module never controls gain, devices, or transport.
"""
from collections import Counter, deque
from dataclasses import asdict, dataclass, fields, replace
import math
import random
import threading

from .effects import FXSettings
from .engine import SR


PLAN_LENGTH = 64
MAX_TRANSITIONS = 256
MAX_OBSERVATIONS = 256
_MAX_NOTES_SEEN = 1_000_000_000
_WINDOW = 4 * SR
_CHORD_WINDOW = round(.030 * SR)
_RHYTHMS = (.5, 1.0, 2.0)
_DIVISIONS = {'1/4': 1.0, '1/8': .5, '1/16': .25}


@dataclass(frozen=True)
class GenerativeSettings:
    adaptive: bool = False
    predictive: bool = False
    predictive_fx: bool = False
    fx_influence: float = .35
    arp_influence: float = .5
    surprise: float = .2
    freeze_learning: bool = False
    lock_reverb: bool = False
    lock_delay: bool = False
    lock_tone: bool = False
    lock_feedback: bool = True
    seed: int = 731

    def __post_init__(self):
        for name in ('adaptive', 'predictive', 'predictive_fx', 'freeze_learning', 'lock_reverb',
                     'lock_delay', 'lock_tone', 'lock_feedback'):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f'{name} must be a boolean.')
        for name in ('fx_influence', 'arp_influence', 'surprise'):
            value = getattr(self, name)
            if (type(value) not in (int, float) or not math.isfinite(value)
                    or not 0 <= value <= 1):
                raise ValueError(f'{name} must be between 0 and 1.')
        if type(self.seed) is not int or not 0 <= self.seed <= 2**32 - 1:
            raise ValueError('Seed must be an integer from 0 to 4294967295.')

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        if type(data) is not dict or set(data) != {field.name for field in fields(cls)}:
            raise ValueError('Generative settings must contain exactly the supported fields.')
        return cls(**data)


@dataclass(frozen=True)
class PredictionPlan:
    intervals: tuple[int, ...] = ()
    rhythms: tuple[float, ...] = ()
    use: tuple[bool, ...] = ()
    revision: int = 0

    def __post_init__(self):
        if any(type(value) is not tuple for value in (self.intervals, self.rhythms, self.use)):
            raise ValueError('Prediction arrays must be immutable tuples.')
        if len(self.intervals) not in (0, PLAN_LENGTH) or not (
                len(self.intervals) == len(self.rhythms) == len(self.use)):
            raise ValueError('Prediction arrays must all be empty or contain 64 slots.')
        if any(type(value) is not int or not -12 <= value <= 12 for value in self.intervals):
            raise ValueError('Prediction intervals must be integers from -12 to 12.')
        if any(type(value) is not float or value not in _RHYTHMS for value in self.rhythms):
            raise ValueError('Prediction rhythms must be 0.5, 1.0, or 2.0 floats.')
        if any(type(value) is not bool for value in self.use):
            raise ValueError('Prediction use flags must be booleans.')
        if type(self.revision) is not int or self.revision < 0:
            raise ValueError('Prediction revision must be a nonnegative integer.')


@dataclass(frozen=True)
class GenerativeSnapshot:
    plan: PredictionPlan
    effective_fx: FXSettings
    base_fx: FXSettings
    notes_seen: int
    transitions: int
    activity_label: str
    confidence: float
    settings: GenerativeSettings
    density: float = 0.0
    mean_velocity: float = 0.0
    mean_note: float = 60.0
    learning_ready: bool = False
    dropped_observations: int = 0
    forecast: str = "Predictive FX off"


def validate_model_state(data):
    """Return a detached, normalized JSON-safe model, or raise ValueError.

    An imported model is data only: validation neither starts a worker nor
    changes settings. Strict sizes also bound work when loading an untrusted file.
    """
    if type(data) is dict and type(data.get('version')) is int and data['version'] == 2:
        if set(data) != {'version', 'notes_seen', 'counts', 'motifs', 'context'}:
            raise ValueError('Invalid sequence model fields.')
        base = validate_model_state({'version': 1, 'notes_seen': data['notes_seen'], 'counts': data['counts']})
        rows = data['motifs']
        if type(rows) is not list or len(rows) > MAX_TRANSITIONS:
            raise ValueError('Too many motif bins.')
        seen, total, clean = set(), 0, []
        for row in rows:
            if type(row) is not list or len(row) != 5:
                raise ValueError('Invalid motif bin.')
            a, ar, b, br, weight = row
            if any(type(v) is not int or not -12 <= v <= 12 for v in (a, b)) or any(
                    type(v) not in (int, float) or v not in _RHYTHMS for v in (ar, br)):
                raise ValueError('Invalid motif interval/rhythm.')
            if type(weight) is not int or not 1 <= weight <= MAX_TRANSITIONS:
                raise ValueError('Invalid motif weight.')
            key = (a, float(ar), b, float(br))
            if key in seen:
                raise ValueError('Duplicate motif bin.')
            seen.add(key); total += weight; clean.append([*key, weight])
        if total > min(MAX_TRANSITIONS, base['notes_seen']):
            raise ValueError('Motif weights exceed bounds.')
        context = data['context']
        if context is not None and (type(context) is not list or len(context) != 2 or
                type(context[0]) is not int or not -12 <= context[0] <= 12 or
                type(context[1]) not in (int, float) or context[1] not in _RHYTHMS):
            raise ValueError('Invalid motif context.')
        return {**base, 'version': 2, 'motifs': sorted(clean),
                'context': None if context is None else [context[0], float(context[1])]}
    if type(data) is not dict or set(data) != {'version', 'notes_seen', 'counts'}:
        raise ValueError('Unknown or incomplete generative model fields.')
    if type(data['version']) is not int or data['version'] != 1:
        raise ValueError('Unsupported generative model version.')
    notes = data['notes_seen']
    if type(notes) is not int or not 0 <= notes <= _MAX_NOTES_SEEN:
        raise ValueError('Invalid learned note count.')
    entries = data['counts']
    if type(entries) is not list or len(entries) > 75:
        raise ValueError('A model may contain at most 75 transition bins.')
    normalized, seen, total = [], set(), 0
    for entry in entries:
        if type(entry) is not dict or set(entry) != {'interval', 'rhythm', 'count'}:
            raise ValueError('Invalid transition bin fields.')
        interval, rhythm, count = entry['interval'], entry['rhythm'], entry['count']
        if type(interval) is not int or not -12 <= interval <= 12:
            raise ValueError('Learned intervals must be integers from -12 to 12.')
        if type(rhythm) not in (int, float) or rhythm not in _RHYTHMS:
            raise ValueError('Learned rhythms must be 0.5, 1, or 2.')
        if type(count) is not int or not 1 <= count <= MAX_TRANSITIONS:
            raise ValueError('Invalid transition weight.')
        key = (interval, float(rhythm))
        if key in seen:
            raise ValueError('Duplicate transition bin.')
        seen.add(key)
        total += count
        normalized.append({'interval': interval, 'rhythm': float(rhythm), 'count': count})
    if total > MAX_TRANSITIONS or total > notes:
        raise ValueError('Transition weights exceed the model bounds or note count.')
    normalized.sort(key=lambda item: (item['interval'], item['rhythm']))
    return {'version': 1, 'notes_seen': notes, 'counts': normalized}


def _clamp(value, low, high):
    return max(low, min(high, value))


def _fx_changes(base, settings, reverb, delay, tone, feedback):
    """Only unlocked spatial parameters can change; all other fields survive."""
    return replace(base,
                   reverb=base.reverb if settings.lock_reverb else _clamp(reverb, 0, .65),
                   delay=base.delay if settings.lock_delay else _clamp(delay, 0, .5),
                   tone_hz=base.tone_hz if settings.lock_tone else _clamp(tone, 300, 18000),
                   feedback=base.feedback if settings.lock_feedback else _clamp(feedback, 0, .7))


def _adaptive_fx(base, settings, density, velocity, register, has_activity):
    if not settings.adaptive or not base.enabled or not has_activity or not settings.fx_influence:
        return base
    busy = _clamp((density - 2) / 3, -1, 1)
    energy = _clamp((velocity - 64) / 63, -1, 1)
    height = _clamp((register - 60) / 36, -1, 1)
    amount = settings.fx_influence
    return _fx_changes(base, settings,
                       base.reverb + amount * (-.11 * busy - .025 * energy),
                       base.delay + amount * (-.075 * busy - .015 * energy),
                       base.tone_hz * (1 + amount * (.18 * busy + .08 * energy - .08 * height)),
                       base.feedback + amount * (-.05 * busy - .01 * energy))


class GenerativeController:
    """One optional worker, bounded inbox, and lock-free immutable snapshots.

    Constructing this service starts no thread. configure() can start its worker
    only with an enabled feature. It then idles between bounded 20 Hz updates;
    close() stops it. Audio hooks never wait on either lock: contention discards
    an observation instead of delaying audio. process_pending() is provided for
    deterministic headless use with threaded=False.
    """
    def __init__(self, settings=None, base_fx=None, *, threaded=True):
        self._settings = self._require_settings(settings if settings is not None else GenerativeSettings())
        self._base_fx = self._require_fx(base_fx if base_fx is not None else FXSettings())
        if type(threaded) is not bool:
            raise ValueError('threaded must be a boolean.')
        self._threaded = threaded
        self._thread = None
        self._inbox_lock = threading.Lock()
        self._process_lock = threading.RLock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._closed = False
        self._accepting = self._settings.adaptive or self._settings.predictive or self._settings.predictive_fx
        self._queue = deque(maxlen=MAX_OBSERVATIONS)
        self._recent = deque(maxlen=MAX_OBSERVATIONS)
        self._counts = Counter()
        self._motifs = Counter()
        self._last_transition = None
        self._notes_seen = 0
        self._dropped = 0
        self._clock = 0
        self._analysis_clock = 0
        self._anchor = None
        self._step_frames = SR * 60 / 96 * .5
        self._plan = PredictionPlan()
        self._plan_signature = None
        self._publish()

    @staticmethod
    def _require_settings(settings):
        if not isinstance(settings, GenerativeSettings):
            raise ValueError('Expected validated GenerativeSettings.')
        return settings

    @staticmethod
    def _require_fx(settings):
        if not isinstance(settings, FXSettings):
            raise ValueError('Expected validated FXSettings.')
        return settings

    def configure(self, settings, base_fx=None, bpm=96, division='1/8'):
        settings = self._require_settings(settings)
        if base_fx is not None:
            self._require_fx(base_fx)
        if (type(bpm) not in (int, float) or not math.isfinite(bpm)
                or not 60 <= bpm <= 160 or type(division) is not str or division not in _DIVISIONS):
            raise ValueError('Expected 60-160 BPM and a supported arp division.')
        with self._process_lock:
            if self._closed:
                raise RuntimeError('Generative controller is closed.')
            if (settings.freeze_learning != self._settings.freeze_learning
                    or (settings.adaptive or settings.predictive or settings.predictive_fx) != self._accepting):
                self._anchor = None
            # Capture-time eligibility is a single short inbox transaction so
            # an onset cannot see half of a UI enable/freeze change.
            with self._inbox_lock:
                self._settings = settings
                self._accepting = settings.adaptive or settings.predictive or settings.predictive_fx
            if base_fx is not None:
                self._base_fx = base_fx
            self._step_frames = SR * 60 / bpm * _DIVISIONS[division]
            self._publish()
            if self._threaded and self._accepting and self._thread is None:
                self._thread = threading.Thread(target=self._run, name='MES local learner', daemon=True)
                self._thread.start()
        self._wake.set()

    def observe(self, note, velocity, frame):
        """Queue human activity even while Off, without retroactive training."""
        if (self._closed or type(note) is not int or not 36 <= note <= 96
                or type(velocity) is not int or not 1 <= velocity <= 127
                or type(frame) is not int or not 0 <= frame <= 2**63 - 1):
            return
        if not self._inbox_lock.acquire(blocking=False):
            self._dropped += 1
            return
        try:
            if self._closed:
                return
            if len(self._queue) == MAX_OBSERVATIONS:
                self._dropped += 1
            enabled = self._accepting
            learn = enabled and not self._settings.freeze_learning
            self._queue.append((note, velocity, frame, enabled, learn))
            self._clock = max(self._clock, frame)
        finally:
            self._inbox_lock.release()

    def advance(self, frame):
        """Publish the absolute 48 kHz frame clock without doing model work."""
        if (self._closed or type(frame) is not int or not 0 <= frame <= 2**63 - 1
                or not self._inbox_lock.acquire(blocking=False)):
            return
        try:
            self._clock = max(self._clock, frame)
        finally:
            self._inbox_lock.release()

    def snapshot(self):
        return self._snapshot

    def process_pending(self):
        with self._process_lock:
            if self._closed:
                return self._snapshot
            with self._inbox_lock:
                queued = tuple(self._queue)
                self._queue.clear()
                clock = self._clock
            self._analysis_clock = max(self._analysis_clock, clock)
            for note, velocity, frame, enabled, learn in queued:
                self._consume(note, velocity, frame, enabled, learn)
            self._publish()
            return self._snapshot

    def _consume(self, note, velocity, frame, enabled, learn):
        if enabled:
            self._notes_seen = min(self._notes_seen + 1, _MAX_NOTES_SEEN)
        self._recent.append((note, velocity, frame))
        if not learn or not self._accepting or self._settings.freeze_learning:
            self._anchor = None
            return
        if self._anchor is None:
            self._last_transition = None
        if self._anchor is not None:
            previous, onset = self._anchor
            delta = frame - onset
            # The first onset represents a chord. Subsequent near-simultaneous
            # notes neither train a transition nor shift that group's clock.
            if delta <= _CHORD_WINDOW:
                return
            if delta <= _WINDOW:
                interval = _clamp(note - previous, -12, 12)
                ratio = delta / self._step_frames
                rhythm = min(_RHYTHMS, key=lambda value: abs(math.log2(ratio / value)))
                if sum(self._counts.values()) >= MAX_TRANSITIONS:
                    self._counts = Counter({key: value // 2 for key, value in self._counts.items()
                                            if value // 2})
                transition = (interval, rhythm)
                self._counts[transition] += 1
                if self._last_transition is not None:
                    if sum(self._motifs.values()) >= MAX_TRANSITIONS:
                        self._motifs = Counter({key: value//2 for key, value in self._motifs.items() if value//2})
                    self._motifs[(*self._last_transition, *transition)] += 1
                self._last_transition = transition
            else:
                self._last_transition = None
        self._anchor = (note, frame)

    def _make_plan(self):
        signature = (self._settings.predictive, self._settings.seed, self._settings.surprise,
                     self._settings.arp_influence, tuple(sorted(self._counts.items())),
                     tuple(sorted(self._motifs.items())), self._last_transition)
        if signature == self._plan_signature:
            return
        self._plan_signature = signature
        total = sum(self._counts.values())
        intervals, rhythms, use = (), (), ()
        if self._settings.predictive and total >= 4:
            choices = [(interval, rhythm) for interval in range(-12, 13) for rhythm in _RHYTHMS]
            surprise = self._settings.surprise
            weights = [(1 - surprise) * self._counts[key] / total + surprise / len(choices)
                       for key in choices]
            rng = random.Random(self._settings.seed)
            chosen = []
            context = self._last_transition
            for _ in range(PLAN_LENGTH):
                successors = [self._motifs[(*context, *key)] if context is not None else 0 for key in choices]
                support = sum(successors)
                # Require repeated evidence before following a sequence. Surprise
                # still explores; sparse contexts back off to the global model.
                conditional = ([(1-surprise)*weight/support + surprise/len(choices)
                                for weight in successors] if support >= 2 else weights)
                context = rng.choices(choices, weights=conditional, k=1)[0]
                chosen.append(context)
            intervals = tuple(item[0] for item in chosen)
            rhythms = tuple(item[1] for item in chosen)
            use = tuple(rng.random() < self._settings.arp_influence for _ in range(PLAN_LENGTH))
        if (intervals, rhythms, use) != (self._plan.intervals, self._plan.rhythms, self._plan.use):
            self._plan = PredictionPlan(intervals, rhythms, use, self._plan.revision + 1)

    def _publish(self):
        self._make_plan()
        cutoff = self._analysis_clock - _WINDOW
        while self._recent and self._recent[0][2] < cutoff:
            self._recent.popleft()
        count = len(self._recent)
        density, velocity, register = 0.0, 0.0, 60.0
        label = 'Waiting for notes' if self._accepting else 'Off'
        if count:
            span = max(SR, min(_WINDOW, self._analysis_clock - self._recent[0][2] + SR))
            density = count * SR / span
            velocity = sum(item[1] for item in self._recent) / count
            register = sum(item[0] for item in self._recent) / count
            label = 'Sparse playing' if density < 1.5 else 'Dense playing' if density >= 4 else 'Steady playing'
        transitions = sum(self._counts.values())
        effective = _adaptive_fx(self._base_fx, self._settings, density, velocity, register, bool(count))
        forecast = 'Predictive FX off'
        if self._settings.predictive_fx:
            forecast = 'Predictive FX: learning timing and intervals'
            groups = []
            for item in self._recent:
                if not groups or item[2] - groups[-1][2] > _CHORD_WINDOW:
                    groups.append(item)
            if transitions >= 4 and len(groups) >= 2:
                # The next interval in a recurring motif can be clear even when
                # no single interval dominates the whole performance. Match the
                # arp's evidence rule: two observed successors, else global data.
                successors = {key[2:]: value for key, value in self._motifs.items()
                              if key[:2] == self._last_transition}
                support = sum(successors.values())
                candidates = successors if support >= 2 else self._counts
                (interval, rhythm), weight = max(candidates.items(), key=lambda item: (item[1], item[0]))
                confidence = weight / (support if support >= 2 else transitions)
                last = groups[-1]
                gap = rhythm * self._step_frames
                expected = last[2] + gap
                remaining = (expected - self._analysis_clock) / SR
                if confidence >= .5 and -.15 <= remaining <= 2:
                    note = int(_clamp(last[0] + interval, 36, 96))
                    names = ('C','C#','D','D#','E','F','F#','G','G#','A','A#','B')
                    forecast = f'Likely {names[note % 12]}{note // 12 - 1} in {max(0, remaining):.2f}s | pattern confidence {confidence:.0%}'
                    anticipation = max(0, 1 - abs(remaining) / .25) * confidence * self._settings.fx_influence
                    if effective.enabled:
                        effective = replace(effective,
                            reverb=effective.reverb * (1 - .25 * anticipation) if not self._settings.lock_reverb else effective.reverb,
                            delay=effective.delay * (1 - .20 * anticipation) if not self._settings.lock_delay else effective.delay,
                            bloom=effective.bloom * (1 - .25 * anticipation) if not self._settings.lock_reverb else effective.bloom,
                            reverse=effective.reverse * (1 - .25 * anticipation) if not self._settings.lock_reverb else effective.reverse,
                            prism=effective.prism * (1 - .25 * anticipation) if not self._settings.lock_reverb else effective.prism)
                else:
                    forecast = 'Predictive FX: waiting for a clearer pattern'
        self._snapshot = GenerativeSnapshot(
            self._plan, effective, self._base_fx, self._notes_seen, transitions, label,
            min(1.0, transitions / 32), self._settings, density, velocity, register,
            transitions >= 4, self._dropped, forecast)

    def _clear_activity(self):
        with self._inbox_lock:
            self._queue.clear()
            self._analysis_clock = self._clock
        self._recent.clear()
        self._anchor = None

    def reset_activity(self):
        """Stop recent influence and queued onsets, retaining learned memory."""
        with self._process_lock:
            self._clear_activity()
            self._publish()

    def forget(self):
        with self._process_lock:
            self._clear_activity()
            self._counts.clear()
            self._motifs.clear()
            self._last_transition = None
            self._notes_seen = 0
            self._dropped = 0
            self._publish()

    def export_model(self):
        """Export only already-processed learned statistics; do not drain audio."""
        with self._process_lock:
            return {'version': 2, 'motifs': [[*key, value] for key, value in sorted(self._motifs.items())],
                    'context': list(self._last_transition) if self._last_transition is not None else None,
                    'notes_seen': self._notes_seen,
                    'counts': [{'interval': key[0], 'rhythm': key[1], 'count': value}
                               for key, value in sorted(self._counts.items())]}

    def import_model(self, data):
        model = validate_model_state(data)
        with self._process_lock:
            if self._closed:
                raise RuntimeError('Generative controller is closed.')
            self._clear_activity()
            self._counts = Counter({(item['interval'], item['rhythm']): item['count']
                                    for item in model['counts']})
            self._motifs = Counter({tuple(row[:4]): row[4] for row in model.get('motifs', [])})
            self._last_transition = tuple(model['context']) if model.get('context') is not None else None
            self._notes_seen = model['notes_seen']
            self._publish()

    def _run(self):
        while not self._stop.is_set():
            self._wake.wait(.05)
            self._wake.clear()
            if not self._stop.is_set():
                self.process_pending()

    def close(self):
        with self._process_lock:
            self._closed = True
            self._accepting = False
            self._clear_activity()
            self._publish()
        self._stop.set()
        self._wake.set()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)


@dataclass(frozen=True)
class _AwesomeTreatment:
    name: str
    reverb: float
    decay_seconds: float
    delay: float
    beats: float
    tone_hz: float
    feedback: float
    stereo_spread: float
    echo_pattern: str
    description: str


_AWESOME_TREATMENTS = (
    _AwesomeTreatment('Moss Bloom', .62, 6.5, .40, .5, 2800, .48, .85, 'cascade',
                      'warm reverb opens into overlapping left/right eighth-note echo cascades'),
    _AwesomeTreatment('Prism Pulse', .12, 1.3, .50, .75, 11000, .56, 1.0, 'pingpong',
                      'bright dotted-eighth echoes answer across the stereo field with a tight room'),
    _AwesomeTreatment('Deep Drift', .65, 8.0, .38, 1.0, 1100, .60, .92, 'pingpong',
                      'dark eight-second space carries slow quarter-note echoes from side to side'),
    _AwesomeTreatment('Orbit', .38, 4.2, .48, 1 / 3, 7000, .64, 1.0, 'orbit',
                      'interlocking triplet echoes trade five staggered left/right replies'),
)


def _awesome_start(snapshot):
    if snapshot.density >= 4 or snapshot.mean_velocity >= 100:
        return 1, 'Dense or energetic playing'
    if snapshot.density > 0 and (snapshot.mean_note < 55 or snapshot.mean_velocity < 58):
        return 2, 'Sparse or soft playing'
    if snapshot.density > 0 and snapshot.mean_note >= 72:
        return 3, 'A high register'
    return 0, 'Sparse playing' if snapshot.density else 'A fresh starting point'


def make_awesome(base_fx, settings, snapshot, arp_enabled, *, bpm=96, variation=0):
    """Propose one of four pronounced, reversible, tempo-linked treatments.

    Targets are absolute, so applying a recipe repeatedly does not accumulate
    more wet mix or feedback. Activity selects the first recipe; variation then
    cycles through all four. Locks preserve entire reverb/delay families. The
    caller owns Undo and enabling bypassed effects; this function changes no
    controller, learned statistics, output gain, or playback state.
    """
    GenerativeController._require_fx(base_fx)
    GenerativeController._require_settings(settings)
    if not isinstance(snapshot, GenerativeSnapshot) or type(arp_enabled) is not bool:
        raise ValueError('Expected a generative snapshot and boolean arp state.')
    if type(bpm) not in (int, float) or not math.isfinite(bpm) or not 60 <= bpm <= 160:
        raise ValueError('Treatment tempo must be between 60 and 160 BPM.')
    if type(variation) is not int or variation < 0:
        raise ValueError('Treatment variation must be a nonnegative integer.')
    start, context = _awesome_start(snapshot)
    index = (start + variation) % len(_AWESOME_TREATMENTS)
    recipe = _AWESOME_TREATMENTS[index]
    delay_ms = _clamp(60_000 / bpm * recipe.beats, 80, 900)
    proposal = replace(
        base_fx,
        reverb=base_fx.reverb if settings.lock_reverb else recipe.reverb,
        decay_seconds=base_fx.decay_seconds if settings.lock_reverb else recipe.decay_seconds,
        delay=base_fx.delay if settings.lock_delay else recipe.delay,
        delay_ms=base_fx.delay_ms if settings.lock_delay else delay_ms,
        tone_hz=base_fx.tone_hz if settings.lock_tone else recipe.tone_hz,
        feedback=base_fx.feedback if settings.lock_feedback else recipe.feedback,
        stereo_spread=base_fx.stereo_spread if settings.lock_delay else recipe.stereo_spread,
        echo_pattern=base_fx.echo_pattern if settings.lock_delay else recipe.echo_pattern,
    )
    # Four whole-pedal treatments. Absolute targets remain repeatable; family
    # locks also protect the newer controls. No instrument gain or notes change.
    atmosphere = ((.58,.28,.12), (.04,.06,0.), (.72,.46,.32), (.30,.62,.18))[index]
    motion = ((.12,.5,.45,1.5,.20,.35), (.46,2.,.85,1.5,.50,.65),
              (.15,.25,.65,2.,.45,.48), (.38,3.,1.,4/3,.65,.45))[index]
    drive = ((.16,.28,3400,-14,.20), (.30,.52,7500,-12,.45),
             (.08,.22,1800,-16,.15), (.22,.42,5500,-14,.32))[index]
    changes = {}
    if not settings.lock_reverb:
        changes.update(zip(('bloom','drift','mist'), atmosphere))
        changes.update(zip(('reverse','prism'), ((.38,.18),(.12,.68),(.72,.32),(.28,.78))[index]))
    if not settings.lock_delay:
        depth,beats,stereo,ratio,cross,duck = motion
        changes.update(tremolo_depth=depth,tremolo_hz=bpm/60*beats,
                       tremolo_stereo=stereo,delay_right_ratio=ratio,
                       delay_crossfeed=cross,delay_duck=duck)
    if not settings.lock_tone:
        mix,drive_amount,tone,level,compression=drive
        changes.update(fuzz_mix=mix,fuzz_drive=drive_amount,fuzz_tone_hz=tone,
                       fuzz_level_db=level,comp_mix=compression,
                       comp_threshold_db=-27,comp_ratio=2.5,comp_attack_ms=14,
                       comp_release_ms=180,comp_knee_db=9,comp_makeup_db=0)
    proposal=replace(proposal,**changes)
    updated = replace(
        settings, adaptive=True, predictive_fx=True, predictive=settings.predictive or arp_enabled,
        fx_influence=max(settings.fx_influence, .72),
        arp_influence=max(settings.arp_influence, .80),
        seed=(settings.seed + (index + 1) * 0x9E3779B9) % (2**32),
    )
    explanation = f'{recipe.name}: {recipe.description}. {context}, variation {variation % 4 + 1}/4.'
    layers = ('soft Moss Fuzz, reversed blooms and a slow stereo sway',
              'octave prisms, eighth-note tremolo and ducked asymmetric echoes',
              'reverse swells, drifting bloom and slow submerged pulses',
              'octave fragments, triplet tremolo and crossfed polyrhythmic echoes')
    explanation += ' ' + layers[index].capitalize() + '. Compression uses no makeup gain. Adaptive and predictive FX follow your playing.'
    if not settings.lock_delay and delay_ms != 60_000 / bpm * recipe.beats:
        explanation += ' Echo time is capped at 900 ms.'
    locked = [label for lock, label in (
        ('lock_reverb', 'reverb + decay'), ('lock_delay', 'delay + timing + stereo pattern'),
        ('lock_tone', 'tone'), ('lock_feedback', 'feedback')) if getattr(settings, lock)]
    if locked:
        explanation += ' Kept locked: ' + ', '.join(locked) + '.'
    if updated.predictive:
        explanation += ' Predictive variation uses the existing learned memory.'
    return proposal, updated, explanation
