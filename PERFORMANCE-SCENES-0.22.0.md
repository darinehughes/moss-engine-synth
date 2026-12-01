# Performance Scenes / MESI 0.22.0

Twelve musical starting points sit at the top of Hearth Playroom. Loading one
is silent. Play a MIDI key or the on-screen piano to begin. The fixed keyboard
and STOP remain below the scrolling panel. The full workshop is preserved.

## Try this first

1. Choose **Pip Answers**. Play C, E, G, then release the keys.
2. A glass voice answers after the gap, borrowing the contour and spacing of
   your recent notes. Playing again releases its current note and makes room.
3. **Hear this scene** plays a prepared example. Use **Lead only**, **Partner
   only**, and **Together** to hear the contribution clearly.
4. **Your turn** stops the example and follows your own playing again.
5. **Save my sound** saves the instrument, FX, role, harmony, meter, continuation,
   patterns and learned model. **Undo setup change** restores the prior setup.

The scene examples contain rests so the response is easy to hear. Ordinary
MIDI velocity remains supported. No MPE or automatic new controller mappings
were added in this release.

## Four musical controls

- **Tone:** dark to clear; brightness, attack character and effect filtering.
- **Space:** room, reverb, echoes, decay, stereo width, Bloom and delay ducking.
- **Motion:** Drift and tempo-related tremolo; it preserves your notes and tempo.
- **Companion:** activity and partner/bass balance. Zero disables the partner
  while preserving held lead notes. Raising it invites the partner on input.

These controls edit ordinary parameters, so there is no hidden macro layer to
lose when saving. Readouts follow the principal parameter (brightness, reverb,
Drift or companion density) after workshop edits; they are not summaries of
every individual effect. Other mapped settings update when you move a control.
The numeric fields below the knobs accept 0-100; arrows also operate the knobs.
The main instrument level is separate and is never raised by a macro.

## Musical roles

**Answer me** waits at least half a beat after the latest onset and a short
release gap. It uses up to eight recent source notes for its melodic/rhythmic
answer, constrained to the selected key/scale and register. Holding a sustain
pedal counts as held input. Release it to invite an answer.

**Support me** supplies chords and bass. It reconsiders new melodic evidence on
beat boundaries, keeps a fitting harmony and avoids unnecessary retriggers.

**Build with me** uses the same harmonic support and gradually opens additional
bass pickups over approximately two bars. It responds to busyness and the
Companion amount; this is bounded arrangement growth, not automatic full-song
composition. Higher Companion amounts make the buildup more apparent.

**Together** preserves the legacy duet behavior. All previous presets migrate
to this role and their former live 4/4 meter. New scenes use their displayed
3/4, 4/4 or 6/8 meter for live playing. The sequencer supplies its own meter when
it is the source. Full workshop > Duet also exposes Live meter.

Every scene starts with an empty human-performance learner. Actual playing
teaches it; sequencer demonstrations and generated notes never train it. The
Answer role follows the observed phrase directly from its first notes; learned
forecasts can influence pitch as evidence accumulates. Key/scale remain explicit
choices, not automatic key detection. Chord pads follow those choices.

Use **After input stops** for a short reply, one/four bars, or Until Stop. The
new scenes default to one bar. Nothing starts itself when settings are loaded.

## The twelve scenes

| Scene | Character | Companion | Meter |
|---|---|---|---|
| Hearth Welcome | Warm wooden marimba | Solo | 4/4 |
| Hearth Waltz | Gentle soft keys | Support / plucked chords and bass | 3/4 |
| Pip Answers | Wooden lead, bright glass response | Answer | 4/4 |
| Bram's Afterglow | Soft keys, tender string reply | Answer | 4/4 |
| Moss Garden | Rolling plucked strings | Build / keys and bass | 6/8 |
| Fallen Chime | Luminous glass | Support / soft pad and bass | 4/4 |
| Drowned Horizon | Deep reed and dark echoes | Answer / soft keys | 4/4 |
| Mamalosa's Dream | Soft pad and suspended space | Answer / glass | 3/4 |
| PitGoat Stomp | Rounded, lightly driven bass | Support / marimba and bass | 4/4 |
| Voyager's Lantern | Breathing reed, Dorian harmony | Support / strings and bass | 6/8 |
| Broken Choir March | Gritty plucked strings | Build / keys and bass | 4/4 |
| Night Lens Dance | Bright glass and a growing motif | Build / strings and bass | 3/4 |

The original 27 factory sounds remain unchanged, including the approved wooden
marimba. Scene names use existing Pantheon characters, places and effects.
These are original hand-authored parameter settings and musical phrases; no
competitor presets, sounds, code or artwork were copied.

## Compatibility and verification

Complete sounds now use **schema 13**. MESI 0.22 loads versions 1-12; older apps
cannot load new complete saves. Individual instrument/FX formats are unchanged.
The pre-release checkpoint is `checkpoint/pre-performance-0.22.0`. Version
0.21.0 remains intact. Personal settings are carried only into the local
extracted build, after the clean shareable ZIP is sealed.

Verification covers silent scene loads, recovery, macro bounds and persistence,
actual generated-note timing, phrase interruption, Stop/rearm, learning isolation,
live 3/4 timing, old audio equivalence, hidden layouts and the portable runtime.
Audio examples are rendered to files without playing them. Musical quality,
controller latency, MOTU listening, visible desktop use, screen readers and
Cakewalk remain unverified in this pass. Full MESI VST3 is still unfinished.

Next priorities are guided, level-matched Make Awesome variations and Keep That
capture. Existing Make Awesome remains available; MIDI export still represents
the lead/sequence/drum guide rather than all improvisation parts.
