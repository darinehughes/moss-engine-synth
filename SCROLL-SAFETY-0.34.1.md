# MESI 0.34.1 — Scroll without changing your sound

Scrolling over a closed instrument or preset dropdown could select the next
sound. Tk processed its built-in wheel binding before the page received the
event. Rotary knobs also interpreted scrolling as a parameter edit.

The wheel now scrolls the active Playroom or Pedalboard when it is over closed
dropdowns, numeric spinners, sliders and rotary knobs. Those controls retain
clicks, dragging, arrow keys and typed values. Open dropdown lists retain native
list scrolling; the piano roll and song/moment views retain their own navigation.

If an accidental selection just happened, **Play / Playing tools / Undo setup
change** can restore the previous setup, unless a later setup action has replaced
that recovery point. Save any performance you want to keep before closing MESI.

Use the separate **0.34.1** executable folder to get the fix. A running 0.34.0
process continues using its loaded code. The previous build is retained and
local user data is copied into the new candidate; no live process is closed or
changed by this update. DSP, preset contents, formats and the VST3 preview are
unchanged. Source recovery tag: `checkpoint/pre-scroll-fix-0.34.1`.

Validation reproduces the native closed-dropdown bug, checks the guarded event
ordering with real withdrawn Tk widgets, and dispatches wheel events over 117
mapped controls on a separate, never-activated Windows desktop. The complete
pipeline remains unchanged while the page scrolls. Hardware/device access and
audio playback are disabled. Full results: `VERIFICATION-0.34.1.json`.
