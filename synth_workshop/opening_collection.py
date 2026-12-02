"""Eight complete, original one-key performances, not isolated voice presets."""
from dataclasses import replace
from .song_garden_presets import song_garden_presets
from .performance_scenes import PerformanceScene
from .presets import factory
from .drums import drum_patterns
from .sequencer import SequencePattern,Step
from .duet import KEYS
from .time_signatures import checked_meter


def opening_presets():
    base=song_garden_presets()[0].pipeline;patterns=drum_patterns()
    # Voice, partner, harmony and rhythm are part of each finished rack.
    specs=(
        ("Bram's Ember Circle",'pluck','pad',2,'Dorian',92,"Bram's Circle / 6/8",None,
         'Plucked embers / warm chords / dancing hand drums',
         dict(attack_ms=8,decay=1.55,brightness=.72,mallet=.7),
         dict(reverb=.37,decay_seconds=4.6,delay=.30,bloom=.42,reverse=.24,prism=.28,chorus_mix=.35,cathedral_mix=.38,cathedral_seconds=9,lantern_mix=.28)),
        ('Moss Velvet Waltz','key','pad',5,'Major',86,'Moss Velvet / 3/4',None,
         'Velvet keys / floating pad / brushed three-beat sway',
         dict(attack_ms=15,decay=1.8,brightness=.60,mallet=.55),
         dict(reverb=.52,decay_seconds=6.5,delay=.20,bloom=.68,reverse=.32,prism=.42,chorus_mix=.65,cathedral_mix=.70,cathedral_seconds=14,lantern_mix=.25)),
        ('Unlit Crown Procession','reed','key',9,'Minor',76,'Unlit Procession / 5/4',None,
         'Breathing reed / dark chords / five-beat ritual',
         dict(attack_ms=36,decay=1.65,brightness=.48,mallet=.58),
         dict(reverb=.52,decay_seconds=7.4,delay=.32,bloom=.62,reverse=.72,prism=.32,chorus_mix=.40,cathedral_mix=.80,cathedral_seconds=17,lantern_mix=.50,tone_hz=2600)),
        ('Night Lens Fireflies','glass','pluck',0,'Major',112,'Lens Machines / 4/4',None,
         'Glass sparks / answering strings / electric pulse',
         dict(attack_ms=9,decay=1.30,brightness=.70,mallet=.48),
         dict(reverb=.38,decay_seconds=4.4,delay=.39,bloom=.45,reverse=.24,prism=.75,chorus_mix=.25,ring_mix=.09,ring_hz=220,cathedral_mix=.25,cathedral_seconds=8,lantern_mix=.35)),
        ('Voyager Copper Tide','marimba','glass',2,'Minor',96,"Bram's Circle / 6/8",None,
         'Warm wood / glass tide / rolling palms and seeds',
         dict(attack_ms=7,decay=1.4,brightness=.62,mallet=.65),
         dict(reverb=.44,decay_seconds=5.6,delay=.29,bloom=.55,reverse=.64,prism=.48,chorus_mix=.45,cathedral_mix=.50,cathedral_seconds=11,lantern_mix=.65)),
        ('Hearth Paper Moon','reed','key',7,'Major',102,'Moss Velvet / 3/4',None,
         'Gentle reed / lantern keys / brushes and paper clicks',
         dict(attack_ms=28,decay=1.25,brightness=.68,mallet=.6),
         dict(reverb=.34,decay_seconds=3.8,delay=.25,bloom=.38,reverse=.20,prism=.22,chorus_mix=.55,cathedral_mix=.20,cathedral_seconds=7,lantern_mix=.38)),
        ('PitGoat Moon Engine','bass','pad',0,'Minor',106,'Lens Machines / 4/4',None,
         'Round bass / rising pad / a soft electric stomp',
         dict(attack_ms=10,decay=1.25,brightness=.62,mallet=.78),
         dict(reverb=.28,decay_seconds=3.2,delay=.25,bloom=.40,reverse=.20,prism=.32,chorus_mix=.22,fuzz_mix=.28,fuzz_drive=.55,cathedral_mix=.18,cathedral_seconds=8,lantern_mix=.2)),
        ('Broken Choir Stargarden','key','glass',4,'Minor',80,"Bram's Circle / 6/8",'Unlit Crown Ritual',
         'Luminous keys / drifting glass / deep ceremonial drums',
         dict(attack_ms=18,decay=1.9,brightness=.64,mallet=.55),
         dict(reverb=.55,decay_seconds=7.,delay=.28,bloom=.72,reverse=.58,prism=.72,chorus_mix=.56,cathedral_mix=.85,cathedral_seconds=16,lantern_mix=.58)),
    )
    result=[]
    for i,(name,voice,partner,key,scale,bpm,rhythm,kit,mood,tone,space) in enumerate(specs):
        drums=patterns[rhythm];drums=replace(drums,kit=kit or drums.kit,grow=True,level_db=-23 if i in (0,3,6) else -25)
        meter=drums.meter;root=(48 if voice=='bass' else 60)+key
        duet=replace(base.duet,key=key,scale=scale,meter=meter,instrument=partner,
            register='Above' if voice=='bass' else 'Below',density=.82 if i in (0,3,6) else .65,
            adventure=.38 if i in (3,7) else .24,output_db=-25,bass_db=-32 if voice=='bass' else -30,seed=4300+i)
        effects=replace(base.effects,**space,delay_ms=60000/bpm*(.75 if meter=='4/4' else 1.),
            lantern_ms=min(1400,60000/bpm*1.5),delay_duck=.5,echo_pattern=('cascade','orbit','dub','scatter')[i%4],
            tremolo_hz=bpm/120,tremolo_depth=.12 if i in (3,6) else .06)
        sequence=SequencePattern(tuple(Step(root if n==0 else None,82) for n in range(checked_meter(meter).steps)),
                                 '1/16',.8,0,meter)
        p=replace(base,name=name,instrument=factory(voice).changed(name=name,room=.12,output_db=-21,**tone),
            effects=effects,duet=duet,drums=drums,sequence=sequence,arp=replace(base.arp,bpm=bpm),
            generative=replace(base.generative,fx_influence=.42,arp_influence=.75,surprise=.14,seed=4300+i))
        tip=f'Play the bright keys in {KEYS[key]} {scale.lower()}. One note plants the song; your phrase steers it. Continues until STOP.'
        result.append(PerformanceScene(name,mood,tip,p))
    return tuple(result)
