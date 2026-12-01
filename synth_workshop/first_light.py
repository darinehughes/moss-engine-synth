"""The opening listening collection: original, editable, silent-load sounds.

No samples or hidden layers. Each is a complete ordinary Pipeline combining
pedals, atmosphere and a responsive companion or predictive arpeggiator.
"""
from dataclasses import replace
from .performance_scenes import PerformanceScene, performance_scenes
from .presets import factory
from .effects import FXSettings
from .duet import DuetSettings
from .sequencer import SequencePattern, Step
from .factory_sounds import _contour_model


def first_light_presets():
    base = performance_scenes()[0].pipeline
    specs = (
        ('Hearth First Light', 'Warm keys / floating halo', 'key',
         dict(attack_ms=14, decay=1.65, brightness=.72, mallet=.55),
         dict(reverb=.43, decay_seconds=4.8, delay=.19, delay_ms=480, feedback=.32,
              tone_hz=4200, bloom=.38, reverse=.22, prism=.28, drift=.12), None),
        ('Moss Velvet', 'Soft pad / slow breathing', 'pad',
         dict(attack_ms=190, decay=1.65, brightness=.56, mallet=.5),
         dict(reverb=.48, decay_seconds=6.2, delay=.12, delay_ms=720, feedback=.28,
              tone_hz=2800, bloom=.50, reverse=.16, prism=.12, drift=.34), None),
        ('Fallen Chime Starlight', 'Glass / orbiting sparks', 'glass',
         dict(attack_ms=12, decay=1.45, brightness=.65, mallet=.45),
         dict(reverb=.38, decay_seconds=4.4, delay=.26, delay_ms=360, feedback=.38,
              tone_hz=6200, bloom=.24, reverse=.12, prism=.62, drift=.16, echo_pattern='orbit'), None),
        ('Drowned Horizon Blue Hour', 'Plucked strings / underwater echoes', 'pluck',
         dict(attack_ms=9, decay=1.55, brightness=.56, mallet=.65),
         dict(reverb=.46, decay_seconds=5.6, delay=.27, delay_ms=640, feedback=.42,
              tone_hz=2400, bloom=.36, reverse=.62, prism=.20, drift=.28, echo_pattern='cascade'), None),
        ('Voyager Afterimage', 'Reed / an answering glass voice', 'reed',
         dict(attack_ms=38, decay=1.25, brightness=.64, mallet=.5),
         dict(reverb=.36, decay_seconds=3.8, delay=.16, delay_ms=520, feedback=.28,
              tone_hz=3600, bloom=.24, reverse=.26, prism=.24, drift=.20), 'Answer me'),
        ('Hearth Kindred', 'Warm wood / soft keys and bass', 'marimba',
         dict(attack_ms=7, decay=1.25, brightness=.7, mallet=.7),
         dict(reverb=.32, decay_seconds=3.4, delay=.14, delay_ms=450, feedback=.27,
              tone_hz=3900, bloom=.22, reverse=.15, prism=.18, drift=.12), 'Support me'),
    )
    result=[]
    for index,(name,mood,kind,voice,space,role) in enumerate(specs):
        fx=FXSettings(**dict(dict(enabled=True, stereo_spread=.82, delay_duck=.75,
                                  delay_crossfeed=.22), **space))
        duet=DuetSettings(enabled=role is not None, behavior=role or 'Together',
            mode='Chords & bass' if role=='Support me' else 'Countermelody',
            instrument='key' if role=='Support me' else 'glass', follow='My playing',
            key=0,scale='Major pentatonic',density=.55,adventure=.18,
            output_db=-27,bass_db=-32,continuation='1 bar',seed=3100+index)
        # A sparse audition leaves space for the returns; selection never starts it.
        notes=(60,None,67,None,72,None,None,None,64,None,69,None,67,None,None,None)
        sequence=SequencePattern(tuple(Step(n,78 if i==0 else 70) for i,n in enumerate(notes)), '1/8',.8,0,'4/4')
        pipeline=replace(base,name=name,instrument=factory(kind).changed(name=name,room=.12,output_db=-23,**voice),
            effects=fx,duet=duet,sequence=sequence,
            generative=replace(base.generative,predictive=role is not None,arp_influence=.5,surprise=.12),
            arp=replace(base.arp,bpm=80))
        pipeline, mood, tip = _performance_recipe(index, pipeline)
        result.append(PerformanceScene(name,mood,tip,pipeline))
    return tuple(result)


def _performance_recipe(index, p):
    """The finished rack, including its musical behavior, recalls as one sound."""
    # Each personality has its own rhythmic relationship and companion voice.
    # Modest parallel drive/compression give the dry onset character before the
    # slower reverse, bloom and echo returns become audible.
    specs = (
        ('Keys / celestial pad / cascading halo', 'pad', 'Support me', 76,
         dict(reverb=.58,decay_seconds=6.8,delay=.34,feedback=.48,tone_hz=5400,
              bloom=.78,reverse=.64,prism=.78,drift=.50,mist=.16,
              fuzz_mix=.16,fuzz_drive=.38,tremolo_depth=.18,echo_pattern='cascade')),
        ('Velvet pad / glass fireflies / breathing tide', 'glass', 'Together', 68,
         dict(reverb=.60,decay_seconds=7.6,delay=.30,feedback=.54,tone_hz=3900,
              bloom=.90,reverse=.78,prism=.55,drift=.72,mist=.25,
              fuzz_mix=.20,fuzz_drive=.42,tremolo_depth=.32,echo_pattern='orbit')),
        ('Predictive glass / two-octave constellation', None, 'Together', 108,
         dict(reverb=.46,decay_seconds=4.8,delay=.42,feedback=.52,tone_hz=7200,
              bloom=.55,reverse=.42,prism=.94,drift=.65,mist=.08,
              fuzz_mix=.14,fuzz_drive=.30,tremolo_depth=.28,echo_pattern='scatter')),
        ('Predictive strings / submerged dub current', None, 'Together', 84,
         dict(reverb=.58,decay_seconds=7.2,delay=.44,feedback=.61,tone_hz=2700,
              bloom=.78,reverse=.94,prism=.64,drift=.70,mist=.22,
              fuzz_mix=.42,fuzz_drive=.60,tremolo_depth=.38,echo_pattern='dub')),
        ('Reed / answering strings / reverse mirage', 'pluck', 'Answer me', 88,
         dict(reverb=.52,decay_seconds=5.8,delay=.36,feedback=.48,tone_hz=4800,
              bloom=.66,reverse=.82,prism=.58,drift=.56,mist=.14,
              fuzz_mix=.25,fuzz_drive=.48,tremolo_depth=.24,echo_pattern='orbit')),
        ('Wood / keys and bass / warm pulsing garden', 'key', 'Build with me', 96,
         dict(reverb=.46,decay_seconds=4.6,delay=.34,feedback=.44,tone_hz=4600,
              bloom=.56,reverse=.46,prism=.54,drift=.46,mist=.10,
              fuzz_mix=.32,fuzz_drive=.52,tremolo_depth=.30,echo_pattern='cascade')),
    )
    mood,partner,behavior,bpm,fx=specs[index]
    effects=replace(p.effects,**fx,stereo_spread=.96,delay_duck=.28,
        delay_ms=60000/bpm*.75,delay_right_ratio=1.5,delay_crossfeed=.32,
        tremolo_hz=bpm/120,tremolo_stereo=.85,fuzz_tone_hz=3600,fuzz_level_db=-12,
        comp_mix=.50,comp_threshold_db=-32,comp_ratio=2.5,comp_attack_ms=18,
        comp_release_ms=260,comp_makeup_db=2)
    from .compressor import RECIPES
    effects=replace(effects,**RECIPES['Feather Touch'],chorus_mix=(.42,.72,.22,.35,.5,.28)[index],
                    chorus_hz=(.3,.18,.65,.22,.4,.55)[index],ring_mix=(0,0,.12,.18,.08,0)[index],ring_hz=(110,110,220,55,165,110)[index])
    arp=replace(p.arp,enabled=partner is None,bpm=bpm,octaves=2,gate=.68,
                division='1/8',latch=False)
    duet=replace(p.duet,enabled=partner is not None,instrument=partner or 'key',
        behavior=behavior,mode='Chords & bass' if behavior in ('Support me','Build with me') else 'Countermelody',
        register='Above' if index in (1,4) else 'Below',density=.82,
        output_db=-23,bass_db=-30,continuation='1 bar',adventure=.25)
    gen=replace(p.generative,adaptive=True,predictive=True,predictive_fx=True,
                fx_influence=.70,arp_influence=.85,surprise=.20,seed=3200+index)
    model=_contour_model(((0,1.),(7,.5),(-3,.5),(-4,2.)))
    tip=('Hold any key or chord; change notes to steer the pattern.' if partner is None else
         'Play in C major. A companion joins you; leave gaps to hear the space.')
    return replace(p,effects=effects,arp=arp,duet=duet,generative=gen,model=model,output_gain_db=12),mood,tip
