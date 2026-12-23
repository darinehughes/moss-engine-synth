"""Small, bounded 48 kHz block synth; no threads, files, or device access.

The runtime serializes MIDI/control changes with render(). Voices keep their
ages across blocks instead of rendering whole notes. Timbre controls are captured
at note-on; room amount and master level ramp live over 20 ms. This Python/NumPy
prototype is suitable for a buffered desktop stream, not a hard realtime VST
callback. The archived/offline factory renderer is left unchanged.
"""
from dataclasses import dataclass
import math
import numpy as np

from .engine import SR, PEAK_CEILING, MARIMBA_TRIM_DB, ROOM_TAPS, hz
from .presets import Preset, factory
from .palette import palette_voice
from .expanded_voices import VOICES, SUSTAINED, RELEASES, expanded_voice
from .pitch_bend import PitchWheel,valid_bend
from .horizon_voice import HORIZONS, horizon_voice

_BLOCK = 1024
_MAX_RENDER = 16384
_RAMP = round(.020 * SR)
_STEAL_FADE = round(.005 * SR)
_PERCUSSIVE_LIFETIME = 30 * SR
_WOOD_TAPS = ((round(.071*SR), .055), (round(.139*SR), .035), (round(.251*SR), .015))
_OTHER_TAPS = tuple((round(delay*SR), gain) for delay, gain, _ in ROOM_TAPS)
_ROOM_FRAMES = max(delay for delay, _ in _OTHER_TAPS) + 1
_CENTER = math.sqrt(.5)
_LIMIT = float(np.nextafter(np.float32(PEAK_CEILING), np.float32(0)))


@dataclass
class _Voice:
    preset: Preset
    note: int
    velocity: int
    channel: int
    serial: int
    age: int = 0
    key_down: bool = True
    release_at: int | None = None
    release_frames: int = 0
    release_level: float = 1.0
    pending: '_Voice | None' = None
    pitch_origin: float | None = None
    morph: float | None = None

    @property
    def family(self):
        return 0 if self.preset.instrument == 'marimba' else 1

    @property
    def end(self):
        natural = None if self.preset.instrument in SUSTAINED else _PERCUSSIVE_LIFETIME
        explicit = None if self.release_at is None else self.release_at + self.release_frames
        if natural is None:
            return explicit
        return natural if explicit is None else min(natural, explicit)


class RealtimeSynth:
    """Serialized note/control API with at most max_voices sounding voice slots.

    Channels are zero-based 0..15. Notes outside 36..96 and malformed MIDI values
    are ignored. A repeated note-on releases the earlier key press before starting
    a new voice; sustain may retain its decay. When full, an old slot fades over
    5 ms before its replacement starts. Room tails use fixed-size channel buses.
    """
    def __init__(self, preset=None, max_voices=16):
        if type(max_voices) is not int or not 1 <= max_voices <= 64:
            raise ValueError('max_voices must be between 1 and 64.')
        self.max_voices = max_voices
        self.preset = factory() if preset is None else self._require_preset(preset)
        self._voices = []
        self._serial = 0
        self._sustain = [False]*16
        self._pitch = [PitchWheel() for _ in range(16)]
        self._room = np.zeros((16, 2, _ROOM_FRAMES), dtype=np.float32)
        self._room_remaining = np.zeros((16, 2), dtype=np.int64)
        self._room_position = 0
        self._gain = self._gain_target = 10**(self.preset.output_db/20)
        self._wet = self._wet_target = self.preset.room
        self._gain_remaining = self._wet_remaining = 0
        self._gain_step = self._wet_step = 0.0
        self.last_peak_limited = False

    @staticmethod
    def _require_preset(preset):
        if not isinstance(preset, Preset):
            raise ValueError('Expected a validated MES preset.')
        return preset

    @staticmethod
    def _valid_channel(channel):
        return type(channel) is int and 0 <= channel < 16

    @staticmethod
    def _valid_note(note):
        return type(note) is int and 36 <= note <= 96

    @property
    def active_voice_count(self):
        return len(self._voices)

    def set_preset(self, preset):
        self.preset = self._require_preset(preset)
        gain = 10**(preset.output_db/20)
        if gain != self._gain_target:
            self._gain_target = gain
            self._gain_remaining = _RAMP
            self._gain_step = (gain-self._gain)/_RAMP
        if preset.room != self._wet_target:
            self._wet_target = preset.room
            self._wet_remaining = _RAMP
            self._wet_step = (preset.room-self._wet)/_RAMP

    @staticmethod
    def _release_gain(voice):
        if voice.release_at is None:
            return 1.0
        position = min(1, max(0, (voice.age-voice.release_at)/voice.release_frames))
        return voice.release_level * (.5+.5*math.cos(math.pi*position))

    def _release(self, voice, steal=False):
        if voice.release_at is not None and not steal:
            return
        level = self._release_gain(voice)
        seconds = {'marimba': .20, 'key': .35, 'glass': .4,
                   'pad': 1.2*voice.preset.decay, 'pluck': .25, 'bass': .25, 'reed': .4, **RELEASES}[voice.preset.instrument]
        voice.release_level = level
        voice.release_at = voice.age
        voice.release_frames = _STEAL_FADE if steal else max(1, round(seconds*SR))

    def note_on(self, note, velocity, channel=0):
        if not self._valid_note(note) or not self._valid_channel(channel):
            return
        if type(velocity) is not int or not 0 <= velocity <= 127:
            return
        if velocity == 0:
            self.note_off(note, channel)
            return
        # MIDI does not identify repeated presses beyond channel and key.
        self.note_off(note, channel)
        self._serial += 1
        new = _Voice(self.preset, note, velocity, channel, self._serial)
        if len(self._voices) < self.max_voices:
            self._voices.append(new)
        else:
            old = min(self._voices, key=lambda voice: (voice.release_at is None, voice.serial))
            self._release(old, steal=True)
            old.pending = new

    def note_off(self, note, channel=0):
        if not self._valid_note(note) or not self._valid_channel(channel):
            return
        for voice in self._voices:
            if voice.note == note and voice.channel == channel:
                voice.key_down = False
                if not self._sustain[channel]:
                    self._release(voice)
            pending = voice.pending
            if pending is not None and pending.note == note and pending.channel == channel:
                pending.key_down = False
                if not self._sustain[channel]:
                    voice.pending = None

    def pitch_bend(self, value, channel=0):
        if valid_bend(value,channel):
            self._pitch[channel].set(value)

    def sustain(self, channel, down):
        if not self._valid_channel(channel):
            return
        self._sustain[channel] = bool(down)
        if not down:
            for voice in self._voices:
                if voice.channel == channel and not voice.key_down:
                    self._release(voice)
                if voice.pending is not None and voice.pending.channel == channel and not voice.pending.key_down:
                    voice.pending = None

    def all_notes_off(self, channel=None, immediate=False):
        if channel is not None and not self._valid_channel(channel):
            return
        channels = range(16) if channel is None else (channel,)
        for selected in channels:
            self._sustain[selected] = False
        retained = []
        for voice in self._voices:
            selected = channel is None or voice.channel == channel
            pending_selected = voice.pending is not None and (channel is None or voice.pending.channel == channel)
            if pending_selected:
                voice.pending = None
            if selected:
                voice.key_down = False
                if immediate:
                    # A different-channel pending voice still belongs to its owner.
                    if voice.pending is not None:
                        retained.append(voice.pending)
                    continue
                self._release(voice)
            retained.append(voice)
        self._voices = retained
        if immediate:
            for selected in channels:
                self._room[selected].fill(0)
                self._room_remaining[selected].fill(0)

    def panic(self):
        self.all_notes_off(immediate=True)
        for wheel in self._pitch:wheel.reset()
        self._room_position = 0
        self.last_peak_limited = False

    def _horizon(self, voice, ages, t, clock):
        p = voice.preset
        # Move only matching voices with the fader. A held note carried across
        # a preset change retains its own articulation and stereo image.
        now = p.mallet if voice.morph is None else voice.morph
        target = self.preset.mallet if self.preset.instrument == p.instrument else now
        if now == target:
            morph = now
        else:
            delta = (ages-voice.age+1)*(2./(.04*SR))
            morph = now+math.copysign(1., target-now)*np.minimum(delta, abs(target-now))
            voice.morph = float(morph[-1])
        mid, side = horizon_voice(p, t, voice.note, clock, voice.velocity, morph)
        gain = voice.velocity/127.
        if voice.release_at is not None:
            remaining = np.clip((ages-voice.release_at)/voice.release_frames, 0, 1)
            gain = gain * voice.release_level*(.5+.5*np.cos(np.pi*remaining))
        return (mid*gain).astype(np.float32), (side*gain).astype(np.float32)

    def _voice_audio(self, voice, frames, pitch=None):
        p = voice.preset
        # Percussive voices have a bounded age and retain the original float32
        # arithmetic. Sustained pads use float64 time to avoid long-hold precision loss.
        dtype = np.float64 if p.instrument == 'pad' or p.instrument in VOICES or p.instrument in HORIZONS else np.float32
        ages = np.arange(voice.age, voice.age+frames, dtype=dtype)
        t = ages/SR
        osc_t=t
        if pitch is not None:
            if voice.pitch_origin is None:voice.pitch_origin=float(pitch[0])-voice.age
            osc_t=(pitch-voice.pitch_origin)/SR
        if p.instrument in HORIZONS:
            return self._horizon(voice, ages, t, osc_t)
        f, phase = hz(voice.note), .4
        attack = p.attack_ms/1000
        if p.instrument == 'marimba':
            decay = .78*(261.6256/f)**.45*p.decay
            y = np.sin(2*np.pi*f*osc_t)*np.exp(-t/decay)
            y += .16*p.brightness*np.sin(2*np.pi*f*4.0*osc_t+phase)*np.exp(-t/.045)
            y += .015*p.brightness*np.sin(2*np.pi*f*10.2*osc_t+phase*.3)*np.exp(-t/.014)
            y += .08*p.mallet*np.sin(2*np.pi*f*.53*osc_t)*np.exp(-t/.022)
            y += .05*p.brightness*np.sin(2*np.pi*f*2*osc_t+phase*.2)*np.exp(-t/.055)
            y *= (1-np.exp(-t/attack))/1.22
            y *= 10**(MARIMBA_TRIM_DB/20)
        elif p.instrument in VOICES:
            y = expanded_voice(p, t, f, phase, phase_time=osc_t, velocity=voice.velocity)
        elif p.instrument in ('pluck', 'bass', 'reed'):
            y = palette_voice(p, t, f, phase,phase_time=osc_t)
        elif p.instrument in ('key', 'glass'):
            key = p.instrument == 'key'
            modes = (((1, 1, 2.65), (2, .21, 1.45), (3, .065, .8), (4, .018, .45)) if key else
                     ((1, 1, 3.2), (2.756, .17, 1.7), (5.404, .035, .9), (8.933, .008, .45)))
            y = np.zeros_like(t)
            for ratio, level, decay in modes:
                y += level*(1 if ratio == 1 else p.brightness)*np.sin(2*np.pi*f*ratio*osc_t+phase)*np.exp(-t/(decay*p.decay))
            onset = np.clip(t/(.006 if key else .003), 0, 1)
            y *= (1-np.exp(-t/attack))*(.5-.5*np.cos(np.pi*onset))/(1.294 if key else 1.213)
        else:
            y = np.zeros_like(t)
            for harmonic, level in ((1, 1.0), (2, .115), (3, .065), (4, .022), (5, .012)):
                for detune, gain in ((-.00115, .32), (0, .36), (.00091, .32)):
                    movement = .045*np.sin(2*np.pi*(.045+harmonic*.002)*t+phase)
                    y += level*(1 if harmonic == 1 else p.brightness)*gain*np.sin(2*np.pi*f*harmonic*(1+detune)*osc_t+phase+movement)
            breath = .83+.12*np.sin(2*np.pi*.031*t+phase)+.05*np.sin(2*np.pi*.077*t+phase/2)
            onset = np.clip(t/attack, 0, 1)
            y *= (.5-.5*np.cos(np.pi*onset))*breath/1.214
        if p.instrument not in SUSTAINED:
            remaining = np.clip((_PERCUSSIVE_LIFETIME-ages)/(SR*.25), 0, 1)
            y *= .5-.5*np.cos(np.pi*remaining)
        if voice.release_at is not None:
            remaining = np.clip((ages-voice.release_at)/voice.release_frames, 0, 1)
            y *= voice.release_level*(.5+.5*np.cos(np.pi*remaining))
        return (y*(voice.velocity/127)).astype(np.float32)

    def _smooth(self, field, frames):
        value = getattr(self, '_'+field)
        remaining = getattr(self, '_'+field+'_remaining')
        target = getattr(self, '_'+field+'_target')
        if not remaining:
            return value
        count = min(frames, remaining)
        result = np.empty(frames, dtype=np.float32)
        result[:count] = value + getattr(self, '_'+field+'_step')*np.arange(1, count+1)
        result[count:] = target
        setattr(self, '_'+field, target if count == remaining else float(result[count-1]))
        setattr(self, '_'+field+'_remaining', remaining-count)
        return result

    def _render_block(self, frames):
        pitch = [wheel.curve(frames) for wheel in self._pitch]
        dry = {}
        side = None
        retained = []
        for voice in self._voices:
            offset = 0
            while voice is not None and offset < frames:
                end = voice.end
                count = frames-offset if end is None else min(frames-offset, max(0, end-voice.age))
                if count:
                    bus = (voice.channel, voice.family)
                    if bus not in dry:
                        dry[bus] = np.zeros(frames, dtype=np.float32)
                    curve=pitch[voice.channel]
                    samples = self._voice_audio(voice, count, None if curve is None else curve[offset:offset+count])
                    if isinstance(samples, tuple):
                        samples, width = samples
                        if side is None:
                            side = np.zeros(frames, dtype=np.float32)
                        side[offset:offset+count] += width
                    dry[bus][offset:offset+count] += samples
                    voice.age += count
                    offset += count
                if end is not None and voice.age >= end:
                    voice = voice.pending
                else:
                    break
            if voice is not None:
                retained.append(voice)
        self._voices = retained
        output = np.zeros(frames, dtype=np.float32)
        wet = np.zeros(frames, dtype=np.float32)
        indices = (self._room_position + np.arange(frames)) % _ROOM_FRAMES
        # All chunks are shorter than the earliest tap. Read before writing so
        # the longest ring delay cannot overwrite its own source in this block.
        buses = set(dry)
        buses.update(tuple(index) for index in np.argwhere(self._room_remaining > 0))
        for channel, family in buses:
            taps = _WOOD_TAPS if family == 0 else _OTHER_TAPS
            history = self._room[channel, family]
            for delay, level in taps:
                wet += history[(indices-delay) % _ROOM_FRAMES]*level
            mono = dry.get((channel, family))
            if mono is not None:
                output += mono
                history[indices] = mono
                self._room_remaining[channel, family] = max(delay for delay, _ in taps)+frames
            else:
                history[indices] = 0
            self._room_remaining[channel, family] = max(0, self._room_remaining[channel, family]-frames)
            if not self._room_remaining[channel, family]:
                # Wood taps finish sooner than the shared ring's longest delay.
                # Inactive buses stop advancing their storage, so clear the whole
                # ring once: otherwise a later note can read an old, wrapped tap.
                history.fill(0)
        self._room_position = (self._room_position+frames) % _ROOM_FRAMES
        output += wet*self._smooth('wet', frames)
        gain = self._smooth('gain', frames)*_CENTER
        if side is not None:
            stereo = np.column_stack(((output+side)*gain, (output-side)*gain))
            if not np.isfinite(stereo).all():
                self.panic()
                stereo.fill(0)
            self.last_peak_limited |= bool(np.any(np.abs(stereo) > _LIMIT))
            return np.clip(stereo, -_LIMIT, _LIMIT)
        output *= gain
        if not np.isfinite(output).all():
            self.panic()
            output.fill(0)
        self.last_peak_limited |= bool(np.any(np.abs(output) > _LIMIT))
        np.clip(output, -_LIMIT, _LIMIT, out=output)
        return np.column_stack((output, output))

    def render(self, frames):
        if type(frames) is not int or not 0 <= frames <= _MAX_RENDER:
            raise ValueError(f'Block length must be an integer from 0 to {_MAX_RENDER}.')
        self.last_peak_limited = False
        output = np.empty((frames, 2), dtype=np.float32)
        for start in range(0, frames, _BLOCK):
            output[start:start+_BLOCK] = self._render_block(min(_BLOCK, frames-start))
        return output
