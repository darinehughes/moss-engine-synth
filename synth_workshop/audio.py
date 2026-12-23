"""Local exports and opt-in Windows preview. Importing never touches a device."""
import os
from pathlib import Path
import struct
import tempfile
import numpy as np
import soundfile as sf
from .engine import SR, PEAK_CEILING
from .pcm_timeline import PCMFormat
from .presets import atomic_write


def validate_audio(audio):
    if not isinstance(audio, np.ndarray) or audio.ndim != 2 or audio.shape[1] != 2 or len(audio) == 0:
        raise ValueError('Expected nonempty stereo sample frames.')
    if not np.isfinite(audio).all() or float(np.max(np.abs(audio))) > PEAK_CEILING + 1e-6:
        raise ValueError('Audio exceeds the finite, conservative output range.')


def write_wav(path, audio, subtype='PCM_24'):
    validate_audio(audio)
    if subtype not in ('PCM_16', 'PCM_24'):
        raise ValueError('Use 16- or 24-bit PCM.')
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.mes-', suffix='.wav', dir=path.parent)
    os.close(fd)
    try:
        sf.write(temporary, audio, SR, subtype=subtype, format='WAV')
        info = sf.info(temporary)
        if (info.samplerate, info.channels, info.frames, info.subtype) != (SR, 2, len(audio), subtype):
            raise ValueError('WAV verification failed.')
        # The entire data chunk must contain complete PCM frames, never byte-padding.
        payload = Path(temporary).read_bytes()
        position, found = 12, False
        while position + 8 <= len(payload):
            size = int.from_bytes(payload[position+4:position+8], 'little')
            if payload[position:position+4] == b'data':
                pcm = PCMFormat(2, 3 if subtype == 'PCM_24' else 2, SR)
                data = payload[position+8:position+8+size]
                pcm.require_aligned(data)
                if len(data) != len(audio)*pcm.frame_bytes:
                    raise ValueError('WAV data does not match its frame count.')
                found = True
                break
            position += 8 + size + size % 2
        if not found:
            raise ValueError('WAV has no PCM data chunk.')
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class WindowsPlayer:
    """One replaceable voice using Windows default output; no device reconfiguration."""
    def __init__(self):
        self._path = None
        self._playing = False

    def play(self, audio):
        import winsound  # Lazy: no device API is invoked before a user clicks Play.
        self.stop()
        fd, path = tempfile.mkstemp(prefix='mes-preview-', suffix='.wav')
        os.close(fd)
        self._path = Path(path)
        try:
            # Windows PlaySound reliably accepts PCM16; WAV exports remain PCM24.
            write_wav(self._path, audio, 'PCM_16')
            winsound.PlaySound(str(self._path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            self._playing = True
        except Exception:
            self.stop()
            raise

    def stop(self):
        if self._playing:
            import winsound
            winsound.PlaySound(None, 0)
            self._playing = False
        if self._path is not None:
            try:
                self._path.unlink(missing_ok=True)
            except OSError:
                pass  # A Windows handle can briefly retain the temp file.
            self._path = None


def vlq(value):
    if not 0 <= value <= 0x0fffffff:
        raise ValueError('MIDI delta is out of range.')
    result = [value & 127]
    value >>= 7
    while value:
        result.insert(0, 128 | (value & 127))
        value >>= 7
    return bytes(result)


def midi_track(events, end_tick=None):
    data, previous = bytearray(), 0
    for tick, priority, message in sorted(events, key=lambda e: (e[0], e[1])):
        data.extend(vlq(tick-previous))
        data.extend(message)
        previous = tick
    data.extend(vlq(max(previous, end_tick or 0)-previous))
    data.extend(b'\xff\x2f\x00')
    return b'MTrk' + struct.pack('>I', len(data)) + data


def write_midi(path, events, instrument, bpm=96, *, end_beats=None, meter='4/4'):
    """Editable notes only. A GM guide cannot carry MES synthesis parameters."""
    import math
    if not isinstance(bpm, (int, float)) or not math.isfinite(bpm) or not 60 <= bpm <= 160:
        raise ValueError('Tempo must be 60–160 BPM.')
    if end_beats is not None and (type(end_beats) not in (int, float) or not math.isfinite(end_beats) or not 0 < end_beats <= 1024):
        raise ValueError('MIDI length must be between 0 and 1024 beats.')
    from .time_signatures import checked_meter
    signature=checked_meter(meter)
    programs = {'marimba': 12, 'key': 4, 'glass': 8, 'pad': 89, 'pluck': 24, 'bass': 38, 'reed': 71,
                'tine': 4, 'organ': 16, 'choir': 52, 'bowed': 48, 'brass': 62, 'pulse': 80}
    from .travelling_voices import PLAYERS
    from .horizon_voice import HORIZONS
    programs.update({kind: spec[3] for kind,spec in PLAYERS.items()})
    programs.update({kind: spec[3] for kind,spec in HORIZONS.items()})
    if instrument not in programs:
        raise ValueError('Unknown MIDI instrument.')
    events = sorted(events, key=lambda e: e.start)
    if not 1 <= len(events) <= 64:
        raise ValueError('MIDI export needs 1–64 notes.')
    ppq = 960
    tempo = round(60000000/bpm)
    ticks_per_second = ppq*1000000/tempo
    name = b'Moss Engine Synth - editable note guide'
    meta = [(0, 0, bytes((255,88,4,signature.numerator,signature.denominator.bit_length()-1,signature.midi_clicks,8))),
            (0, 0, b'\xff\x51\x03' + tempo.to_bytes(3, 'big')),
            (0, 1, b'\xff\x03' + vlq(len(name)) + name)]
    notes = [(0, 0, bytes([0xc0, programs[instrument]]))]
    # Deduplicate simultaneous repeated keys, since MIDI note-off is per key/channel.
    unique = {}
    for event in events:
        tick = round(event.start*ticks_per_second)
        key = (tick, event.note)
        if key not in unique or event.duration > unique[key].duration:
            unique[key] = event
    ordered = sorted(unique.items())
    for i, ((start, pitch), event) in enumerate(ordered):
        end = max(start+1, round((event.start+event.duration)*ticks_per_second))
        following = next((k[0] for k, e in ordered[i+1:] if e.note == pitch), None)
        if following is not None:
            end = min(end, following)
        notes += [(start, 4, bytes([0x90, pitch, event.velocity])),
                  (end, 3, bytes([0x80, pitch, 0]))]
    # Preserve the complete sequence loop, including rests after its last note.
    end_tick = None if end_beats is None else round(end_beats*ppq)
    tracks = [midi_track(meta, end_tick), midi_track(notes, end_tick)]
    atomic_write(Path(path), b'MThd' + struct.pack('>IHHH', 6, 1, 2, ppq) + b''.join(tracks))
