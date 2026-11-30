# MES 0.11.0 - Improvisation bank

Eight new **Factory:** sounds appear in the pedal's **Sound Library**, bringing
the total to 22. Start with **Moss Co-Pilot**: hold three or four MIDI notes, listen
to the generated line, then change your chord or play a short phrase to steer it.
Open **Generative** to see learning and next-note forecasts. Without MIDI, choose
a chord shape and press Play to start the arp; Stop / Esc ends it. Clicking an
on-screen key changes its root note.

| New sound | Character | How to guide it |
| --- | --- | --- |
| Moss Co-Pilot | Marimba turns, short runs and longer notes | Hold a chord, then change its notes or feed it a new phrase. |
| Afterglow Reply | Soft keys with long tones and quick answering figures | Latch ON: tap a chord and release; the next chord replaces it. |
| Prism Flock | Fast glass variations across three octaves | Hold a wide chord around C3-C4; change one note at a time. |
| Root Conversation | Repeated bass roots, leaps and changing durations | Supply low root/fifth/octave notes; vary rhythm and velocity. |
| Feral Mycelium | Fuzz strings, larger jumps, high Surprise | Give it a chord, then new phrases; lower Surprise for calmer choices. |
| Patient Ocean | Slow pad figures, long gates and deep Bloom | Latch ON: tap a low chord and give it time; Stop / Esc ends it. |
| Listening Room | Predictive space around your own melody | Repeat a phrase at about 100 BPM. Adaptive FX and arp are off. |
| Future Bloom | Adaptive and predictive ambience around a reed melody | Alternate sparse and busy phrases, then repeat a motif. Arp is off. |

All six arp partners have distinct hand-authored interval/rhythm models, stronger
prediction influence and different amounts of Surprise. The modest starter
evidence gives them a character immediately and continues learning from your
notes. It is original demo data, not the owner's playing or downloaded music.

The arp makes a generated line from your supplied notes and their selected
octaves. It does not infer a full scale or produce an independent accompaniment
track beside a separate direct melody voice. The two FX-only sounds leave your
played notes intact. Timing variations use half, regular or double-length steps;
short gates create space between notes, rather than phrase-level turn-taking.
Prediction plans are seeded and repeat when the model stays unchanged; new human
phrases update them. Generated notes never train the model.

**Afterglow Reply and Patient Ocean use Latch.** MIDI key release deliberately
keeps their line going. Press **Stop / Esc** to clear it, or play a new chord after
releasing the previous one. Loading any preset clears notes and tails and never
starts playback. All other new arps use latch off. Save sound keeps the complete
setup and learned model; reload the Factory entry to recover its original state.

Predictive FX now uses supported phrase transitions when available, falling back
to global interval/rhythm counts for sparse contexts. This lets a recurring motif
produce a forecast even when no one interval dominates the whole performance.
Anticipation briefly reduces unlocked reverb, delay and Bloom before a likely
onset. It expires when the expected note does not arrive. Adaptive FX separately
responds to playing density, velocity and register. Predictive FX now reaches the
audio processor independently of the Adaptive FX switch.

No synthesis, audio-thread model work, state-format or VST changes were needed.
Factory sounds from 0.10.0 remain available; their settings are unchanged.
Recovery checkpoint: `checkpoint/pre-improv-bank-0.11.0`. The previous executable
remains available. The fixes also improve existing presets that enable prediction.

Validation covers distinct pitch/rhythm plans, harmony bounds, human learning,
silent recall, latched MIDI release/Stop/restart, non-learning of generated notes,
predictive-only FX routing, motif-based forecasts, save/load and 48 kHz offline
renders. No visible windows, hardware access or audio playback were used. Actual
listening and feel on the owner's MIDI/audio setup still need checking.
