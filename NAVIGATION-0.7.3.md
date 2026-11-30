# MES 0.7.3 — return from Generative to Edit

Generative and Sound use the same editor container. Previously opening Generative
marked the whole editor as selected and disabled Edit. The top navigation now
tracks the actual section rather than just its shared container.

- **Edit** opens the Sound controls directly.
- **Generative** opens prediction and generative controls directly.
- **Pedal** returns to the floor-pedal view.
- The section dropdown also updates which navigation button is selected. Edit
  remains available from Generative, Effects and MIDI.

Navigation changes no instrument, effects, MIDI connection or playing state.
The keyboard and transport remain shared. Saved presets are carried into the
new local release; earlier executable folders remain available.

Validation includes regression tests and a real Tk button-invocation test with
the root withdrawn before event processing. Generative → Edit → Pedal was cycled
three times, with section and button-state assertions. No visible window, audio
playback or native device access was used.
