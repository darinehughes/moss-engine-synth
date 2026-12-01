# Hold the Lantern with your feet

MESI 0.30 finishes MIDI control of the Hearth Lantern. Keep both hands on your
instrument while an assignable button or pedal holds the atmosphere beneath it.
The existing on-screen controls work as before.

## Set it up once

1. Connect your MIDI controller as usual. On **Play**, choose a **Soundscape**
   and open **Journey / Hold...**.
2. Under **Use a MIDI pedal**, press **Learn pedal**. Press and release an
   assignable pedal or controller button. This first gesture only learns it.
3. Play a chord and let it bloom. When the Lantern is ready, press your pedal
   to capture that space. Play new notes above it while you hold the pedal down.
4. Release the pedal to fade out the bed. **Bed level** balances it; the existing
   **Let it go** button also works. **STOP / Escape** clears notes and atmosphere
   while keeping MIDI ready for your next idea.

Use a button/pedal that sends MIDI CC messages in momentary mode: a high value
on press and a low value on release. A latching control needs its next press to
send the release. The learned MIDI channel must match your controller and the
app's input-channel filter. The assignment is shown beneath the buttons.

Your ordinary sustain pedal (CC 64) continues sustaining notes and cannot be
assigned to the Lantern. MIDI reset/mode controls are also reserved. If the
chosen control already shapes a tone knob, MESI keeps that mapping and asks you
to choose another. It will also protect the Lantern from an accidental knob
assignment. **Cancel learn** leaves existing assignments intact. **Clear pedal**
removes only the Lantern assignment and clears its bed, leaving tone knobs set.

## Predictable performance controls

The pedal acts on the audio worker before the next rendered block, independently
of screen refresh. It never opens a sound device or starts notes. A press with
too little recent sound is ignored; release and press again after playing.
Duplicate press messages do not recapture. Learning a control never captures.

After STOP, release the pedal before pressing again. Loading a new sound,
bypassing effects or disconnecting also clears the bed. Repeated high messages
cannot silently restart a capture. Switching back to enabled effects needs a
fresh release and press. Fresh MIDI notes remain playable after STOP.

The bed is still a performance gesture: **KEEP THAT!** records it in the WAV;
**Save my sound** and MIDI note exports do not recreate the held audio. For
background, examples and song backups, see [Hearth Lantern](HEARTH-LANTERN-0.29.0.md).

## Saved assignments and updates

The pedal assignment saves automatically alongside the existing tone-knob
mappings in `user_presets/midi-mappings.json`. It is a local controller setup,
not part of a sound preset. Reopening MESI recalls the assignment without
capturing anything. Copy the entire `user_presets` folder when updating.

Old knob-only mapping files still load unchanged. Files with a Lantern pedal
use mapping format 2, which older releases cannot read. For rollback, keep your
previous release and data backup. Alternatively, **Clear pedal** in 0.30 writes
the remaining knob assignments back in format 1. Sound format 14 and FX format
6 are unchanged. No personal mappings are included in the public download.

## Verification and limits

Silent tests cover learn/cancel/conflicts, press/release ordering, repeat messages,
Stop and reset precedence, queue overflow, mapping persistence, bypass, no
autoplay, and callback ownership. Hidden widgets check the actual buttons and
status at two text sizes. Existing sound and arrangement features remain intact.

Actual listening, controller/MOTU latency, visible desktop, clean-machine and
Cakewalk acceptance remain deferred. This release is the Windows standalone;
the separate limited VST3 preview is unchanged. Python audio processing is not
a native hard-real-time guarantee. See the verification report for exact checks.

Recovery checkpoint: `checkpoint/pre-midi-lantern-0.30.0`. Code is MIT;
Pantheon artwork and branding keep their separate terms.
