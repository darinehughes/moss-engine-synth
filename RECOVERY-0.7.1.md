# MES 0.7.1 — octave menu and shutdown repair

The stopped 0.7.0 process retained `KeyError('C4-C5')`. Its only remaining Python
thread was Tk's main loop; no audio worker remained. A read-only process-memory
inspection recovered the exception before that specific MES instance was closed.
Other applications and audio device settings were not changed.

Cause: the compact octave dropdown supplied ASCII hyphens while keyboard drawing
and octave changes expected typographic en dashes. Drawing erased the canvas
before raising the lookup error. Stop and Close attempted that same redraw, so
Close could stop audio and then fail before destroying the window.

Changes:

- One shared octave table for dropdown choices, note selection and keyboard
  drawing; old en-dash labels also work.
- Close performs cleanup without drawing the keyboard. Each component gets a
  cleanup attempt even when another raises an error.
- The polling timer survives callback failures. Unexpected UI failures stop
  playback, suppress automatic reconnect, display a recovery message, and write
  a bounded diagnostic log in `user_presets/diagnostics/mes-errors.log`.
- A **Prediction Off/On** control and **Generative...** button are now visible
  in the top navigation. Prediction still requires musical input and an enabled
  arp to produce variations; switching it on does not start playback.

Regression coverage includes every octave label, legacy spelling, complete
keyboard drawing, cleanup after injected failures, error logging, and continued
poll scheduling. A real Tk test kept its root withdrawn throughout and exercised
octave selection, arp toggling, Stop and Prediction with device APIs blocked.
No visible window, audio playback, or Cakewalk session was opened for validation.

The seven voices, saved sounds and VST preview are otherwise unchanged. This
release is a separate executable folder so earlier releases remain available.
