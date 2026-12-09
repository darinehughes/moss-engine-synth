# Step into a different jam

In **Basic**, change the preset collection from **All presets** to **Jam Circles**.
Choose a circle and play a bright key. The band enters from your playing; browsing
is silent. Leave gaps for replies, repeat a phrase to steer it, or use **Take the
lead** for a two-bar handoff. **STOP** fades the jam; Esc clears it immediately.

| Preset | Musical direction | What changes |
|---|---|---|
| Bram's Blue Hour | Jazz waltz | 3/4, electric tines, seventh chords, alternating bass and brushes; close room |
| Angler's Dub Yard | Dub-inspired | Organ lead, clipped offbeat string chords, one-drop drums, deep bass and dark echoes |
| Nella's Bossa Veranda | Bossa-inspired | Plucked lead, syncopated electric-key chords, root/fifth bass, light rim percussion |
| Kali's Interlocking Hearth | Afrobeat-inspired | Brass calls, clipped string comping, a syncopated bass ostinato, interlocking hand percussion |
| Pip's Six-Eight Circle | Rolling 6/8 percussion | Wooden melody, low reed chords, a two-pulse bass foundation and interlocking clicks |
| Fen's Seven-Step Feast | Balkan-inspired dance | Reed lead, clipped string answers and 7/8 grouped 2 + 2 + 3 |
| Voyager's Dune Lantern | Desert-blues-inspired | Repeating plucked lead, low reed, a rolling 6/8 groove, warm drive and lantern echoes |
| Free Willies Afterhours | House | Pulse lead, offbeat electric-key chords, four-on-the-floor kick and ducked orbital echoes |

The loaded genre is described beneath the preset chooser. Every circle is editable:
**Moss & Muse** controls activity and adventure. **Choose role & instrument** opens
the companion editor, where the musical role selects the circle's playing style.
The eight new drum patterns are also available in the drum editor. **Save my sound**
stores the complete setup; **Keep that!** captures what you actually played together.

There are also eight matching choices in **Soundscapes** and its Journey destination
list. Those change the space around the current sound only; they deliberately keep
the instrument, band, compressor, drive and other pedals as set. Use the **Jam Circles
preset collection** to change the whole ensemble.

## Musical differences

Each circle has authored chord attacks, chord lengths, bass attacks and bass motion,
plus its own tempo, meter, lead/companion pairing, drum accents and FX treatment.
Jazz and bossa circles use diatonic seventh color; vamp-based circles lean on a
home harmony until your notes steer them. Defining drum lanes stay present through
quieter sections while secondary percussion opens in Bloom. Generic kick pickups
are suppressed for these roles so dub does not become a house beat as you play harder.

Prediction starts with an empty learned model and learns your playing. Note
prediction is on; automatic FX prediction is initially off to preserve each room's
character. You can engage React, Anticipate or GET MESI whenever you want to travel.

These are original, genre-inspired synth arrangements, not sampled bands or claims
of authentic traditional-instrument performance. They use the current equal-tempered
scale system, an eighth-note companion clock and single-bar drum grids. This first
set does not cover every musical culture, microtonal tuning, multi-bar clave systems
or a true triplet-swing engine. The jazz entry is a jazz waltz, not a swing emulation.

## Design references

Rhythmic distinctions were informed by educational sources; no recordings, melodies,
transcriptions or samples were copied into MESI:

* [Cambridge's Afrobeat teaching guide](https://www.cambridgeinternational.org/Images/596913-2022-teachers-guide-to-set-works-and-the-world-focus.pdf): interlocking instrumental layers.
* [Yamaha: Exploring Latin Rhythms](https://hub.yamaha.com/keyboards/k-how-to/exploring-latin-rhythms/): syncopated comping and bass relationships.
* [Ableton: Designing Dub Chords](https://www.ableton.com/en/blog/designing-dub-chords-in-ableton-live-with-el-chooppizza-hotline/): short chords, modulation and spacious echoes.
* [Berklee Online: Complex Meters](https://www.youtube.com/watch?v=-LWHomi16rs): grouping longer meters into twos and threes.

## Compatibility and recovery

All 72 previous presets remain. The opening sound remains Hearth Unfolding. Total:
80 complete presets, 21 drum patterns and 20 soundscapes. The state format is still
18: the new roles use the existing saved behavior field. Older MESI versions cannot
load a sound containing these new role names; keep 0.52.0 for those sounds. Existing
roles, state data and the native VST3 are unchanged. The new circles are a standalone
feature; native VST3 integration remains separate work.

The source checkpoint is `checkpoint/pre-jam-circles-0.52.0`; previous portable
folders remain intact. User sounds and moments are copied forward after clean
package verification. Tests and renders run without opening audio/MIDI devices or
activating the owner's desktop. Real MIDI playing and subjective listening still
need the owner's check.
