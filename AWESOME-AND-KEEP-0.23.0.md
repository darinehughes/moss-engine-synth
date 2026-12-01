# Make a mess. Keep the magic. — MESI 0.23.0

**MAKE AWESOME** and **KEEP THAT!** now stay below the piano in both views.
Play a little, press Awesome, then keep a moment you like. Neither button starts
playback. The existing instruments, scenes and saved sounds remain compatible.

## Make Awesome

The four treatments now use the full effects board:

| Direction | What to listen for |
| --- | --- |
| Moss Bloom | Soft fuzz, blooming space and a slow stereo sway |
| Fallen Chime Pulse | Grainier attack, eighth-note tremolo, ducked asymmetric echoes |
| Drowned Horizon | Mist, drifting bloom and slow submerged pulses |
| Night Lens Orbit | Triplet tremolo, moving atmosphere and interlocking echoes |

Your recent register, density and velocity suggest the first direction. Press
Awesome again to cycle, or choose a named direction in Playroom. **Compare
original** switches back and forth; **Awesome mix** changes the strength of the
selected take; **Undo Awesome** restores the original effects and generative
controls exactly. Repeated presses use the same starting sound and do not keep
adding more effects. No instrument gain is raised and compressor makeup stays
at zero; this is not a perceptual loudness-matching system.

Adaptive and predictive FX follow the playing. Existing learned memory, Freeze,
instrument, companion role and patterns are preserved. Automatic note generation
is not enabled by this button; an already-enabled arp can use prediction.

Locks in Night Lens cover the full families: Space includes bloom/drift/mist;
Echo includes pulse/tremolo, timing and stereo; Tone includes drive/compression;
Feedback retains its separate lock. Overall mix is a manual wet-strength control.

## Keep that!

Press **KEEP THAT! / Ctrl+K** after the moment happens. No recording to arm.
Up to 60 seconds of recent live MES output are held in bounded RAM; no microphone
or other application's sound is recorded. After four seconds of near silence the
window freezes, so Stop or a pause does not erase the idea. Further playing moves
the window forward. Unsaved memory lasts only for this app session.

Each press saves a unique folder under **user_presets/takes/Keep-.../**:

- **performance.wav** — the heard stereo mix after effects, 48 kHz / 24-bit PCM,
  including complete sample frames and any effects/setting changes you made.
- **performance.mid** — separate tracks for your playing/arp, sequencer,
  companion, companion bass and drums. Notes, releases and sustain come from the
  actual scheduled performance, including notes held across the capture boundary.
- **sound.json** — complete instrument, FX, patterns, generative settings and
  learned memory at the moment you clicked. Load through **Load sound**.
- **performance.json** — sample-frame events and capture diagnostics.

Saving happens on a separate worker. You can keep playing; closing hides the window
and lets an accepted save finish before the app exits. A failed save retains the frozen take in RAM and the
button offers **Retry**. Failed partial folders end in `.saving`; successful
folders are renamed only after every file is written. No files are overwritten.

WAV is the exact performance reference. MIDI is an editable guide, includes even
audition-muted parts, and cannot reproduce MES effects, voice stealing or changing
settings. Route its tracks separately in your DAW; they carry separate MIDI port
metadata and preserve input channels (drums use channel 10). The fixed export
tempo preserves actual elapsed note timing, including performances where the live
tempo changed. The sound snapshot is not an automation-history replay.

Capture never waits for snapshotting on the audio producer. If capture loses a
block under contention, the WAV keeps time with silence and the report records
missing frames. Extreme event/callback rates can shorten the retained window;
event overflow is reported. Silent offline renders and the legacy WAV-preview
fallback are not recorded. Capture does not change audio devices or buffer sizes.

## Recovery and validation

The 0.22.0 build is retained; Git checkpoint `checkpoint/pre-awesome-capture-0.23.0`
marks the previous source. The approved wooden marimba remains unchanged.
Original factory settings, seven instrument renders, percussion, patterns and
default duet audio were compared against 0.22.0 and remain sample-exact.

Validation uses headless audio/MIDI/file tests and withdrawn Tk layout checks at
two text scales, with native devices forbidden. No visible desktop, speakers,
MOTU setup, live controller or Cakewalk session was used for acceptance. The
Python standalone remains a buffered prototype, not a hard realtime plugin.
The separate native marimba VST3 preview is unchanged; full MESI VST3 integration
remains unfinished. MIT code and separate Pantheon artwork/branding terms continue.
