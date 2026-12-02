# MIDI key lights â€” 0.45.1

Incoming playable MIDI notes now light up cyan with a white outline. Gold remains
the selected preview note. Chords light each visible key; releasing one MIDI
channel leaves another channel's held key lit. Quick taps remain visible for
140 ms even when note-on and note-off arrive between UI polls.

The one-octave piano follows the most recently received note when it falls outside
the displayed range, covering the engine's MIDI 36â€“96 range. This changes only the
display, not the preset, preview root, sequencer or musical pitch. Very wide chords
can extend outside the displayed octave. Lights indicate physical key presses;
sustain tails and generated accompaniment do not hold them on. Basic's safe keys
remain gray and silent outside the scale.

Stop, disconnect, panic and MIDI All Notes Off clear the appropriate highlights.
Visual timing lives on the UI thread and uses the existing 50 ms poll; there are
no per-note timers or drawing calls on the audio thread. The existing bounded notification queue now retains both press and release
edges, and includes a channel-clear notification. DSP is unchanged.

Verified using synthetic MIDI messages, headless tests and the packaged Tk UI on
a private, never-activated Windows desktop. No real audio or MIDI devices were
opened; physical-controller/listening checks remain unperformed. This is a
standalone update; native VST3 is unchanged. See VERIFICATION-0.45.1.json.

Recovery: checkpoint/pre-midi-key-lights-0.45.1. Previous portable builds are kept;
local saved sounds and moments are copied forward. No public ZIP is published.
