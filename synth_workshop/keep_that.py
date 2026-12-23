"""Bounded retrospective capture of MES output, never a device or microphone.

The audio owner appends immutable blocks using a nonblocking lock. Snapshotting
only copies references; concatenation, MIDI conversion and all disk I/O belong
to the save worker. This buffered Python application is not hard realtime.
"""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import json
import struct
import threading
import uuid

import numpy as np
from .engine import SR
from .audio import write_wav, midi_track, vlq
from .pipeline import save_pipeline
from .pitch_bend import valid_bend

MAX_CAPTURE_BLOCKS = 24576  # Full minute at 128-frame callbacks, with room for bar splits.
GROUPS = ('Your playing + arp', 'Sequence', 'Companion', 'Companion bass', 'Drums')


def _state_event(state, event):
    frame, group, kind, channel, note, value = event
    key = (group, channel, note)
    pedal = (group, channel, -1)
    if kind == 'on':
        state[key] = (value, True)
    elif kind == 'off':
        if key in state and state.get(pedal, False):
            state[key] = (state[key][0], False)
        else:
            state.pop(key, None)
    elif kind == 'bend':
        state[(group,channel,-2)] = value
    elif kind == 'pedal':
        state[pedal] = bool(value)
        if not value:
            for held in tuple(state):
                if held[:2] == key[:2] and held[2] >= 0 and not state[held][1]:
                    del state[held]
    elif kind == 'clear':
        for held in tuple(state):
            if held[0] == group and held[2] != -2 and (channel == -1 or held[1] == channel):
                del state[held]


@dataclass(frozen=True)
class Capture:
    chunks: tuple
    state: dict
    start: int
    end: int
    dropped_blocks: int
    dropped_events: int
    parts: tuple = ()
    bars: tuple = ()

    @property
    def seconds(self):
        return (self.end - self.start) / SR

    def materialize(self):
        audio = np.zeros((self.end-self.start, 2), np.float32)
        events, state = [], self.state.copy()
        coverage = 0
        for start, block, notes in self.chunks:
            a, b = max(start, self.start), min(start+len(block), self.end)
            if b > a:
                audio[a-self.start:b-self.start] = block[a-start:b-start]
                coverage += b-a
            for event in notes:
                if event[0] < self.start:
                    _state_event(state, event)
                elif event[0] <= self.end:
                    events.append((event[0]-self.start, *event[1:]))
        initial = []
        for (group, channel, note), value in sorted(state.items()):
            if note == -2:
                initial.append((0, group, 'bend', channel, 0, value))
            elif note == -1 and value:
                initial.append((0, group, 'pedal', channel, 64, 127))
            elif note >= 0:
                initial.append((0, group, 'on', channel, note, value[0]))
                if not value[1]:
                    initial.append((0, group, 'off', channel, note, 0))
        return audio, initial+events, len(audio)-coverage


class RollingCapture:
    def __init__(self, seconds=60):
        if not 1 <= seconds <= 60:
            raise ValueError('Capture length must be 1-60 seconds.')
        self.frames = round(seconds*SR)
        self.clock = 0
        self._chunks = deque()
        self._parts = deque()
        self._bars = deque(maxlen=256)
        self.mix = None
        self.bar = None
        self._state = {}
        self._pending = []
        self._event_count = 0
        self._lock = threading.Lock()
        self._last_sound = None
        self.dropped_blocks = self.dropped_events = 0

    def event(self, frame, group, kind, channel, note, value):
        if len(self._pending) < 4096:
            self._pending.append((frame, group, kind, channel, note, value))
        else:
            self.dropped_events += 1

    def finish(self, audio):
        parts=self.mix.stems if self.mix is not None else None
        bar,self.bar=self.bar,None
        start = self.clock
        self.clock += len(audio)
        if not len(audio):
            return
        audible = float(np.max(np.abs(audio))) > 10**(-90/20)
        if audible:
            self._last_sound = self.clock
        # Stop/idle silence cannot erase a performance. Keep up to four seconds
        # of tail silence; the next audible playing starts advancing the window.
        retain = self._last_sound is not None and start < self._last_sound+4*SR
        if not self._lock.acquire(blocking=False):
            self.dropped_blocks += 1
            return
        try:
            notes = tuple(self._pending)
            self._pending.clear()
            if retain:
                block = np.array(audio, dtype=np.float32, copy=True)
                block.flags.writeable = False
                self._chunks.append((start, block, notes))
                if parts:self._parts.append((start,parts))
                if bar is not None and start<=bar<self.clock:self._bars.append(bar)
                self._event_count += len(notes)
                limit = self.clock-self.frames
                while (len(self._chunks) > MAX_CAPTURE_BLOCKS or self._event_count > 65536 or
                       (self._chunks and self._chunks[0][0]+len(self._chunks[0][1]) <= limit)):
                    expired = self._chunks.popleft()[2]
                    self._event_count -= len(expired)
                    for event in expired:
                        _state_event(self._state, event)
                while self._parts and self._parts[0][0] < self._chunks[0][0]:self._parts.popleft()
            elif not self._chunks:
                for event in notes:
                    _state_event(self._state, event)
            # When frozen, preserve the capture boundary state with the audio.
        finally:
            self._lock.release()

    def snapshot(self):
        with self._lock:
            if not self._chunks:
                raise ValueError('Play something first. Keep that! remembers live MES audio, including MIDI and generated parts.')
            chunks = tuple(self._chunks)
            end = chunks[-1][0]+len(chunks[-1][1])
            return Capture(chunks, self._state.copy(), max(chunks[0][0], end-self.frames), end,
                           self.dropped_blocks, self.dropped_events,tuple(self._parts),tuple(self._bars))


class CapturedVoice:
    """Transparent control observer; the original synth still renders the DSP."""
    def __init__(self, synth, recorder, group):
        self.synth, self.recorder, self.group = synth, recorder, group
        self.frame = 0
        self._bends = {}

    def __getattr__(self, name):
        return getattr(self.synth, name)

    def _event(self, kind, channel=0, note=0, value=0):
        self.recorder.event(self.frame, self.group, kind, channel, note, value)

    def note_on(self, note, velocity, channel=0):
        self.synth.note_on(note, velocity, channel)
        if type(note) is int and 36 <= note <= 96 and type(channel) is int and 0 <= channel < 16 and type(velocity) is int and 0 <= velocity <= 127:
            self._event('on' if velocity else 'off', channel, note, velocity)

    def note_off(self, note, channel=0):
        self.synth.note_off(note, channel)
        if type(note) is int and 36 <= note <= 96 and type(channel) is int and 0 <= channel < 16:
            self._event('off', channel, note)

    def pitch_bend(self,value,channel=0):
        if not valid_bend(value,channel):return
        self.synth.pitch_bend(value,channel)
        if self._bends.get(channel,8192)!=value:
            self._bends[channel]=value
            self._event('bend',channel,0,value)

    def sustain(self, channel, down):
        self.synth.sustain(channel, down)
        self._event('pedal', channel, 64, 127 if down else 0)

    def all_notes_off(self, channel=None, immediate=False):
        self.synth.all_notes_off(channel, immediate)
        self._event('clear', -1 if channel is None else channel)

    def panic(self):
        self.synth.panic()
        self._event('clear', -1)
        for channel,value in self._bends.items():
            if value!=8192:self._event('bend',channel,0,8192)
        self._bends.clear()

    def render(self, frames):
        audio = self.synth.render(frames)
        if self.recorder.mix is not None:
            audio=self.recorder.mix.process(self.group,self.frame-self.recorder.clock,audio)
        self.frame += frames
        return audio


def captured_midi(events, frames, bpm=96):
    """Separate instrument tracks/ports, original input channels and exact time.

    A fixed export tempo preserves elapsed-time timing even if live tempo varied.
    WAV is authoritative: MIDI cannot reproduce FX, voice stealing or audition
    mutes. Each generated part gets its own track and MIDI port for DAW routing.
    """
    tempo = round(60_000_000/bpm)
    tick = lambda frame: max(0, round(frame/SR*960*1_000_000/tempo))
    end = tick(frames)
    tracks = [midi_track([(0, 0, b'\xff\x51\x03'+tempo.to_bytes(3, 'big'))], end)]
    for group, title in enumerate(GROUPS):
        name = title.encode('utf-8')
        data = [(0, 0, b'\xff\x03'+vlq(len(name))+name),
                (0, 0, bytes((255, 33, 1, group)))]
        active, channels = set(), set()
        # Preserve event ordering at identical sample positions (including
        # boundary retriggers and sustain); note-off before a repeated note-on.
        messages = []
        bent_channels=sorted({channel for _,source,kind,channel,_,_ in events if source==group and kind=='bend'})
        # Declare this instrument's fixed +/-2-semitone range on bend tracks.
        for channel in bent_channels:
            messages.extend((0,bytes((176+channel,cc,value))) for cc,value in ((101,0),(100,0),(6,2),(38,0),(101,127),(100,127)))
        drum_ends = {}
        for frame, source, kind, channel, note, value in events:
            if source != group:
                continue
            position = min(end, tick(frame))
            if channel >= 0:
                channels.add(channel)
            key = (channel, note)
            if kind in ('on', 'hit'):
                if kind == 'hit' and key in drum_ends:
                    previous = drum_ends[key]
                    when, message = messages[previous]
                    messages[previous] = (min(when, position), message)
                if key in active:
                    messages.append((position, bytes((128+channel, note, 0))))
                messages.append((position, bytes((144+channel, note, value))))
                active.add(key)
                if kind == 'hit':
                    messages.append((min(end, max(position+1, tick(frame+.08*SR))), bytes((128+channel, note, 0))))
                    drum_ends[key] = len(messages)-1
                    active.discard(key)
            elif kind == 'off':
                messages.append((position, bytes((128+channel, note, 0))))
                active.discard(key)
            elif kind == 'bend':
                messages.append((position,bytes((224+channel,value&127,(value>>7)&127))))
            elif kind == 'pedal':
                messages.append((position, bytes((176+channel, 64, value))))
            elif kind == 'clear':
                for c in (range(16) if channel == -1 else (channel,)):
                    messages += [(position, bytes((176+c, 64, 0))), (position, bytes((176+c, 123, 0)))]
                active = {key for key in active if channel != -1 and key[0] != channel}
        for channel, note in sorted(active):
            messages.append((end, bytes((128+channel, note, 0))))
        for channel in sorted(channels):
            messages += [(end, bytes((176+channel, 64, 0))), (end, bytes((176+channel, 123, 0)))]
        messages.extend((end,bytes((224+channel,0,64))) for channel in bent_channels)
        data.extend((when, index+1, message) for index, (when, message) in enumerate(messages))
        tracks.append(midi_track(data, end))
    return b'MThd'+struct.pack('>IHHH', 6, 1, len(tracks), 960)+b''.join(tracks)


def save_capture(directory, capture, pipeline):
    audio, events, missing = capture.materialize()
    name = datetime.now().strftime('Keep-%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8]
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    staging = directory/('.'+name+'.saving')
    staging.mkdir()
    # Failed saves remain visibly marked .saving, never a false successful take.
    write_wav(staging/'performance.wav', audio)
    (staging/'performance.mid').write_bytes(captured_midi(events, len(audio), pipeline.arp.bpm))
    save_pipeline(staging/'sound.json', pipeline)
    report = dict(version=1, sample_rate=SR, frames=len(audio), seconds=capture.seconds,
                  missing_audio_frames=missing, dropped_capture_blocks=capture.dropped_blocks,
                  dropped_capture_events=capture.dropped_events, groups=GROUPS, events=events,
                  note='WAV captures heard post-FX output. MIDI includes all parts, even audition-muted parts; route each track separately. Fixed export tempo preserves real timing. sound.json is the settings/model at Keep time, not automation history.')
    (staging/'performance.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    from .highlights import save_parts
    save_parts(staging,capture,events,pipeline)
    destination = directory/name
    staging.rename(destination)
    return destination


class TakeWriter:
    """One outstanding save; a failed write retains the frozen take for Retry."""
    def __init__(self):
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='MES-keep')
        self.future = None
        self.pending = None

    def submit(self, directory, capture, pipeline):
        if self.future is not None and not self.future.done():
            raise RuntimeError('A take is still being saved.')
        self.pending = (directory, capture, pipeline)
        self.future = self._pool.submit(save_capture, *self.pending)

    def poll(self):
        if self.future is None or not self.future.done():
            return None
        future, self.future = self.future, None
        try:
            path = future.result()
            self.pending = None
            return path, None
        except Exception as error:
            return None, error

    def close(self, wait=False):
        self._pool.shutdown(wait=wait)
