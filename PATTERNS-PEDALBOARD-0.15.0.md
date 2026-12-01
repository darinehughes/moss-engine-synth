# MES 0.15.0 — one board, a family of pedals

Scroll down from the main pedal to every control. The buttons across the top
are shortcuts to positions on the same board. **Pedal** returns to the top;
**Edit** jumps to instrument detail. Keyboard, BPM, arp toggle and **STOP / Esc**
remain visible below. Scroll over a dial to adjust it, over the piano roll to
change its pitch view, and over the surrounding board to move down the page.

## Meet the pedals

| Pedal | What it does | Try this |
|---|---|---|
| **Moss Fuzz** | Saturation, tone and a separate output trim | **PitGoat Drive!** loads a stronger fuzz recipe with a -10 dB fuzz trim. |
| **Bram's Breakfast** | Tremolo: rhythmic changes in volume, with stereo phase | **Soft pulse** is gentle; **Breakfast chop** is deep and faster. |
| **Angler's Delay** | Stereo echoes, separate right timing, cross-feedback, ducking and echo patterns | Set time from BPM, choose an echo pattern, then raise Pattern mix. |
| **Deep Sea Space** | Reverb, Bloom wash, slow Drift, Mist and noise cut | Raise Depth, then add a little Bloom. |

Each pedal has two large knobs, detailed controls and an illuminated footswitch.
Its footswitch sets that pedal's wet amount to zero and recalls the previous
amount when engaged again. Other controls retain their settings. Space switches
reverb, Bloom, Drift and Mist together. Remembered bypass amounts last for the
current app session; saved sounds store the current audible amounts.

The rack's Bypass switch bypasses all effects. Engaging a pedal while the rack
is bypassed enables the rack, including any other pedals with nonzero amounts.
**Save FX** keeps the FX settings; **Save Sound** keeps the complete synth setup.
The new branding uses the existing DSP and saved parameter names. The three
main visual finishes remain available; each branded pedal keeps its own color.

## Pattern library

Choose a pattern in **Sequence**, click **Load pattern**, then **Play Sequence**.
Choosing or loading a pattern does not start playback. Loading replaces only the
phrase, step division, gate, swing and meter; voice, effects, BPM and Duet key
stay as set. **Undo** restores your previous phrase. Changes during playback
take effect at the next loop boundary.

| Pattern | Meter | Suggested character / key |
|---|---|---|
| Original coastal | 4/4 | Recoverable original; mixed C major/minor |
| Lantern Waltz | 3/4 | Lilting keys or marimba; C major |
| Moonlit Waltz | 3/4 | Spacious, longer notes; C minor |
| Moss Mazurka | 3/4 | Beat-two accents; D minor |
| Glass Carousel | 3/4 | Fast one-bar spiral; C major |
| Harbor Jig | 6/8 | Two groups of three; D Dorian |
| Tidal Lantern | 6/8 | Spacious keys or pad; C minor |
| Root Pulse | 4/4 | Syncopated bass; C minor |
| Moss Shuffle | 4/4 | Swung offbeats; C Dorian |
| Glass Spiral | 4/4 | A rising and falling run; C major |
| Quiet Tide | 4/4 | Sparse quarter notes; C minor |
| Five Footsteps | 5/4 | Five beats with 3 + 2 accents; C major |
| Seven Fireflies | 7/8 | Eighth-note groups of 2 + 2 + 3; A minor |

Grid lengths are 16 steps in 4/4, 12 in 3/4 or 6/8, 20 in 5/4, and 14 in 7/8.
At sixteenth-note division each grid holds one bar; at eighths it holds two,
and at quarters four. Strong grid lines mark bar boundaries; lighter lines
mark musical beats. Changing meter truncates or pads steps with rests; Undo
recovers truncated notes. BPM always means quarter notes per minute, including
6/8. Swing moves alternate step onsets and leaves loop length unchanged.

For a waltz backing, load **Lantern Waltz**, set Duet to **On**, **Follow:
Sequencer**, **Mode: Chords & bass**, **C / Major**, then Play Sequence. Use
**Partner only** to hear the added part. Bass pulses and chord cycles follow
the sequence meter. **My playing** continues to use four-beat bars.
The counter-melody mode keeps its existing phrase-driven timing.

Sequence WAV exports remain stereo, 48 kHz, with the selected Duet part.
Sequence MIDI exports the lead phrase, complete loop duration and time-signature
meta event. MIDI is an editable note guide; it does not recreate MES effects or
include Duet's generated notes. The standard meta-event encoding follows
[Mido's MIDI format reference](https://mido.readthedocs.io/en/1.3.0/meta_message_types.html).

## Recovery and validation limits

Checkpoint: `checkpoint/pre-pattern-meters-0.15.0` at `98fd8bf`. The 0.14 portable
release remains intact. The approved wooden marimba and all 27 factory sounds
remain recoverable. Twelve new phrases plus the original make 13 library entries.

New complete sounds use pipeline format **9**, with sequence format **2**.
Existing formats 1–8 still load; legacy sequences become 4/4. Older application
versions cannot read the new full-sound files. Instrument and FX-only formats
are unchanged. Keep a copy of older files if you need to return to 0.14.

This update is for the standalone MES application. It does not update the
separate limited VST preview. No Pantheon files or system audio settings were
changed. Validation uses bounded offline DSP tests and a withdrawn Tk window
with device APIs blocked. Visible scrolling, subjective listening, MIDI hardware
and Cakewalk integration have not been checked in this update.

Bundled-runtime verification: **418 tests, 416 passed, 2 skipped** (Windows
symbolic-link privilege checks), no failures. All 13 patterns rendered finite,
complete 48 kHz frames. New-meter Duet output was identical across different
block sizes. Three existing 4/4 Duet examples matched 0.14 sample for sample.
Hidden layout and control checks passed at two font scales. See
`VERIFICATION-0.15.0.json` for the recorded results.
