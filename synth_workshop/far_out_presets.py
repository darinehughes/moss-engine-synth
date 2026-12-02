"""Six deliberately stranger performances; additive to every existing bank."""
from dataclasses import replace
from .song_garden_presets import song_garden_presets
from .performance_scenes import PerformanceScene
from .presets import factory
from .drums import drum_patterns
from .sequencer import SequencePattern,Step
from .duet import KEYS
from .time_signatures import checked_meter


def far_out_presets():
    base=song_garden_presets()[0].pipeline;patterns=drum_patterns()
    specs=(
        ('Night Lens Clockwork Comet','glass','pluck',6,'Minor',126,'Night Lens / 7/8','Night Lens Circuit',
         'Alien glass / seven-beat clockwork / scattered octave trails',
         dict(attack_ms=2,decay=.7,brightness=1.4,mallet=.3),
         dict(ring_mix=.62,ring_hz=466.16,chorus_mix=.18,chorus_hz=2.3,tremolo_depth=.58,tremolo_stereo=.9,
              reverb=.22,decay_seconds=2.8,delay=.40,feedback=.54,delay_right_ratio=1.5,delay_crossfeed=.75,
              echo_pattern='scatter',bloom=.20,reverse=.82,prism=.90,drift=.9,mist=.12,cathedral_mix=.12,lantern_mix=.6)),
        ('PitGoat Rift Machine','bass','reed',3,'Minor',132,'Lens Machines / 4/4','Night Lens Circuit',
         'Fuzz bass / broken machinery / a restless electric band',
         dict(attack_ms=2,decay=.8,brightness=1.35,mallet=1.2),
         dict(fuzz_mix=.76,fuzz_drive=.88,fuzz_tone_hz=3600,fuzz_level_db=-11,ring_mix=.28,ring_hz=77.78,
              tremolo_depth=.72,tremolo_stereo=.45,chorus_mix=.16,reverb=.14,decay_seconds=1.8,
              delay=.27,feedback=.40,echo_pattern='cascade',bloom=.12,reverse=.18,prism=.45,cathedral_mix=.08,lantern_mix=.16)),
        ("Angler's Pressure Dub",'bass','glass',2,'Dorian',84,'Voyager Wake / 4/4','Voyager Shells',
         'Submerged bass / glass replies / long crossing dub echoes',
         dict(attack_ms=7,decay=1.6,brightness=.54,mallet=.75),
         dict(reverb=.30,decay_seconds=4.8,delay=.48,feedback=.76,tone_hz=1600,delay_right_ratio=1.5,
              delay_crossfeed=.90,delay_duck=.72,echo_pattern='dub',bloom=.44,reverse=.35,prism=.55,
              chorus_mix=.35,chorus_hz=.12,tremolo_depth=.13,drift=.8,mist=.18,cathedral_mix=.32,lantern_mix=.85)),
        ('Unlit Crown Ghost Radio','reed','glass',8,'Minor',60,'Unlit Procession / 5/4','Unlit Crown Ritual',
         'Haunted reed / reversed transmissions / distant five-beat ritual',
         dict(attack_ms=78,decay=2.2,brightness=.78,mallet=.45),
         dict(ring_mix=.80,ring_hz=31,chorus_mix=.72,chorus_hz=.09,reverb=.56,decay_seconds=8,
              delay=.32,feedback=.58,tone_hz=2200,echo_pattern='orbit',bloom=.75,reverse=1.,prism=.72,
              drift=1.,mist=.66,tremolo_depth=.35,cathedral_mix=.90,cathedral_seconds=18,lantern_mix=.76)),
        ('Moss Spore Cloud','pad','key',11,'Major pentatonic',60,'Moss Velvet / 3/4','Moss Brushwork',
         'Breathing spores / slow octave clouds / barely-there brush tides',
         dict(attack_ms=110,decay=2.45,brightness=.52,mallet=.25),
         dict(reverb=.58,decay_seconds=8,delay=.18,feedback=.40,echo_pattern='orbit',bloom=1.,reverse=.85,
              prism=1.,chorus_mix=.95,chorus_hz=.08,drift=1.,mist=.55,tremolo_depth=.24,
              cathedral_mix=1.,cathedral_seconds=18,lantern_mix=.75,lantern_ms=1400)),
        ("Bram's Gravity Breakfast",'pluck','reed',7,'Dorian',118,'Unlit Procession / 5/4',"Bram's Hand Drums",
         'Rubbery strings / five-beat tumbles / chopped stereo echoes',
         dict(attack_ms=3,decay=.62,brightness=1.3,mallet=1.1),
         dict(ring_mix=.40,ring_hz=196,chorus_mix=.58,chorus_hz=1.7,tremolo_depth=.88,tremolo_stereo=1.,
              reverb=.18,decay_seconds=2.1,delay=.42,feedback=.57,delay_right_ratio=.75,delay_crossfeed=.65,
              echo_pattern='scatter',bloom=.22,reverse=.55,prism=.72,drift=.75,mist=.12,cathedral_mix=.16,lantern_mix=.48)),
    )
    scenes=[]
    for i,(name,voice,partner,key,scale,bpm,rhythm,kit,mood,tone,fx) in enumerate(specs):
        drums=replace(patterns[rhythm],kit=kit,grow=True,level_db=-29 if i==4 else -26 if i==3 else -23)
        meter=drums.meter;root=(48 if voice=='bass' else 60)+key
        duet=replace(base.duet,instrument=partner,key=key,scale=scale,meter=meter,
            register='Above' if voice=='bass' else 'Below',density=.32 if i==4 else .50 if i==3 else .88,
            adventure=.75 if i in (0,5) else .60,output_db=-28 if i in (3,4) else -25,
            bass_db=-34 if voice=='bass' else -30,seed=4360+i)
        treatment=dict(stereo_spread=.95,delay_ms=60000/bpm*.75,delay_duck=.42,
                       tremolo_hz=.16 if i==4 else .43 if i==3 else bpm/30)
        treatment.update(fx)
        effects=replace(base.effects,**treatment)
        sequence=SequencePattern(tuple(Step(root if n==0 else None,82) for n in range(checked_meter(meter).steps)),
                                 '1/16',.8,0,meter)
        pipeline=replace(base,name=name,instrument=factory(voice).changed(name=name,room=.08,output_db=-22,**tone),
            duet=duet,effects=effects,drums=drums,sequence=sequence,arp=replace(base.arp,bpm=bpm),
            generative=replace(base.generative,fx_influence=.32,arp_influence=.85,surprise=.24,seed=4360+i))
        tip=f'Far out. Play the bright keys in {KEYS[key]} {scale.lower()}; leave gaps to hear the texture unfold. Continues until STOP.'
        scenes.append(PerformanceScene(name,mood,tip,pipeline))
    return tuple(scenes)
