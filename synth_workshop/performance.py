"""Offline previews can share the same sample-clock arpeggiator as live playing."""
from dataclasses import dataclass, replace
import math
from typing import TYPE_CHECKING
import numpy as np
from .engine import SR, NoteEvent, RenderResult, cancel_check, render
from .midi_runtime import ArpSettings, MidiRuntime, make_arp_events
from .effects import FXSettings, StereoEffects
from .sequencer import SequencePattern, Sequencer, sequence_events, checked_tempo
from .duet import DuetSettings
from .continuation import reply_beats
from .drums import DrumPattern,DrumMachine

if TYPE_CHECKING:
    from .generative import PredictionPlan


@dataclass(frozen=True)
class ArpPerformance:
    notes: tuple[int, ...]
    settings: ArpSettings
    bars: int = 2
    velocity: int = 72
    prediction: 'PredictionPlan | None' = None

    def midi_events(self):
        return make_arp_events(self.notes, self.settings, self.bars, self.velocity, self.prediction)


@dataclass(frozen=True)
class SequencePerformance:
    pattern: SequencePattern
    bpm: float = 96.
    duet: DuetSettings | None = None
    prediction: 'PredictionPlan | None' = None
    audition: str = 'Together'
    drums: DrumPattern | None = None

    def midi_events(self):
        return sequence_events(self.pattern,self.bpm)


@dataclass(frozen=True)
class DrumPerformance:
    pattern: DrumPattern
    bpm: float = 96.
    melody: SequencePerformance | None = None


@dataclass(frozen=True)
class DuetPerformance:
    source: tuple
    settings: DuetSettings
    bpm: float = 96.
    prediction: 'PredictionPlan | None' = None
    drums: DrumPattern | None = None

    def midi_events(self):
        # Standard MIDI export remains the human melody guide. WAV carries both
        # different instruments; this is not a recording of a live performance.
        return self.source


@dataclass(frozen=True)
class EffectPerformance:
    source: object
    effects: FXSettings

    def midi_events(self):
        return self.source.midi_events() if isinstance(self.source, (ArpPerformance, SequencePerformance, DuetPerformance)) else self.source


@dataclass(frozen=True)
class ListeningPerformance:
    source: object
    gain_db: float


def _reply_end(settings, music, bpm, meter=None, cap=None):
    """Finite export window. Until Stop renders four bars, never an endless file."""
    if settings is None or not settings.enabled or settings.continuation=='Short reply':return None
    end=music+round(reply_beats(settings.continuation,meter or settings.meter,export=True)*60/bpm*SR)
    return min(end,cap) if cap is not None else end


def render_performance(preset, events, cancel=None):
    if isinstance(events,ListeningPerformance):
        from .listening_output import ListeningOutput
        processor=ListeningOutput(events.gain_db)
        original=render_performance(preset,events.source,cancel)
        audio=np.empty_like(original.audio)
        for start in range(0,len(audio),512):
            cancel_check(cancel)
            audio[start:start+512]=processor.process(original.audio[start:start+512])
        peak=float(np.max(abs(audio)))
        return RenderResult(audio,20*math.log10(max(peak,1e-12)),original.attenuation_db)
    if isinstance(events, EffectPerformance):
        original = render_performance(preset, events.source, cancel)
        if not events.effects.enabled:
            return original
        settings = events.effects
        delay_tail = settings.delay_ms/1000 * max(1, settings.delay_right_ratio) * math.log(.0001)/math.log(max(settings.feedback, .000001))
        delay_tail = max(delay_tail, settings.delay_ms/1000*max(1, settings.delay_right_ratio))
        if settings.stereo_spread > 0:
            # The spatial return can read as far as three base-delay lengths.
            # With zero feedback, still include the first complete echo before
            # adding the two extra lengths; log-based decay can be shorter.
            delay_tail = max(delay_tail, settings.delay_ms/1000) + 2*settings.delay_ms/1000
        from .dream_trails import TAIL_SECONDS
        dream_tail = TAIL_SECONDS if settings.reverse or settings.prism else 0.
        tail_seconds = max(settings.decay_seconds*1.4, delay_tail, 4.0 if settings.bloom else 1.0, dream_tail)
        tail_seconds=max(tail_seconds,settings.cathedral_seconds*1.4 if settings.cathedral_mix else 0,
                         settings.lantern_ms/1000*2.93+.05 if settings.lantern_mix else 0)
        frames = min(30*SR, len(original.audio)+round(tail_seconds*SR))
        audio = np.zeros((frames, 2), dtype=np.float32)
        processor = StereoEffects(settings)
        for offset in range(0, frames, 512):
            cancel_check(cancel)
            count = min(512, frames-offset)
            block = np.zeros((count, 2), dtype=np.float32)
            available = max(0, min(count, len(original.audio)-offset))
            if available:
                block[:available] = original.audio[offset:offset+available]
            audio[offset:offset+count] = processor.process(block)
        # Bounded exports end gently even with the longest feedback setting.
        fade = min(round(.05*SR), len(audio))
        audio[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)[:, None]
        peak = float(np.max(np.abs(audio)))
        return RenderResult(audio, 20*math.log10(max(peak, 1e-12)), original.attenuation_db)
    if isinstance(events, DrumPerformance):
        bpm=checked_tempo(events.bpm);drums=DrumMachine();drums.play(events.pattern,bpm)
        melody=events.melody
        runtime=sequencer=None
        if melody is not None:
            sequencer=Sequencer(preset);sequencer.play(melody.pattern,bpm,loop=False)
            runtime=MidiRuntime(preset)
            runtime.set_arp(ArpSettings(bpm=bpm))
            if melody.duet is not None:runtime.set_duet(melody.duet)
            runtime.set_prediction(melody.prediction)
        clock_pattern=melody.pattern if melody is not None else events.pattern.clock_pattern()
        music=clock_pattern.boundary(len(clock_pattern.steps),bpm)
        reply_end=_reply_end(melody.duet,music,bpm,clock_pattern.meter) if melody is not None else None
        frames=(reply_end if reply_end is not None else music)+5*SR
        audio=np.zeros((frames,2),np.float32)
        ranges=((0,music),(music,frames)) if reply_end is None else ((0,music),(music,reply_end),(reply_end,frames))
        for begin,end in ranges:
            if begin==music:drums.finish() # Stop new hits; let one-shot tails finish.
            if begin==reply_end and runtime is not None:runtime.duet.panic(release=True)
            for offset in range(begin,end,512):
                cancel_check(cancel);count=min(512,end-offset)
                block=drums.render(count)
                if runtime is not None:block+=runtime.render(count,sequencer=sequencer,audition=melody.audition)
                audio[offset:offset+count]=block
        np.clip(audio,-10**(-6/20),10**(-6/20),out=audio)
        audio[-2400:]*=np.linspace(1,0,2400,dtype=np.float32)[:,None]
        peak=float(np.max(abs(audio)))
        return RenderResult(audio,20*math.log10(max(peak,1e-12)),0.)
    if isinstance(events, DuetPerformance):
        bpm=checked_tempo(events.bpm)
        if not 1<=len(events.source)<=64:raise ValueError('Duet preview needs 1-64 melody notes.')
        timeline=[]
        for event in events.source:
            if not isinstance(event,NoteEvent):raise ValueError('Expected validated melody events.')
            timeline.extend(((round(event.start*SR),1,event.note,event.velocity),
                             (round((event.start+event.duration)*SR),0,event.note,0)))
        timeline.sort()
        end=timeline[-1][0]
        if end>24*SR:raise ValueError('Duet preview melody must fit within 24 seconds.')
        reply_end=_reply_end(events.settings,end,bpm,cap=25*SR)
        frames=reply_end+5*SR if reply_end is not None else min(30*SR,end+round(2*60/bpm*SR)+5*SR)
        runtime=MidiRuntime(preset)
        if events.drums is not None:runtime.set_garden_pattern(events.drums)
        runtime.set_arp(ArpSettings(bpm=bpm))
        runtime.set_duet(events.settings)
        runtime.set_prediction(events.prediction)
        audio=np.empty((frames,2),np.float32)
        offset=index=0
        while offset<frames:
            cancel_check(cancel)
            if offset==reply_end:runtime.duet.panic(release=True)
            while index<len(timeline) and timeline[index][0]<=offset:
                when,on,note,velocity=timeline[index]
                runtime.submit_message((0x90 if on else 0x80)|(note<<8)|(velocity<<16))
                index+=1
            count=min(512,frames-offset)
            if reply_end is not None and offset<reply_end:count=min(count,reply_end-offset)
            if index<len(timeline):count=min(count,timeline[index][0]-offset)
            audio[offset:offset+count]=runtime.render(count)
            offset+=count
        audio[-2400:]*=np.linspace(1,0,2400,dtype=np.float32)[:,None]
        peak=float(np.max(np.abs(audio)))
        return RenderResult(audio,20*math.log10(max(peak,1e-12)),0.)
    if isinstance(events, SequencePerformance):
        bpm = checked_tempo(events.bpm)
        sequencer = Sequencer(preset)
        sequencer.play(events.pattern,bpm,loop=False)
        music=events.pattern.boundary(len(events.pattern.steps),bpm)
        reply_end=_reply_end(events.duet,music,bpm,events.pattern.meter)
        frames=(reply_end if reply_end is not None else music)+5*SR
        runtime=None
        if events.duet is not None:
            runtime=MidiRuntime(preset)
            if events.drums is not None:runtime.set_garden_pattern(events.drums)
            runtime.set_arp(ArpSettings(bpm=bpm))
            runtime.set_duet(events.duet)
            runtime.set_prediction(events.prediction)
        audio = np.empty((frames,2),np.float32)
        ranges=((0,frames),) if reply_end is None else ((0,reply_end),(reply_end,frames))
        for begin,end in ranges:
            if begin==reply_end and runtime is not None:runtime.duet.panic(release=True)
            for offset in range(begin,end,512):
                cancel_check(cancel)
                count = min(512,end-offset)
                audio[offset:offset+count] = (runtime.render(count,sequencer=sequencer,audition=events.audition)
                                              if runtime is not None else sequencer.render(count))
        audio[-2400:] *= np.linspace(1,0,2400,dtype=np.float32)[:,None]
        peak=float(np.max(np.abs(audio)))
        return RenderResult(audio,20*math.log10(max(peak,1e-12)),0.)
    if not isinstance(events, ArpPerformance):
        return render(preset, events, cancel)
    # A finite two-bar capture does not keep latch held beyond the export window.
    settings = replace(events.settings, enabled=True, latch=False)
    events.midi_events()  # Shared input validation before allocating a buffer.
    runtime = MidiRuntime(preset)
    runtime.set_arp(settings)
    runtime.set_prediction(events.prediction)
    runtime.set_preview_notes(list(events.notes), events.velocity)
    music_frames = round(events.bars*4*60/settings.bpm*SR)
    tail_frames = 5*SR
    audio = np.zeros((music_frames+tail_frames, 2), dtype=np.float32)
    for begin, end in ((0, music_frames), (music_frames, len(audio))):
        if begin:
            runtime.clear_preview_notes()
        for offset in range(begin, end, 512):
            cancel_check(cancel)
            count = min(512, end-offset)
            audio[offset:offset+count] = runtime.render(count)
    peak = float(np.max(np.abs(audio)))
    return RenderResult(audio, 20*math.log10(max(peak, 1e-12)), 0.0)
