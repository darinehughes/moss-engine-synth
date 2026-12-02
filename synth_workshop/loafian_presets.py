"""Complete musical interpretations of the Loafian Bible, including its color edition.

These are MESI performances, not additions to Pantheon canon. Original synthesis;
no voices, sampled music, or audio extracted from the illustrated manuscript.
"""
from dataclasses import replace
from .song_garden_presets import song_garden_presets
from .performance_scenes import PerformanceScene
from .presets import factory
from .drums import drum_patterns
from .sequencer import SequencePattern, Step
from .time_signatures import checked_meter


def loafian_presets():
    base = song_garden_presets()[0].pipeline
    rhythms = drum_patterns()
    # Name, lead/partner, register/harmony, tempo/rhythm, percussion, description,
    # lead envelope, and a deliberately authored pedal treatment.
    specs = (
        ("Fen's Last Knot", 'glass','key',62,'Minor',78,'Broken Choir / 6/8','Voyager Shells',
         'Blue sparks / falling glass / a shell tide', (5,1.7,.9,.6),
         dict(delay=.38,feedback=.57,echo_pattern='cascade',reverse=.65,prism=.72,
              cathedral_mix=.6,lantern_mix=.8,willies_mix=.7,willies_hz=.13)),
        ("Nella's Warm Seam", 'reed','pad',65,'Dorian',88,'Moss Velvet / 3/4','Moss Brushwork',
         'Warm reeds / submerged chords / a brushed waltz', (45,1.8,1.2,.6),
         dict(fold_mix=.3,fold_drive=.2,chorus_mix=.7,delay=.27,tone_hz=2800,
              bloom=.65,cathedral_mix=.55,willies_mix=.4,willies_hz=.09)),
        ('Choir Bell Cathedral', 'glass','pad',71,'Minor',72,'Night Lens / 7/8','Unlit Crown Ritual',
         'A luminous bell / seven slow openings / deep velvet', (65,2.4,.75,.4),
         dict(reverb=.53,decay_seconds=7.8,cathedral_mix=.92,cathedral_seconds=17,
              prism=.85,bloom=.85,reverse=.58,tremolo_depth=.36,tremolo_hz=.17,
              willies_mix=.85,willies_hz=.07,lantern_mix=.75)),
        ('Keeper of the Second Bell', 'pluck','bass',62,'Major',104,'Voyager Wake / 4/4','Night Lens Circuit',
         'Harbor signal / bright broken echoes / a confident shuffle', (2,.85,1.6,1.1),
         dict(delay=.4,delay_ms=288.46,echo_pattern='scatter',feedback=.5,crumb_mix=.5,crumb_bits=7,
              tremolo_depth=.25,tremolo_hz=3.47,willies_mix=.7,willies_hz=.43,prism=.45)),
        ('White Shell Lullaby', 'pad','glass',68,'Major pentatonic',68,'Moss Velvet / 3/4','Voyager Shells',
         'A tiny sea / drifting cloud chords / shells in three', (280,2.5,.65,.35),
         dict(cathedral_mix=.8,cathedral_seconds=15,chorus_mix=.85,bloom=.8,mist=.16,
              reverse=.6,prism=.6,lantern_mix=.8,willies_mix=.6,willies_hz=.055)),
        ("Dr. Robert Barely's Sacred Riddim", 'key','reed',60,'Dorian',106,'Voyager Wake / 4/4',"Bram's Hand Drums",
         'Dub keys / hand-drum conversation / a roaming groove', (8,.85,1.2,1.2),
         dict(reverb=.26,delay=.39,echo_pattern='dub',feedback=.56,delay_duck=.72,
              fold_mix=.28,fold_drive=.3,crumb_mix=.22,crumb_bits=9,willies_mix=.8,willies_hz=.44)),
        ('Seven Crumbs on the Table', 'marimba','pluck',64,'Minor',118,"Bram's Circle / 6/8",'Hearth Shakers',
         'Crunchy wood / tumbling crumbs / a seed dance', (2,.7,1.4,1.5),
         dict(crumb_mix=.82,crumb_bits=5.8,fold_mix=.2,fold_drive=.25,reverb=.26,
              delay=.34,echo_pattern='scatter',prism=.7,reverse=.42,willies_mix=.5,willies_hz=.98)),
        ('Free Willies After Dark', 'pluck','glass',67,'Dorian',112,'Night Lens / 7/8','Night Lens Circuit',
         'Restless strings / crooked clockwork / stereo fireflies', (3,.8,1.55,.9),
         dict(willies_mix=1.,willies_hz=1.4,crumb_mix=.4,crumb_bits=7.5,chorus_mix=.42,
              delay=.41,echo_pattern='orbit',reverse=.72,prism=.8,lantern_mix=.6)),
        ("Sable's Forty Winks", 'pad','reed',65,'Minor',66,'Moss Velvet / 3/4','Moss Brushwork',
         'Sleepy velvet / purring harmonics / an unhurried waltz', (380,2.5,.6,.3),
         dict(fold_mix=.16,fold_drive=.12,willies_mix=.65,willies_hz=.05,chorus_mix=.9,
              bloom=.8,cathedral_mix=.85,cathedral_seconds=18,delay=.18,reverse=.35)),
        ('Great Bloodclatt of Creation', 'bass','glass',49,'Minor',128,'Unlit Procession / 5/4','Night Lens Circuit',
         'Folded bass / fractured sparks / glorious five-beat disorder', (4,1.2,1.6,1.3),
         dict(fold_mix=.86,fold_drive=.85,crumb_mix=.58,crumb_bits=5,willies_mix=.8,willies_hz=2.13,
              reverb=.24,delay=.38,echo_pattern='scatter',reverse=.8,prism=.5,ring_mix=.14,ring_hz=69.3)),
        ('Mamajoolasha!', 'glass','key',72,'Major',112,'Night Lens / 7/8','Hearth Shakers',
         'Radiant chimes / a rising celebration / seven bright steps', (3,1.4,1.1,.7),
         dict(fold_mix=.35,fold_drive=.46,willies_mix=.75,willies_hz=.37,chorus_mix=.5,
              cathedral_mix=.7,prism=.9,reverse=.55,lantern_mix=.75,bloom=.7)),
        ('Onward and Utgrad', 'reed','pluck',69,'Major',120,'Voyager Shell Tide / 6/8',"Bram's Hand Drums",
         'Golden reeds / dancing strings / a rolling procession', (18,1.1,1.5,.8),
         dict(fold_mix=.42,fold_drive=.32,crumb_mix=.26,crumb_bits=8,willies_mix=.65,willies_hz=.5,
              delay=.34,echo_pattern='cascade',chorus_mix=.55,prism=.5,lantern_mix=.48)),
    )
    result = []
    for i,(name,voice,partner,root,scale,bpm,rhythm,kit,mood,tone,fx) in enumerate(specs):
        sleepy = i in (2,4,8)
        drums = replace(rhythms[rhythm],kit=kit,grow=True,level_db=-29 if sleepy else -24)
        duet = replace(base.duet,key=root%12,scale=scale,meter=drums.meter,instrument=partner,
                       register='Above' if root<60 else 'Below',density=.5 if sleepy else .86,
                       adventure=.52 if i in (7,9) else .32,output_db=-26,bass_db=-30,seed=4600+i)
        treatment = dict(reverb=.38,decay_seconds=5.6,delay=.26,delay_ms=60000/bpm*.75,
                         feedback=.4,tone_hz=4200,stereo_spread=.8,delay_duck=.55,
                         fuzz_mix=0.,ring_mix=0.,tremolo_depth=0.,chorus_mix=.35,
                         bloom=.4,drift=.4,mist=0.,reverse=.3,prism=.4,
                         cathedral_mix=.3,cathedral_seconds=12,lantern_mix=.35,
                         lantern_ms=min(1400,60000/bpm*1.5))
        treatment.update(fx)
        seq = SequencePattern(tuple(Step(root if j==0 else None,82)
                              for j in range(checked_meter(drums.meter).steps)),'1/16',.8,0,drums.meter)
        attack,decay,brightness,mallet = tone
        p = replace(base,name=name,instrument=factory(voice).changed(name=name,attack_ms=attack,
                    decay=decay,brightness=brightness,mallet=mallet,room=.1,output_db=-21),
                    effects=replace(base.effects,**treatment),duet=duet,drums=drums,sequence=seq,
                    arp=replace(base.arp,bpm=bpm),generative=replace(base.generative,fx_influence=.3,
                    arp_influence=.75,surprise=.2 if i in (7,9) else .14,seed=4600+i))
        result.append(PerformanceScene(name,mood,'Play a bright key. Your phrase steers the band; STOP lets it rest.',p,preview_note=root))
    return tuple(result)
