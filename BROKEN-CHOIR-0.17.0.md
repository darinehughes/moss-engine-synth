# The Broken Choir — MES 0.17.0

MES now has a rhythm section on the same scrolling pedalboard as the melody,
Duet and effects. **The Broken Choir** is named after the scattered cays and
Fallen Chime in Pantheon's Drowned Horizon. Every new voice and rhythm has a
documented game connection; these are MES interpretations, not new game canon.

## Try it

1. Open **Drums**, choose **Bram's Table / 3/4**, then **Load rhythm**.
2. Press **Play drums**. Play your MIDI keyboard or screen keys over it.
3. To add the melodic sequencer, press **Play Together**. For a waltz, first
   load **Lantern Waltz / 3/4** in Sequence. Both restart on the same downbeat.
4. To add backing, enable Duet, choose **Follow: Sequencer** and **Chords & bass**,
   and set the key/scale to suit your melody. The drums keep time; Duet follows
   the melodic sequence. Drums do not train or trigger the predictor.
5. Press **Save Sound** to keep your drum grid, melodic sequence, voices, full FX,
   Duet, arp, generative settings and learned model together.

**STOP / Esc** clears all parts and tails and keeps MIDI available. Loading a
sound, changing a pattern or editing a step never starts playback by itself.
The keyboard and Stop remain fixed below the scrolling board.

## Seven pads, six rhythms

| Pad | Sound | Pantheon connection |
| --- | --- | --- |
| Bram's Stomp | Kick | Bram's household and everyday life |
| PitGoat Rattle | Snare | The game's PitGoats |
| Hearth Hands | Clap | The home settlement at Hearth |
| Pip's Patter | Closed hat | Pip, the companion connected to Bram |
| Voyager Spray | Open hat | The Voyager boat and its sea crossings |
| Unlit Crown | Low tom | The broken volcanic rim in Drowned Horizon |
| Fallen Chime | Bell | The device at the Broken Choir |

The rhythm shelf includes **Hearth Footfall (4/4)**, **Bram's Table (3/4)**,
**Broken Choir (6/8)**, **Voyager Wake (swung 4/4)**, **Unlit Crown (5/4)** and
**Night Lens (7/8)**. Each is one bar of sixteenth-note steps. BPM counts quarter
notes, including in 6/8. The rhythms are newly authored for MES.

Click a step to turn it on/off. Right-click cycles soft, normal, accent and off;
the number is MIDI velocity. Arrow keys select a cell, Space toggles it and Delete
erases it. Click a named pad to audition; **M** mutes its lane. Closed hats choke
open hats. Drum level and Swing shape the whole kit. Undo/Redo recover edits,
including meter changes that trim steps. Clear erases the grid.

While playing, rhythm edits take effect at the next drum bar. Level and mute
changes apply immediately. **Play Together** restarts both clocks, and changing
BPM in Together mode restarts the pair. Pressing Play Sequence while linked
also restarts both. Different meters or melodic divisions intentionally produce
overlapping cycles. Play drums starts/restarts only the drums; it does not stop
an already playing melody. Use Stop first when you want drums alone.

## Pressure Cooker included

Under **FX**, **Mamajuloosa's Pressure Cooker** adds stereo-linked compression
before Moss Fuzz, Bram's Breakfast tremolo and the spatial effects. Start with
**Hearth Simmer**, then try **Mamalosa's Dream** or the aggressive **Bloodclaatt
Comp**. Threshold and Ratio control the squeeze; Attack, Release, Knee, Makeup
and Mix refine it. The reduction readout follows the live stream, not an offline
preview. Save FX keeps the compressor too. Older files load it bypassed.

The compressor and spatial effects process the combined drum/melody/Duet bus.
There are no separate per-drum effects buses in this version. All seven drum
sounds are original oscillator/noise synthesis; no downloaded samples were used.

## Export, recall and recovery

- **Drums WAV** exports one drum bar plus tails. **Together WAV** exports one
  complete melodic pattern with the looping drums and selected sequencer Duet,
  through the current shared FX. These are offline renders, not recordings of
  live keyboard playing. WAV is stereo 48 kHz, PCM 24-bit, with complete sample
  frames and a conservative final peak guard.
- **Drums MIDI** exports one bar on percussion channel 10 with velocity, swing,
  tempo, meter and lane mutes. It uses standard percussion note numbers, so the
  destination drum instrument determines the sound; it does not embed MES audio
  or FX. The Fallen Chime maps to a ride-bell guide note.
- **Save Sound** format 11 includes drums. Formats 1–10 still load, with a default
  drum pattern ready but stopped. Older MES versions cannot open format 11 files.
  **Save Instrument** remains voice-only; **Save FX** remains effects-only.
- The previous 0.16.0 executable and ZIP remain available. The source checkpoint
  is `checkpoint/pre-broken-choir-0.17.0` at `99502f2`. The earlier compressor
  checkpoint is `checkpoint/pre-compressor-0.16.0` at `b025229`.

## Scope and validation

This is the standalone Windows application. It does not update the separate
native marimba-only VST3 preview. Full MES VST integration remains unfinished.
USB MIDI still plays the melodic instrument; drum hardware-pad mapping, live
recording, pattern chaining, a song arrangement timeline and per-lane voices/
effects are future work. Rhythm presets are deterministic; predictive musical
interaction remains in the existing arp, Duet and adaptive effects.

Automated checks cover sample-frame timing across block sizes and all meters,
bounded voices/commands, accents, mutes, hat choke, edit queues, Stop/resume,
shared starts/tempo changes, legacy and current save recall, exports, the real
withdrawn Tk layout and the isolated portable runtime. The Python engine still
allocates and uses short locks; this is not a hard real-time native DSP claim.
No visible window, device access or audio playback was used for this release.
Hardware/listening and visible GUI acceptance remain for the owner.

See `VERIFICATION-0.17.0.json` for measured results and `LORE-NAMES.md` for naming
sources. In the portable folder, naming sources are in `app/reference/`.
