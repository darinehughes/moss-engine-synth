# Ambient worlds and living knobs — MESI 0.41.0

Four new complete sounds sit just after the three Song Gardens in the Play
preset browser. Selection is silent; play a key or choose **Hear preset**.

- **Moss Cathedral Afterglow:** warm keys, soft supporting pad and long reverb arches.
- **Angler's Lanterns:** wooden notes, answering glass and distant stereo echoes.
- **Unlit Crown Stillwater:** glass, submerged chords and a slowly growing minor garden.
- **Broken Choir Aurora:** keys, spectral strings, reverse trails and octave light.

The two gardens keep growing until STOP. The first two leave shorter replies.
Each sound includes compression, companion settings and its whole effects rack.
The previous sounds remain available, and Hearth Unfolding still opens the app.
The new spaces are also available independently under Atmosphere & companion.
Depth blends their wet layers; a Journey preserves echo timing while moving the
texture. Save my sound and Keep That retain the new pedal settings.

Two new stomp boxes appear at the bottom of Effects:

- **Moss Cathedral:** Dream mixes a warm, diffuse return; Length controls its
  nominal decay from 3 to 18 seconds. Higher frequencies decay sooner.
- **Angler's Lanterns:** Glow blends four distant echoes; Spacing spreads them
  across time. They duck under fresh playing and move gently across stereo.
  There is no feedback loop in this pedal.

Effect knobs now breathe and carry a slow traveling rim highlight while the
performance is active. Changing a setting briefly lights its rim. The pointer
always displays the actual setting: decoration does not automate the sound or
represent an audio meter. **Knob motion** at the top of Effects turns animation
off. Offscreen controls skip animation; updates reuse the existing UI timer and
canvas items. There is no animation work on the audio thread.

Sound snapshots use pipeline version 17 and FX files version 8. Previous
versions migrate with both new effects off. New snapshots require this version;
keep older app folders for recovery. The checkpoint before this work is
`checkpoint/pre-ambient-pedals-0.41.0`.

Offline WAV previews include extra ambient-tail time, bounded by the existing
30-second effected-preview limit and final fade. Live performance and captured takes
retain the actual output. Audio remains 48 kHz stereo with complete PCM frames
and the existing final level guard.

This is the standalone Windows build. The native VST3 preview is unchanged and
does not yet contain these new effects. Validation is device-free; no owner
desktop, MIDI/audio devices or speakers were used. A listening check on the
owner's setup remains outstanding.
