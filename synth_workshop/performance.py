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


def render_performance(preset, events, cancel=None):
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
        tail_seconds = max(settings.decay_seconds*1.4, delay_tail, 4.0 if settings.bloom else 1.0)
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
        music=clock_pattern.boundary(len(clock_pattern.steps),bpm);frames=music+5*SR
        audio=np.zeros((frames,2),np.float32)
        for begin,end in ((0,music),(music,frames)):
            if begin:drums.finish() # Stop new hits; let one-shot tails finish.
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
        frames=min(30*SR,end+round(2*60/bpm*SR)+5*SR)
        runtime=MidiRuntime(preset)
        runtime.set_arp(ArpSettings(bpm=bpm))
        runtime.set_duet(events.settings)
        runtime.set_prediction(events.prediction)
        audio=np.empty((frames,2),np.float32)
        offset=index=0
        while offset<frames:
            cancel_check(cancel)
            while index<len(timeline) and timeline[index][0]<=offset:
                when,on,note,velocity=timeline[index]
                runtime.submit_message((0x90 if on else 0x80)|(note<<8)|(velocity<<16))
                index+=1
            count=min(512,frames-offset)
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
        frames = events.pattern.boundary(len(events.pattern.steps),bpm)+5*SR
        runtime=None
        if events.duet is not None:
            runtime=MidiRuntime(preset)
            runtime.set_arp(ArpSettings(bpm=bpm))
            runtime.set_duet(events.duet)
            runtime.set_prediction(events.prediction)
        audio = np.empty((frames,2),np.float32)
        for offset in range(0,frames,512):
            cancel_check(cancel)
            count = min(512,frames-offset)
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
