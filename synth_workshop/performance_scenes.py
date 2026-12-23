"""Original performance scenes and four musical, stateless macro mappings.

These are ordinary Pipeline snapshots. No devices, worker threads, audio files,
or hidden macro state: saving a sound keeps the actual editable parameters.
"""
from dataclasses import dataclass, replace
import math
from .presets import factory
from .horizon_voice import HORIZONS
from .effects import FXSettings
from .duet import DuetSettings, SCALES
from .generative import GenerativeSettings
from .midi_runtime import ArpSettings
from .pipeline import Pipeline
from .sequencer import SequencePattern, Step

MACROS = ('Tone', 'Space', 'Motion', 'Companion')


def fit_preview(events, duet):
    """Keep the explicit demo phrase in the displayed harmony; never remap MIDI."""
    allowed=tuple(n for n in range(36,97) if (n-duet.key)%12 in SCALES[duet.scale])
    return tuple(replace(e,note=min(allowed,key=lambda n:(abs(n-e.note),n))) for e in events)


def _unit(value):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError('Musical controls must be between 0 and 1.')
    return float(value)


def macro_values(voice, fx, duet):
    """Readouts follow the real parameters, including edits in the Workshop."""
    clamp = lambda v: min(1., max(0., v))
    return {'Tone': clamp((voice.brightness-.35)/1.25),
            'Space': clamp(fx.reverb/.5) if fx.enabled else 0.,
            'Motion': clamp(fx.drift/.65) if fx.enabled else 0.,
            'Companion': duet.density if duet.enabled else 0.}


def shape_sound(voice, fx, duet, control, value, bpm=96.):
    """Only touch this macro's parameters; preserve level, key, mode and timing.

Tone is dark-to-clear, Space is dry-to-surrounding, Motion is still-to-moving.
Motion animates timbre/FX, leaving the musician's notes and tempo intact.
Companion zero disables its separate voices without releasing the lead.
"""
    value = _unit(value)
    if control not in MACROS: raise ValueError('Unknown musical control.')
    if control == 'Tone':
        character = voice.mallet if voice.instrument in HORIZONS else round(.45+1.05*value,4)
        voice = replace(voice, brightness=round(.35+1.25*value,4), mallet=character)
        fx = replace(fx, tone_hz=round(1200*5**value,2), fuzz_tone_hz=round(1200*4**value,2))
    elif control == 'Space':
        fx = replace(fx, enabled=True, reverb=.5*value, delay=.28*value,
                     decay_seconds=.65+5.35*value, feedback=.18+.32*value,
                     stereo_spread=.85*value, delay_duck=.7, bloom=.32*value)
        voice = replace(voice, room=round(.35*value,4))
    elif control == 'Motion':
        fx = replace(fx, enabled=True, drift=.65*value, tremolo_depth=.32*value,
                     tremolo_hz=max(.1,min(20,bpm/60/2)), tremolo_stereo=.6*value)
    else:
        duet = replace(duet, enabled=value>0, density=value,
                       output_db=-32+12*value, bass_db=-36+12*value)
    return voice, fx, duet


@dataclass(frozen=True)
class PerformanceScene:
    name: str
    mood: str
    tip: str
    pipeline: Pipeline
    preview_note: int | None = None


def performance_scenes():
    """Twelve recoverable, deliberately restrained setups; all load silently."""
    specs = (
        ('Hearth Welcome','Warm / intimate','marimba','key','Together','Major pentatonic','4/4',96,.48,.32,.10,0),
        ('Hearth Waltz','Gentle / 3/4','key','pluck','Support me','Major','3/4',104,.40,.42,.16,.62),
        ('Pip Answers','Playful / conversation','marimba','glass','Answer me','Major pentatonic','4/4',96,.52,.36,.18,.82),
        ("Bram's Afterglow",'Tender / answering strings','key','pluck','Answer me','Major pentatonic','4/4',84,.35,.56,.20,.78),
        ('Moss Garden','Growing / rolling','pluck','key','Build with me','Major','6/8',108,.53,.44,.38,.70),
        ('Fallen Chime','Luminous / floating','glass','pad','Support me','Major pentatonic','4/4',88,.38,.70,.25,.55),
        ('Drowned Horizon','Deep sea / spacious','reed','key','Answer me','Minor pentatonic','4/4',76,.30,.90,.36,.76),
        ("Mamalosa's Dream",'Soft / suspended','pad','glass','Answer me','Minor pentatonic','3/4',72,.28,.72,.42,.72),
        ('PitGoat Stomp','Earthy / low riff','bass','marimba','Support me','Minor','4/4',100,.39,.18,.32,.56),
        ("Voyager's Lantern",'Breathing / wandering','reed','pluck','Support me','Dorian','6/8',90,.44,.58,.30,.58),
        ('Broken Choir March','Grit / gathering band','pluck','key','Build with me','Minor','4/4',112,.58,.30,.44,.74),
        ('Night Lens Dance','Bright / developing motif','glass','pluck','Build with me','Major','3/4',116,.52,.54,.48,.82),
    )
    result=[]
    for index,(name,mood,kind,partner,behavior,scale,meter,bpm,tone,space,motion,company) in enumerate(specs):
        voice=factory(kind).changed(output_db=-23,decay=1.15,attack_ms=320 if kind=='pad' else factory(kind).attack_ms)
        fx=FXSettings(enabled=True,delay_ms=60000/bpm*.75,echo_pattern='orbit' if space>.65 else 'pingpong')
        duet=DuetSettings(instrument=partner,behavior=behavior,meter=meter,mode='Chords & bass' if behavior in ('Support me','Build with me') else 'Countermelody',
                          scale=scale,register='Above' if kind in ('marimba','bass','pad') else 'Below',
                          continuation='1 bar',adventure=.3,seed=2200+index)
        for control,value in zip(MACROS,(tone,space,motion,company)):
            voice,fx,duet=shape_sound(voice,fx,duet,control,value,bpm)
        if kind=='bass':
            fx=replace(fx,fuzz_mix=.18,fuzz_drive=.35,fuzz_level_db=-12)
        if name=='Broken Choir March':
            fx=replace(fx,fuzz_mix=.32,fuzz_drive=.48,fuzz_level_db=-12)
        third=3 if scale.startswith('Minor') or scale=='Dorian' else 4
        sixth=8 if scale.startswith('Minor') else 9
        root=48 if kind=='bass' else 60 if kind in ('marimba','pad') else 72
        contour=(0,None,third,7,None,None,7,None,sixth,third,None,None) if meter!='4/4' else (
                 0,None,third,7,None,None,None,None,7,None,sixth,third,None,None,None,None)
        pattern=SequencePattern(tuple(Step(None if n is None else root+n,78 if i==0 else 66) for i,n in enumerate(contour)),
                                '1/8',.55 if kind!='pad' else .9,0,meter)
        gen=GenerativeSettings(predictive=company>0,arp_influence=.65,surprise=.18,seed=2200+index)
        blank={'version':2,'notes_seen':0,'counts':[],'motifs':[],'context':None}
        pipeline=Pipeline(name,voice,fx,ArpSettings(bpm=bpm),gen,blank,pattern,duet,output_gain_db=12)
        harmony='C '+scale.lower()
        role='Solo instrument. Turn Companion up to invite a second voice.' if not company else behavior+'. Play a short phrase, then leave a gap.'
        result.append(PerformanceScene(name,mood,role+' Harmony: '+harmony+'.',pipeline))
    return tuple(result)
