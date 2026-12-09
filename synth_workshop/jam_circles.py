"""Original genre-inspired circles using MESI's synths and percussion.

These are musical interpretations, not sampled ensembles or traditional-instrument
emulations. Each owns its rhythm, band role and dry/effected balance.
"""
from dataclasses import replace
from .drums import DrumPattern
from .time_signatures import checked_meter
from .jam_spaces import JAM_SPACES

# name, role, lead, companion, root, scale, BPM, meter, kit, lead articulation,
# description, authored drum accents (sixteenth-note positions -> velocity).
SPECS = (
    ("Bram's Blue Hour",'Jazz waltz','tine','key',60,'Major',114,'3/4','Moss Brushwork',
     (4,1.2,.85,.8),'Jazz waltz / electric tines, seventh chords and brushes',
     {0:{0:72,8:46},1:{4:58,10:42},3:{0:62,4:72,6:43,8:65,10:48},4:{0:45},2:{7:36}}),
    ("Angler's Dub Yard",'Dub yard','organ','pluck',60,'Minor',72,'4/4','Broken Choir',
     (6,.8,.8,.8),'Dub-inspired / clipped organ, deep bass and echo gaps',
     {0:{8:106},1:{8:82},3:{0:48,2:68,4:48,6:70,8:52,10:72,12:46,14:66},4:{14:42},5:{15:36}}),
    ("Nella's Bossa Veranda",'Bossa circle','pluck','tine',65,'Major',116,'4/4','Moss Brushwork',
     (3,.9,.78,.75),'Bossa-inspired / plucked strings, soft keys and syncopation',
     {0:{0:72,6:52,8:68,14:50},1:{0:64,6:74,12:68},3:{0:38,2:48,4:38,6:48,8:38,10:50,12:38,14:46},2:{7:35,15:38}}),
    ("Kali's Interlocking Hearth",'Afrobeat circle','brass','pluck',62,'Dorian',108,'4/4',"Bram's Hand Drums",
     (12,.75,1.4,1.3),'Afrobeat-inspired / brass calls, clipped strings and interlocking hands',
     {0:{0:96,6:78,10:86},1:{4:72,12:82},3:{i:(48 if i%2 else 65) for i in range(16)},
      5:{2:58,7:72,11:60,14:70},6:{0:70,3:58,6:65,8:72,11:58,14:66},2:{15:40}}),
    ("Pip's Six-Eight Circle",'Six-eight circle','marimba','reed',60,'Major pentatonic',132,'6/8',"Bram's Hand Drums",
     (2,.85,1.05,1.2),'Rolling 6/8 / wooden melody, hand drums and interlocking clicks',
     {0:{0:96,6:90},1:{4:62,10:70},3:{0:55,2:45,4:57,6:52,8:48,10:60},
      5:{3:65,5:48,9:70,11:50},6:{0:75,2:56,3:66,5:58,6:75,8:60,10:68},2:{11:42}}),
    ("Fen's Seven-Step Feast",'Seven-step dance','reed','pluck',62,'Minor',126,'7/8','Unlit Crown Ritual',
     (10,.8,1.35,1.1),'Balkan-inspired 7/8 / reed lead and a 2 + 2 + 3 dance',
     {0:{0:100,4:88,8:96},1:{2:65,6:72,10:66,12:76},3:{i:48 for i in range(0,14,2)},5:{11:52},6:{0:45}}),
    ("Voyager's Dune Lantern",'Desert blues','pluck','reed',64,'Minor pentatonic',144,'6/8','Hearth Shakers',
     (2,1.1,1.15,1.5),'Desert-blues-inspired / repeating strings, low reed and rolling shakers',
     {0:{0:90,6:80},1:{3:65,9:70},3:{0:62,2:46,4:58,6:64,8:47,10:60},5:{5:50,11:56},6:{4:45,10:50}}),
    ("Free Willies Afterhours",'House circle','pulse','tine',60,'Dorian',120,'4/4','Night Lens Circuit',
     (5,.7,1.3,.7),'House / four-on-the-floor, offbeat chords and orbital echoes',
     {0:{0:103,4:103,8:103,12:103},1:{4:68,12:75},2:{4:60,12:66},
      3:{i:40 for i in range(0,16,2)},4:{2:72,6:72,10:72,14:72},6:{15:40}}),
)


def jam_patterns():
    result={}
    for name,role,lead,partner,root,scale,bpm,meter,kit,tone,description,hits in SPECS:
        tracks=[[0]*checked_meter(meter).steps for _ in range(7)]
        for lane,notes in hits.items():
            for position,velocity in notes.items():tracks[lane][position]=velocity
        result[name]=DrumPattern(tuple(tuple(row) for row in tracks),meter,0.,-23.,kit=kit)
    return result


def jam_circle_presets():
    from .song_garden_presets import song_garden_presets
    from .performance_scenes import PerformanceScene
    from .presets import factory
    from .compressor import RECIPES
    from .sequencer import SequencePattern,Step
    base=song_garden_presets()[0].pipeline
    patterns=jam_patterns();result=[]
    for i,(name,role,lead,partner,root,scale,bpm,meter,kit,tone,description,hits) in enumerate(SPECS):
        fx=replace(JAM_SPACES[name],**RECIPES['Feather Touch'])
        if role=='Jazz waltz':fx=replace(fx,chorus_mix=.14,chorus_hz=.3)
        if role=='Dub yard':fx=replace(fx,fuzz_mix=.1,fuzz_drive=.3)
        if role=='Desert blues':fx=replace(fx,fuzz_mix=.22,fuzz_drive=.45)
        if role=='House circle':fx=replace(fx,chorus_mix=.28,willies_mix=.18,willies_hz=.25)
        duet=replace(base.duet,behavior=role,instrument=partner,key=root%12,scale=scale,
            meter=meter,density=.72,adventure=.25,output_db=-25,bass_db=-26,seed=5200+i)
        attack,decay,brightness,character=tone
        instrument=factory(lead).changed(name=name,attack_ms=attack,decay=decay,
            brightness=brightness,mallet=character,room=.04,output_db=-20)
        sequence=SequencePattern(tuple(Step(root if n==0 else None,88)
            for n in range(checked_meter(meter).steps)),'1/16',.7,0,meter)
        p=replace(base,name=name,instrument=instrument,effects=fx,duet=duet,
            model={'version':2,'notes_seen':0,'counts':[],'motifs':[],'context':None},
            drums=replace(patterns[name],grow=True),sequence=sequence,arp=replace(base.arp,bpm=bpm),
            generative=replace(base.generative,adaptive=False,predictive=True,predictive_fx=False,
                fx_influence=.2,arp_influence=.72,surprise=.12,seed=5200+i))
        result.append(PerformanceScene(name,description,
            'Play one bright key to join. Your melody steers the band; leave gaps for replies. STOP fades the circle.',
            p,preview_note=root))
    return tuple(result)
