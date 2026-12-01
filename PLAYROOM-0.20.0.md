# Hearth Playroom - MESI 0.20.0

New installations open in **Hearth Playroom**, a small stomp-box front panel for
making music before learning the full workshop. Your choice of Playroom or Full
workshop is remembered in `user_presets/interface.json`. Switching views keeps
your sound and current playback; it does not load a new preset.

## Your first minute

1. Press **Play a phrase** to hear the warm marimba. Nothing plays on launch.
2. Click the piano or the **C major / F major / A minor / G major** chord buttons.
   No MIDI controller is required. A chord button does not leave the piano in
   chord mode. Choose **Your instrument** to explore the seven voices.
3. Try **Make Awesome**, then play again to hear the effects. **Undo Awesome**
   restores the previous effects. The Instrument level slider controls the lead
   instrument; drums and the duet retain their separate levels in the workshop.
4. Press **Save my sound** to keep the complete setup: voice, effects, patterns,
   arp, duet and learned model. This saves settings, not an audio recording.

**STOP / Escape** remains available above the piano, even when you scroll.

## Make a groove or meet the companion

**Build a groove** prepares Hearth waltz, a C-major melody and matching 3/4 drum
pattern at 104 BPM. Press **Start groove** separately. Add your own piano or MIDI
notes while it loops. Open Full workshop > Sequence or Drums to edit it.

**Meet your duet** prepares the existing Hearth band example: high glass melody,
generated soft-key chords and low bass. Press **Hear the duet** to start it.
Then choose **Your turn: follow my playing**. That stops the demo and routes the
same companion to your MIDI or on-screen notes. Play white keys around C and
leave some gaps. **Play a phrase** also provides a melody without a controller.

Setup buttons change settings without playing. **Undo setup change** brings back
the complete sound from before the change. Restore points live for this session;
save sounds you want to keep permanently.

## Go deeper when ready

**Full workshop** opens the existing scrolling pedalboard with every editor.
Return with **Hearth Playroom** or Ctrl+0. Returning preserves your edited sound;
the Playroom calls it your current sound rather than silently loading a starter.
F1 still opens the detailed Hearth Paths guide in the workshop. Existing keyboard
shortcuts, text editors, themes and larger labels remain available.

The Playroom scrolls on shorter displays. Tab reveals focused controls. **No
sound? / Connect a keyboard** explains the first checks and links to Sound & MIDI
settings. It never changes device settings or plays a test tone by itself.

## Recovery and verification

The 0.19.0 build is retained. Source checkpoint:
`checkpoint/pre-playroom-0.20.0` at `29d4315`.

The original DSP, all factory sound payloads, pattern library and saved-sound
formats are unchanged. Silent tests cover setup/restore, chord and phrase routing,
duet handover, corrupted preferences and preserved custom work. Withdrawn Tk
checks cover both views, primary control bounds, navigation and standard/larger
labels. No visible GUI, hardware MIDI/audio or audio playback was used.

Hardware listening, other computers, and screen-reader acceptance remain
unverified. This is a standalone preview; the limited native VST3 preview is
unchanged. Licensing has not changed in this release.

See `VERIFICATION-0.20.0.json` and `WINDOWS-INSTALL.md`.
