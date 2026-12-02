"""Three complete, editable performances. Loading a garden is always silent."""
from dataclasses import replace
from .first_light import first_light_presets
from .performance_scenes import PerformanceScene
from .sequencer import SequencePattern,Step
from .drums import drum_patterns

DEFAULT_GARDEN='Hearth Unfolding'


def song_garden_presets():
    old=first_light_presets()
    specs=(
        (DEFAULT_GARDEN,0,'pad','Major','4/4',84,3600,
         'Warm keys / open-sky chords / a growing bassline',
         dict(reverb=.48,delay=.28,feedback=.43,decay_seconds=6.4,bloom=.64,
              reverse=.35,prism=.44,drift=.34,mist=.08,chorus_mix=.52,ring_mix=0.,fuzz_mix=.12)),
        ('Moss Moon Waltz',5,'key','Major','3/4',102,3601,
         'Wood / dancing lantern keys / a shaker waltz',
         dict(reverb=.39,delay=.28,feedback=.39,decay_seconds=4.8,bloom=.48,
              reverse=.30,prism=.38,drift=.32,mist=.05,chorus_mix=.58,ring_mix=0.,fuzz_mix=.20)),
        ('Lanterns Below',2,'pluck','Minor','6/8',78,3602,
         'Glass / silver strings / a shell-percussion tide',
         dict(reverb=.53,delay=.33,feedback=.48,decay_seconds=7.2,bloom=.72,
              reverse=.55,prism=.60,drift=.45,mist=.12,chorus_mix=.46,ring_mix=.04,fuzz_mix=.10)),
    )
    result=[]
    for name,index,partner,scale,meter,bpm,seed,mood,effects in specs:
        base=old[index].pipeline
        duet=replace(base.duet,enabled=True,instrument=partner,mode='Chords & bass',
            behavior='Grow a song',scale=scale,meter=meter,density=.88,adventure=.38,
            key=0,register='Below',output_db=-24,bass_db=-30,continuation='Until Stop',seed=seed)
        arp=replace(base.arp,enabled=False,latch=False,bpm=bpm)
        fx=replace(base.effects,**effects,delay_ms=60000/bpm*.75,tremolo_hz=bpm/120,
                   tremolo_depth=.15,delay_duck=.48,echo_pattern='cascade' if index==0 else 'orbit')
        # A single deliberate note demonstrates the real growth engine.
        # The regular sequencer remains an editable, separate instrument.
        count=16 if meter=='4/4' else 12
        pattern=SequencePattern(tuple(Step(60 if i==0 else None,80) for i in range(count)),'1/8',.65,0,meter)
        drums=next(pattern for pattern in drum_patterns().values() if pattern.meter==meter)
        drums=replace(drums,kit={0:'Broken Choir',5:'Hearth Shakers',2:'Voyager Shells'}[index],level_db={0:-23,5:-22,2:-24}[index],grow=True)
        pipeline=replace(base,name=name,instrument=base.instrument.changed(name=name,output_db=-21),effects=fx,
            duet=duet,arp=arp,sequence=pattern,drums=drums,generative=replace(base.generative,surprise=.14,seed=seed))
        result.append(PerformanceScene(name,mood,
            'Play in C '+scale.lower()+'. One note starts it; your next notes steer it. Continues until STOP.',pipeline))
    return tuple(result)
