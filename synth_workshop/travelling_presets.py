"""Ten complete, editable performances for the travelling players."""
from dataclasses import replace
from .jam_circles import jam_circle_presets
from .performance_scenes import PerformanceScene
from .presets import factory
from .band_mix import BandSettings

# Title, lead, partner, backing style, tempo, attack/decay/tone/touch/gain,
# pedal edits, description and a gesture to try. Each starts with a fresh model.
_SCORES = (
    ("Nella's Courtyard Strings", 'nylon', 'tine', 'Bossa circle', 104,
     (2.4,1.12,1.18,.78,-20),
     dict(reverb=.21,delay=.11,chorus_mix=.1,tone_hz=7800),
     "Nylon guitar / electric keys / soft bossa",
     "Roll a chord from low to high. Leave a beat for the keys."),
    ("PitGoat's Copper Wire", 'electric', 'organ', 'Afrobeat circle', 110,
     (2.8,.88,1.23,1.16,-20),
     dict(fuzz_mix=.23,fuzz_drive=.42,delay=.12,tremolo_depth=.18,tremolo_hz=3.67),
     "Electric guitar / organ stabs / hand drums",
     "Repeat a clipped riff and lean into the last note."),
    ("Voyager's Singing Bridge", 'sitar', 'pizz', 'Desert blues', 119,
     (2,1.42,1.3,1.28,-20),
     dict(delay_ms=504,delay=.24,lantern_ms=1008,fuzz_mix=0,drift=.075),
     "Sitar / plucked strings / rolling shakers",
     "Strike a low note and bend the next one up. Let the sympathetic strings ring."),
    ("Angler's Steel Lagoon", 'handpan', 'harp', 'Six-eight circle', 102,
     (4,1.45,1.25,.92,-21),
     dict(delay=.22,delay_ms=441,decay_seconds=4.3,reverb=.38,cathedral_mix=.22),
     "Handpan / harp ripples / two rolling pulses",
     "Alternate low and high notes in groups of three."),
    ("Kali's Thumb Orchestra", 'kalimba', 'nylon', 'Seven-step dance', 114,
     (1.7,1.32,1.12,1.23,-20),
     dict(delay=.18,delay_ms=263,delay_right_ratio=1.5,echo_pattern='cascade',willies_mix=.18),
     "Kalimba / nylon guitar / 7/8 in groups of two, two and three",
     "Try the same note twice, a higher note twice, then three notes down."),
    ("Bram's Last Table", 'sax', 'tine', 'Jazz waltz', 93,
     (24,1.1,1.08,.9,-20),
     dict(chorus_mix=.05,delay=.075,delay_ms=110,reverb=.2,decay_seconds=1.3),
     "Alto sax / electric tines / a brushed jazz waltz",
     "Play a rising three-note phrase. Hold the top note until the vibrato opens."),
    ("Fen's Wind Through Reeds", 'flute', 'pizz', 'Seven-step dance', 132,
     (22,1.25,1.18,1.15,-20),
     dict(reverb=.32,delay=.18,delay_ms=227,lantern_mix=.19,lantern_ms=909),
     "Bamboo flute / pizzicato strings / skipping dance rhythm",
     "Hold a bright note above the short string answers, then answer them."),
    ("Moss on the Back Porch", 'harmonica', 'electric', 'Dub yard', 76,
     (12,1.2,.94,1.14,-20),
     dict(delay=.29,delay_ms=592,feedback=.42,fuzz_mix=.12,chorus_mix=.16),
     "Mouth harp / electric guitar / a deep one-drop groove",
     "Bend the end of a phrase down. Let the dark echo reply."),
    ("Sable's Harp of Stars", 'harp', 'choir', 'Jazz waltz', 78,
     (1.7,1.64,1.3,1.16,-17),
     dict(delay=.22,delay_ms=577,reverb=.39,decay_seconds=5.5,feedback=.31,
          chorus_mix=.11,cathedral_mix=.24,stereo_spread=.78,echo_pattern='orbit'),
     "Concert harp / vowel choir / a slow, spacious waltz",
     "Let an arpeggio climb above the choir. Give each string time to bloom."),
    ("Pip's Pocket Orchestra", 'pizz', 'tine', 'House circle', 118,
     (1.5,1.05,1.36,1.05,-16),
     dict(delay=.18,delay_ms=381,reverb=.18,chorus_mix=.13,reverse=.08,prism=0),
     "Pizzicato cellos and violin / electric keys / a four-on-the-floor kick",
     "Bounce between two octaves, then move the same shape up a step."),
)


def travelling_presets():
    bands = {s.pipeline.duet.behavior:s for s in jam_circle_presets()}
    scenes = []
    for i,(name,lead,partner,role,bpm,tone,fx,mood,tip) in enumerate(_SCORES):
        scene = bands[role]
        base = scene.pipeline
        attack,decay,brightness,character,level = tone
        instrument = factory(lead).changed(name=name,attack_ms=attack,decay=decay,
            brightness=brightness,mallet=character,output_db=level,room=.055)
        duet = replace(base.duet,instrument=partner,seed=6010+i,adventure=.38,
                       output_db=-23 if partner in ('harp','pizz','choir') else -27)
        pipeline = replace(base,name=name,instrument=instrument,duet=duet,band=BandSettings(follow_tempo=True),
            effects=replace(base.effects,**fx),arp=replace(base.arp,bpm=bpm),
            generative=replace(base.generative,seed=6010+i),
            model={'version':2,'notes_seen':0,'counts':[],'motifs':[],'context':None})
        scenes.append(PerformanceScene(name,mood,tip,pipeline,preview_note=scene.preview_note))
    return tuple(scenes)
