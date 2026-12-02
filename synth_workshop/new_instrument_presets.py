"""Twelve complete performances built around six genuinely different voices."""
from dataclasses import replace
from .song_garden_presets import song_garden_presets
from .performance_scenes import PerformanceScene
from .presets import factory
from .effects import FXSettings
from .compressor import RECIPES
from .drums import drum_patterns
from .sequencer import SequencePattern, Step
from .time_signatures import checked_meter


def new_instrument_presets():
    base = song_garden_presets()[0].pipeline
    rhythms = drum_patterns()
    # A close, tactile performance and a more transported one for every model.
    # Start from a clean rack: blanket shimmer would hide the new instruments.
    specs = (
        ("Bram's Velvet Voltage", 'tine','organ',60,'Dorian',92,'Voyager Wake / 4/4','Moss Brushwork',
         'Electric tines / soft drawbars / a brushed late-night groove', (4,1.3,1.1,1.2),
         dict(reverb=.22,delay=.14,chorus_mix=.26,tremolo_depth=.22,tremolo_hz=3.1)),
        ("Nella's Electric Lagoon", 'tine','choir',65,'Major',78,'Voyager Shell Tide / 6/8','Voyager Shells',
         'Bell-biting tines / vowel choir / tides of echo', (2,1.8,1.7,1.8),
         dict(reverb=.42,delay=.32,echo_pattern='orbit',chorus_mix=.48,lantern_mix=.55,cathedral_mix=.38)),
        ("Dr. Barely's Drawbar Supper", 'organ','tine',60,'Dorian',106,'Voyager Wake / 4/4',"Bram's Hand Drums",
         'Sustaining organ / electric-piano answers / a hand-drum pocket', (5,1,1.3,1.6),
         dict(reverb=.16,delay=.12,chorus_mix=.35,chorus_hz=1.6,willies_mix=.4,willies_hz=2.2)),
        ("Sable's Midnight Chapel", 'organ','bowed',53,'Minor',70,'Moss Velvet / 3/4','Moss Brushwork',
         'Low drawbars / bowed strings / a slowly turning chapel', (35,1.8,.7,.4),
         dict(reverb=.48,decay_seconds=7,delay=.16,cathedral_mix=.7,cathedral_seconds=15,willies_mix=.24)),
        ("The Choir Learns to Breathe", 'choir','tine',60,'Major',74,'Broken Choir / 6/8','Voyager Shells',
         'Open vowel voices / gentle tines / shell-percussion breathing room', (190,1.6,1.3,1.7),
         dict(reverb=.35,decay_seconds=5,delay=.15,chorus_mix=.12,cathedral_mix=.28)),
        ("Mamalosa's Dreaming Mouth", 'choir','pulse',63,'Minor',82,'Night Lens / 7/8','Night Lens Circuit',
         'Dark vowels / whispering pulse / a seven-step lucid dream', (420,2.2,1.5,.3),
         dict(reverb=.46,delay=.29,echo_pattern='orbit',reverse=.35,prism=.25,lantern_mix=.45,willies_mix=.5)),
        ("Voyager's Bow and Tide", 'bowed','organ',62,'Dorian',88,'Voyager Shell Tide / 6/8','Voyager Shells',
         'Rosiny bowed strings / organ beneath / rolling shells', (100,1.3,1.2,.8),
         dict(reverb=.28,delay=.16,chorus_mix=.15,willies_mix=.2)),
        ("Fen's Singing Rigging", 'bowed','choir',67,'Major pentatonic',76,'Moss Velvet / 3/4','Hearth Shakers',
         'Wide bowed ensemble / open choir / a weightless three-beat sail', (300,2,1.5,1.8),
         dict(reverb=.45,decay_seconds=6.8,delay=.24,cathedral_mix=.5,bloom=.4,lantern_mix=.32)),
        ("Utgrad's Golden Entrance", 'brass','organ',60,'Major',116,'Voyager Wake / 4/4',"Bram's Hand Drums",
         'Bright tongued brass / organ stabs / a confident hand-drum band', (24,.8,1.7,1.5),
         dict(reverb=.18,delay=.18,echo_pattern='dub',chorus_mix=.12)),
        ("Great Bloodclatt Brassworks", 'brass','pulse',55,'Minor',122,'Unlit Procession / 5/4','Night Lens Circuit',
         'Growling brass / pulse answers / crooked industrial funk', (12,1.2,1.8,2),
         dict(reverb=.22,delay=.26,fold_mix=.3,fold_drive=.26,crumb_mix=.18,crumb_bits=9,willies_mix=.45)),
        ("Night Lens Rubber Moon", 'pulse','tine',60,'Dorian',110,'Voyager Wake / 4/4','Night Lens Circuit',
         'Moving pulse lead / electric tines / elastic clockwork', (6,.7,1.5,1.4),
         dict(reverb=.18,delay=.26,echo_pattern='cascade',chorus_mix=.2,willies_mix=.3,willies_hz=.7)),
        ("Free Willies Signal Garden", 'pulse','bowed',65,'Major pentatonic',98,'Night Lens / 7/8','Hearth Shakers',
         'Hollow pulse ribbons / bowed strings / a wandering seven-beat garden', (55,2,1.1,.25),
         dict(reverb=.36,delay=.34,echo_pattern='scatter',reverse=.3,lantern_mix=.4,cathedral_mix=.22,willies_mix=.65)),
    )
    scenes = []
    for i,(name,voice,partner,root,scale,bpm,rhythm,kit,mood,tone,fx) in enumerate(specs):
        spacious = i in (1,3,4,5,7,11)
        drums = replace(rhythms[rhythm],kit=kit,grow=True,level_db=-27 if spacious else -24)
        duet = replace(base.duet,instrument=partner,key=root%12,scale=scale,meter=drums.meter,
                       density=.52 if spacious else .78,adventure=.35,output_db=-27,
                       bass_db=-31,seed=4700+i)
        treatment = dict(enabled=True,decay_seconds=3.4,tone_hz=6500,stereo_spread=.85,
                         delay_ms=60000/bpm*.75,feedback=.34,delay_duck=.6,
                         lantern_ms=min(1400,60000/bpm*1.5))
        treatment.update(RECIPES['Feather Touch'])
        treatment.update(fx)
        attack,decay,brightness,character = tone
        sequence = SequencePattern(tuple(Step(root if n==0 else None,84)
            for n in range(checked_meter(drums.meter).steps)),'1/16',.8,0,drums.meter)
        p = replace(base,name=name,instrument=factory(voice).changed(name=name,attack_ms=attack,
            decay=decay,brightness=brightness,mallet=character,room=.08,output_db=-20),
            effects=FXSettings(**treatment),duet=duet,drums=drums,sequence=sequence,
            arp=replace(base.arp,bpm=bpm),generative=replace(base.generative,
                fx_influence=.18,arp_influence=.7,surprise=.14,seed=4700+i))
        tip = ('Hold a bright key to hear the voice open. Play a phrase to steer the band; STOP lets it rest.'
               if voice!='tine' else 'Play gently for velvet, harder for bite. Your phrase steers the band; STOP lets it rest.')
        scenes.append(PerformanceScene(name,mood,tip,p,preview_note=root))
    return tuple(scenes)
