# Pantheon pedalboard — MES 0.18.0

This pass gives the complete standalone instrument a shared Pantheon identity.
The stomp pedals remain, with engraved-style nameplates and the three-cut motif
from Drowned Horizon. Familiar musical labels stay plain: Attack, Ratio, BPM,
MIDI, Save Sound and Stop still say what they do.

## Find your controls

| Shortcut | Nameplate | What it does |
| --- | --- | --- |
| Sound | Hearth Workshop | Instrument shaping and voice-only presets |
| FX | Pantheon Pedalworks | Full effects chain and Save/Load FX |
| Drums | The Broken Choir | Pads, rhythm grid, Play Together and drum exports |
| Sequence | Voyager's Chart | Melodic piano roll and phrase library |
| Duet | Hearth Companion | Countermelody or chords and bass |
| Generative | Night Lens | Adaptive effects, prediction and learning |
| Generative, below Night Lens | Three-Cut Pulse | Arpeggiator controls |
| MIDI | Listening Gate | USB MIDI, audio output and connection settings |

The shortcut order now matches the board. The highlighted shortcut follows
scrolling. The piano, tempo and Stop remain fixed. The sequencer's note inspector
and timing controls use separate rows, and the audio report button has its own
row. The duplicate prediction switch has been removed: Night Lens has one
**Note prediction** control. Duet's linked prediction control remains available.
Every sound control remains on the scrolling front panel.

**Drowned Horizon** is the new name of the Deep Sea Space reverb pedal.
Moss Fuzz, Bram's Breakfast, Angler's Delay and Mamajuloosa's Pressure Cooker
retain their identities. Buttons, selection menus, Duet comparison controls and
scrollbars follow the chosen finish. Make Awesome, atmosphere scenes, factory
sounds, voice selectors, sequencer patterns and Duet examples use lore-linked
display names. Detailed old-to-new tables appear below.

## What stays compatible

This is a presentation pass. The approved original, synthesis, compressor,
effects, timing, automation mappings, learning, drums and musical patterns have
the same values and behavior. No save format changed. All 27 complete factory
pipeline payloads are identical to 0.17.0; their new library names are display
aliases. Factory instrument IDs and original names remain in JSON. Your own
saved names are preserved. The library hint identifies each original preset.

Save Sound keeps the complete setup; Save Instrument keeps one voice; Save FX
keeps the effects chain. Loading is silent. Play and Stop work as before.
This is the standalone UI; the separate VST3 preview was not changed.

The portable folder contains the private Python runtime. Keep app/ and runtime/
beside the EXE. The local copy carries the owner's existing preset files forward;
the ZIP contains no personal presets. The previous 0.17.0 folder and archive
remain available. Source recovery checkpoint:
`checkpoint/pre-pantheon-ui-0.18.0` at `de00ac4`.

## Lore and naming

Hearth is the home settlement; Voyager is the sea-going boat. Moss, Bram and Pip
inspire the companion voices. The Listening Gate, Fallen Chime and Night Lens
share the three-cut motif. The Unlit Crown and Broken Choir are places in
Drowned Horizon. Mamalosa is the unresolved dreaming intelligence in the lore.
These names are MES musical interpretations, not additions to game canon.
The established user names Angler's Delay, Mamajuloosa and Bloodclaatt remain.
`LORE-NAMES.md` documents their links; the portable copy is in `app/reference/`.

## Validation limits

Hidden Tk checks exercise navigation, themes, controls, factory recall and
nameplate bounds at two display scales. Headless checks compare preset payloads,
all seven instrument renders, all seven percussion samples, 27 processed FX
probes, 13 melodic patterns, six rhythms and three Duet examples with 0.17.0.
Results and the isolated portable test suite are in `VERIFICATION-0.18.0.json`.
No visible window was opened, audio played or MIDI/audio device accessed.
Visible GUI and hardware listening acceptance remain for the owner.

## Factory sound display names

| Previous name | Current display name |
| --- | --- |
| Approved Wood | Hearth / Approved Wood |
| Lantern Keys | Hearth Lantern Keys |
| Tidal Glass | Fallen Chime Glass |
| Moss Cathedral | Moss Cathedral |
| Fuzzwood Strings | PitGoat Fuzzwood |
| Root Circuit | PitGoat Root Circuit |
| Breathing Current | Voyager Current |
| Firefly Tremolo | Bram's Fireflies |
| Dub Undertow | Unlit Crown Dub |
| Mycelium Arp | Moss Mycelium Arp |
| Oracle Garden | Night Lens Oracle |
| Living Tide | Drowned Horizon Tide |
| Moss Motor | Moss Motor |
| Glass Constellation | Night Lens Glass |
| Moss Co-Pilot | Moss Co-Pilot |
| Afterglow Reply | Pip's Reply |
| Prism Flock | Broken Choir Prism |
| Root Conversation | Hearth Conversation |
| Feral Mycelium | Moss Gone Feral |
| Patient Ocean | Voyager at Rest |
| Listening Room | Listening Basin |
| Future Bloom | Mamalosa's Bloom |
| Wood and Lantern | Bram and Pip |
| Glass and Moss | Glass and Moss |
| Reed and Tide | Voyager Duet |
| Lantern Ensemble | Hearth Ensemble |
| Midnight Ensemble | Unlit Crown Ensemble |

## Sequencer display names

| Previous name | Current display name |
| --- | --- |
| Original coastal | Hearth Coastal |
| Lantern Waltz | Hearth Lantern Waltz |
| Moonlit Waltz | Night Lens Waltz |
| Moss Mazurka | Moss Mazurka |
| Glass Carousel | Fallen Chime Carousel |
| Harbor Jig | Voyager Jig |
| Tidal Lantern | Listening Basin Lantern |
| Root Pulse | PitGoat Pulse |
| Moss Shuffle | Moss Shuffle |
| Glass Spiral | Fallen Chime Spiral |
| Quiet Tide | Voyager Quiet Tide |
| Five Footsteps | Bram's Five Footsteps |
| Seven Fireflies | Night Lens Fireflies |

## Atmosphere scenes

| Previous name | Current display name |
| --- | --- |
| Moss Cathedral | Moss Cathedral |
| Abyssal Current | Unlit Crown Current |
| Night Air | Hearth at Night |
| Pale Orbit | Night Lens Orbit |

## FX recipes

| Previous name | Current display name |
| --- | --- |
| Fuzz forest | Moss Thicket |
| Stereo tremolo | Bram's Double Breakfast |
| Dub constellation | Night Lens Dub |

## Make Awesome takes

| Previous name | Current display name |
| --- | --- |
| Moss Bloom | Moss Bloom |
| Prism Pulse | Fallen Chime Pulse |
| Deep Drift | Drowned Horizon Drift |
| Orbit | Night Lens Orbit |
