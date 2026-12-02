"""Four complete ambient performances, all silent until the musician plays."""
from dataclasses import replace
from .song_garden_presets import song_garden_presets
from .performance_scenes import PerformanceScene
from .soundscapes import AMBIENT_SCENES, AMBIENT_TIPS, SPACE_FIELDS


def ambient_presets():
    gardens=song_garden_presets()
    specs=(
        ('Moss Cathedral Afterglow',0,'Warm keys / cathedral pad / lingering warmth','pad','Support me',72,.40,.22),
        ("Angler's Lanterns",1,'Wood / answering glass / distant dancing lights','glass','Answer me',90,.35,.28),
        ('Unlit Crown Stillwater',2,'Glass / submerged chords / a deep-sea garden','pad','Grow a song',68,.50,.32),
        ('Broken Choir Aurora',0,'Keys / spectral strings / a gathering aurora','pluck','Grow a song',80,.55,.48),
    )
    result=[]
    for index,(name,base,mood,partner,behavior,bpm,density,adventure) in enumerate(specs):
        p=gardens[base].pipeline
        space=AMBIENT_SCENES[name]
        fx=replace(p.effects,**{field:getattr(space,field) for field in SPACE_FIELDS},
                   chorus_mix=.48,chorus_hz=.18,tremolo_depth=.08,ring_mix=0.,fuzz_mix=.08)
        duet=replace(p.duet,instrument=partner,behavior=behavior,density=density,
            adventure=adventure,output_db=-26,bass_db=-32,
            continuation='Until Stop' if behavior=='Grow a song' else '1 bar',seed=4100+index)
        pipeline=replace(p,name=name,effects=fx,duet=duet,
            instrument=p.instrument.changed(name=name,attack_ms=16,brightness=.64,decay=1.65),
            arp=replace(p.arp,bpm=bpm),drums=replace(p.drums,kit='Voyager Shells' if index in (1,2) else 'Hearth Shakers',grow=behavior=='Grow a song',level_db=-26),
            generative=replace(p.generative,fx_influence=.38,surprise=.12,seed=4100+index))
        tip=AMBIENT_TIPS[name]+' Play in C '+duet.scale.lower()+'.'
        if behavior=='Grow a song':tip+=' The band grows until STOP.'
        result.append(PerformanceScene(name,mood,tip,pipeline))
    return tuple(result)
