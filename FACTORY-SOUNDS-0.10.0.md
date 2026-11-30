# MES 0.10.0 - Factory sound library

Choose a **Factory:** entry from **Sound Library** on the pedal. A short description
and playing tip appear below the pedal switches. Loading restores the complete
voice, effects, tempo, arp, prediction settings and sequence, clearing previous
notes and tails. It never presses Play or starts a sequence for you.

| Sound | What to explore | Try this |
| --- | --- | --- |
| Approved Wood | Original wooden marimba, dry room taps, fixed -3 dB trim | Play single notes; this preserves the approved factory instrument exactly. |
| Lantern Keys | Soft keys, short room, dotted echoes | Play slow chords with space between them. |
| Tidal Glass | Glass tones and wide stereo echoes | Play a short high melody. |
| Moss Cathedral | Slow pad, deep reverb, Bloom, Drift and Mist | Hold a low chord for several seconds. |
| Fuzzwood Strings | Plucked strings, warm fuzz and short echoes | Play a riff and vary velocity. |
| Root Circuit | Dark fuzz bass | Try C2-C3 on your MIDI keyboard. |
| Breathing Current | Reed, Mist and orbiting echoes | Hold a melody note, release and let the tail finish. |
| Firefly Tremolo | Stereo tremolo on soft keys | Hold a chord to hear the pulse move between channels. |
| Dub Undertow | Dark stereo delay, crossfeed and ducking | Play a busy phrase, then pause for the echoes. |
| Mycelium Arp | Two-octave up/down arp and cascading delay | Hold a MIDI chord, or choose Major chord and press Play. |
| Oracle Garden | Predictive arp, adaptive and predictive FX | Hold a chord; play new phrases to steer the model. |
| Living Tide | Performance-sensitive adaptive and predictive FX, no arp | Repeat a phrase, then change pace or velocity; watch Generative. |
| Moss Motor | Swung bass sequencer with light fuzz | Open Sequence and press Play Sequence; play MIDI alongside it. |
| Glass Constellation | Spacious glass sequence, orbit echoes and atmosphere | Open Sequence and press Play Sequence; edit a step while it loops. |

**STOP / Esc** clears notes, sequence and effects tails while keeping MIDI ready.
Arp presets have latch off. Their generated notes are constrained to the notes
you hold and the chosen octave range. Sequence presets have arp off.

**Save sound** saves your edited complete setup and adds a **Saved:** entry.
Factory entries remain available, even if you give your saved copy the same name.
Instrument-only saving still saves just the base voice. Recall replaces the
current learned model, so save your current sound first if you want to keep it.

All factory voices, patterns and parameter choices are original MES definitions.
Oracle Garden's initial interval/rhythm statistics are hand-authored demo data,
not the owner's performances or a recording. It continues to learn from new
human notes; generated arp/sequence notes do not train the model. Living Tide
starts with an empty learner and responds as you play. No cloud service, samples,
downloads or new dependency is needed. Existing visual themes stay independent.

Factory definitions live in `synth_workshop/factory_sounds.py` and use the existing
version 5 complete-sound format. There is no DSP or persistence-format change.
Recovery checkpoint: `checkpoint/pre-factory-sounds-0.10.0`. Version 0.9.0 remains
available. This update is for the standalone application; the VST preview is
unchanged.

Validation includes all-factory recall without audio/device access, model and
file roundtrips, same-name saved/factory separation, and finite 48 kHz offline
renders of every sound using chords, arps or sequences. Hidden Tk checks cover
the actual selector and hints. Listening and visible desktop checks remain
pending; the presets have not been auditioned on the owner's hardware.
