"""Pantheon display names and shared panel typography; no sound/state changes.

These are MES interpretations of documented lore, not additions to game canon.
Stored instrument IDs, factory pipelines and preset payloads retain their names.
"""

SECTIONS = {
    'Start': ('Hearth Paths', 'START HERE / PLAY, BUILD, IMPROVISE'),
    'Sound': ('Hearth Workshop', 'INSTRUMENT / SHAPE YOUR VOICE'),
    'Effects': ('Pantheon Pedalworks', 'FX / BUILD YOUR SIGNAL CHAIN'),
    'Drums': ('The Broken Choir', 'DRUM MACHINE / SEVEN VOICES, ONE PULSE'),
    'Sequencer': ("Voyager's Chart", 'SEQUENCER / DRAW YOUR PHRASE'),
    'Duet': ('Hearth Companion', 'DUET / AN IMPROVISING PARTNER'),
    'Generative': ('Night Lens', 'GENERATIVE / LEARN, RESPOND, PREDICT'),
    'MIDI': ('Listening Gate', 'MIDI & AUDIO / CONNECT YOUR PLAYING'),
    'Arp': ('Three-Cut Pulse', 'ARPEGGIATOR / GIVE HELD NOTES A RHYTHM'),
}

SOUND_NAMES = {
    'Approved Wood': 'Hearth / Approved Wood', 'Lantern Keys': 'Hearth Lantern Keys',
    'Tidal Glass': 'Fallen Chime Glass', 'Moss Cathedral': 'Moss Cathedral',
    'Fuzzwood Strings': 'PitGoat Fuzzwood', 'Root Circuit': 'PitGoat Root Circuit',
    'Breathing Current': 'Voyager Current', 'Firefly Tremolo': "Bram's Fireflies",
    'Dub Undertow': 'Unlit Crown Dub', 'Mycelium Arp': 'Moss Mycelium Arp',
    'Oracle Garden': 'Night Lens Oracle', 'Living Tide': 'Drowned Horizon Tide',
    'Moss Motor': 'Moss Motor', 'Glass Constellation': 'Night Lens Glass',
    'Moss Co-Pilot': 'Moss Co-Pilot', 'Afterglow Reply': "Pip's Reply",
    'Prism Flock': 'Broken Choir Prism', 'Root Conversation': 'Hearth Conversation',
    'Feral Mycelium': 'Moss Gone Feral', 'Patient Ocean': 'Voyager at Rest',
    'Listening Room': 'Listening Basin', 'Future Bloom': "Mamalosa's Bloom",
    'Wood and Lantern': 'Bram and Pip', 'Glass and Moss': 'Glass and Moss',
    'Reed and Tide': 'Voyager Duet', 'Lantern Ensemble': 'Hearth Ensemble',
    'Midnight Ensemble': 'Unlit Crown Ensemble',
}
PATTERN_NAMES = {
    'Original coastal': 'Hearth Coastal', 'Lantern Waltz': 'Hearth Lantern Waltz',
    'Moonlit Waltz': 'Night Lens Waltz', 'Moss Mazurka': 'Moss Mazurka',
    'Glass Carousel': 'Fallen Chime Carousel', 'Harbor Jig': 'Voyager Jig',
    'Tidal Lantern': 'Listening Basin Lantern', 'Root Pulse': 'PitGoat Pulse',
    'Moss Shuffle': 'Moss Shuffle', 'Glass Spiral': 'Fallen Chime Spiral',
    'Quiet Tide': 'Voyager Quiet Tide', 'Five Footsteps': "Bram's Five Footsteps",
    'Seven Fireflies': 'Night Lens Fireflies',
}
SCENE_NAMES = {'Moss Cathedral':'Moss Cathedral', 'Abyssal Current':'Unlit Crown Current',
               'Night Air':'Hearth at Night', 'Pale Orbit':'Night Lens Orbit'}
FX_NAMES = {'Fuzz forest':'Moss Thicket', 'Stereo tremolo':"Bram's Double Breakfast",
            'Dub constellation':'Night Lens Dub'}
AWESOME_NAMES = {'Moss Bloom':'Moss Bloom', 'Prism Pulse':'Fallen Chime Pulse',
                 'Deep Drift':'Drowned Horizon Drift', 'Orbit':'Night Lens Orbit'}


def awesome_caption(text):
    for original, display in AWESOME_NAMES.items():
        if text.startswith(original + ':'):
            return display + text[len(original):]
    return text


def panel_heading(parent, section):
    """A shared engraved nameplate with the lore's three-cut motif."""
    from tkinter import ttk
    title, purpose = SECTIONS[section]
    plate = ttk.Frame(parent, style='Rack.TFrame', padding=(12, 8, 12, 10))
    plate.columnconfigure(1, weight=1)
    ttk.Label(plate, text='///', style='Rune.TLabel').grid(row=0, column=0, rowspan=2, padx=(0, 12))
    ttk.Label(plate, text=title, style='LoreTitle.TLabel').grid(row=0, column=1, sticky='w')
    ttk.Label(plate, text=purpose, style='LoreRole.TLabel').grid(row=1, column=1, sticky='w', pady=(3, 0))
    return plate
