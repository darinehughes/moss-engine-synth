"""Character-led performances: original synth interpretations, not sampled instruments."""
from dataclasses import replace
from .song_garden_presets import song_garden_presets
from .performance_scenes import PerformanceScene
from .presets import factory
from .drums import drum_patterns
from .sequencer import SequencePattern,Step
from .duet import KEYS
from .time_signatures import checked_meter


def character_presets():
    base=song_garden_presets()[0].pipeline;patterns=drum_patterns()
    # Each row authors the lead, partner, register, harmony, rhythm and pedal rack.
    specs=(
        ("Hazel's Hearthy Harpsichord",'pluck','key',60,'Major',108,'Moss Velvet / 3/4','Moss Brushwork',
         'Crisp hearth strings / warm keys / a brushed waltz',
         dict(attack_ms=1.5,decay=.62,brightness=1.75,mallet=1.6),
         dict(reverb=.28,decay_seconds=3.2,delay=.22,feedback=.32,echo_pattern='cascade',
              chorus_mix=.16,chorus_hz=.3,bloom=.30,reverse=.08,prism=.18,cathedral_mix=.18,lantern_mix=.16)),
        ("Cora's Contrabassoon",'reed','key',48,'Minor',72,'Broken Choir / 6/8','Unlit Crown Ritual',
         'Low woody reed / lantern keys / a slow ceremonial sway',
         dict(attack_ms=42,decay=1.75,brightness=1.25,mallet=.6),
         dict(reverb=.32,decay_seconds=4.5,tone_hz=2400,delay=.17,feedback=.34,echo_pattern='dub',
              fuzz_mix=.12,fuzz_drive=.22,fuzz_tone_hz=1800,chorus_mix=.12,bloom=.38,
              reverse=.24,prism=.10,cathedral_mix=.28,lantern_mix=.22)),
        ("Kali's Krunchy Kalimba",'marimba','pluck',62,'Dorian',114,"Bram's Circle / 6/8","Bram's Hand Drums",
         'Crunchy thumb-piano spark / nimble strings / palms and seeds',
         dict(attack_ms=2,decay=.68,brightness=1.42,mallet=1.6),
         dict(fuzz_mix=.64,fuzz_drive=.70,fuzz_level_db=-10,fuzz_tone_hz=5200,
              reverb=.24,decay_seconds=2.9,delay=.34,feedback=.44,echo_pattern='scatter',
              chorus_mix=.22,tremolo_depth=.18,tremolo_hz=5.7,reverse=.32,prism=.55,bloom=.22,cathedral_mix=.12,lantern_mix=.36)),
        ("Pip's Pocket Planetarium",'glass','key',77,'Major pentatonic',112,'Night Lens / 7/8','Night Lens Circuit',
         'Tiny star chimes / friendly keys / a seven-beat orbit',
         dict(attack_ms=3,decay=.8,brightness=1.05,mallet=.65),
         dict(reverb=.35,decay_seconds=4.8,delay=.38,feedback=.48,echo_pattern='orbit',
              delay_right_ratio=1.5,delay_crossfeed=.65,chorus_mix=.32,ring_mix=.12,ring_hz=349.23,
              bloom=.45,reverse=.58,prism=.90,cathedral_mix=.40,cathedral_seconds=11,lantern_mix=.72)),
        ("Bram's Buttered Baritone",'bass','reed',57,'Dorian',98,'Voyager Wake / 4/4','Moss Brushwork',
         'Round buttered bass / mellow reed / a loose brush shuffle',
         dict(attack_ms=10,decay=1.6,brightness=.9,mallet=.75),
         dict(reverb=.22,decay_seconds=2.8,delay=.24,feedback=.38,echo_pattern='dub',
              fuzz_mix=.20,fuzz_drive=.35,fuzz_level_db=-9,chorus_mix=.42,chorus_hz=.21,
              bloom=.24,reverse=.12,prism=.15,cathedral_mix=.10,lantern_mix=.18)),
        ("Moss's Moonlit Mandolin",'pluck','glass',62,'Major',116,'Voyager Shell Tide / 6/8','Hearth Shakers',
         'Fluttering strings / silver chimes / a rolling seed dance',
         dict(attack_ms=2,decay=.9,brightness=1.55,mallet=1.2),
         dict(reverb=.32,decay_seconds=4.3,delay=.30,feedback=.39,echo_pattern='cascade',
              chorus_mix=.38,chorus_hz=.72,tremolo_depth=.46,tremolo_hz=7.8,tremolo_stereo=.32,
              bloom=.38,reverse=.26,prism=.32,cathedral_mix=.30,lantern_mix=.42)),
        ("Mamalosa's Midnight Mellotron",'pad','reed',63,'Minor',76,'Moss Velvet / 3/4','Moss Brushwork',
         'Dreaming choir-pad / distant reed / slow velvet brushes',
         dict(attack_ms=260,decay=2.3,brightness=.9,mallet=.55),
         dict(reverb=.50,decay_seconds=7.6,delay=.24,feedback=.46,tone_hz=3400,echo_pattern='orbit',
              chorus_mix=.88,chorus_hz=.16,tremolo_depth=.18,tremolo_hz=.32,
              bloom=.85,reverse=.64,prism=.68,mist=.30,drift=.85,cathedral_mix=.86,cathedral_seconds=17,lantern_mix=.58)),
        ("Angler's Abyssal Accordion",'reed','pad',64,'Minor',90,'Unlit Procession / 5/4','Voyager Shells',
         'Breathing sea reeds / submerged pad / shells in five',
         dict(attack_ms=28,decay=1.9,brightness=1.55,mallet=.5),
         dict(reverb=.42,decay_seconds=6.,delay=.36,feedback=.57,tone_hz=3000,echo_pattern='dub',
              delay_right_ratio=1.5,delay_crossfeed=.75,chorus_mix=.62,chorus_hz=.33,
              tremolo_depth=.26,tremolo_hz=1.5,ring_mix=.08,ring_hz=82.41,
              bloom=.55,reverse=.46,prism=.28,cathedral_mix=.50,lantern_mix=.68)),
        ("Night Lens Neon Nursery",'glass','bass',71,'Minor',124,'Night Lens / 7/8','Night Lens Circuit',
         'Neon toy chimes / curious bass / crooked electric clockwork',
         dict(attack_ms=2,decay=.55,brightness=1.65,mallet=.8),
         dict(reverb=.20,decay_seconds=2.4,delay=.41,feedback=.52,echo_pattern='scatter',
              ring_mix=.48,ring_hz=493.88,chorus_mix=.30,chorus_hz=1.6,tremolo_depth=.56,tremolo_hz=6.2,
              tremolo_stereo=.85,bloom=.18,reverse=.72,prism=.75,cathedral_mix=.16,lantern_mix=.56)),
    )
    result=[]
    for i,(name,voice,partner,root,scale,bpm,rhythm,kit,mood,tone,fx) in enumerate(specs):
        key=root%12;drums=replace(patterns[rhythm],kit=kit,grow=True,level_db=-28 if i in (1,6) else -24)
        duet=replace(base.duet,key=key,scale=scale,meter=drums.meter,instrument=partner,
            register='Above' if root<60 else 'Below',density=.48 if i in (1,6) else .82,
            adventure=.58 if i in (3,8) else .28,output_db=-26,
            bass_db=-34 if root<60 else -30,seed=4400+i)
        # Keep the inherited Feather Touch compressor and listening gain. Reset
        # unrelated color pedals before applying each deliberately authored rack.
        treatment=dict(reverb=.30,delay=.2,delay_ms=60000/bpm*.75,feedback=.35,tone_hz=5000,
            stereo_spread=.8,delay_duck=.5,delay_right_ratio=1.,delay_crossfeed=.35,
            fuzz_mix=0.,fuzz_drive=.35,fuzz_level_db=-6,ring_mix=0.,tremolo_depth=0.,
            tremolo_hz=bpm/120,tremolo_stereo=.5,chorus_mix=.25,chorus_hz=.35,
            bloom=.25,drift=.45,mist=0.,reverse=.15,prism=.2,cathedral_mix=.2,
            cathedral_seconds=10,lantern_mix=.2,lantern_ms=min(1400,60000/bpm*1.5))
        treatment.update(fx)
        effects=replace(base.effects,**treatment)
        sequence=SequencePattern(tuple(Step(root if n==0 else None,82) for n in range(checked_meter(drums.meter).steps)),
                                 '1/16',.8,0,drums.meter)
        p=replace(base,name=name,instrument=factory(voice).changed(name=name,room=.12,output_db=-21,**tone),
            effects=effects,duet=duet,drums=drums,sequence=sequence,arp=replace(base.arp,bpm=bpm),
            generative=replace(base.generative,fx_influence=.30,arp_influence=.75,surprise=.16,seed=4400+i))
        tip=f'Play the bright keys in {KEYS[key]} {scale.lower()}. One note starts the band; your playing steers it. Continues until STOP.'
        result.append(PerformanceScene(name,mood,tip,p,preview_note=root))
    return tuple(result)
