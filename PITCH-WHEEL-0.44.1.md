# MIDI pitch wheel — MESI 0.44.1

The Windows MIDI adapter already delivered pitch-wheel messages, but the live
router ignored them. MESI now handles the standard channel pitch-bend message
automatically. No MIDI Learn assignment or setup change is required.

- The range is two semitones up and down, with a 10 ms smoothing ramp.
- It affects the lead voice and arpeggiator on the wheel's MIDI channel.
- Existing held, sustained, releasing and newly played notes follow the wheel.
- The companion, sequencer and drums keep their own pitch.
- Basic's safe keys still filter note presses; expressive bends are continuous.
- Returning the wheel to center restores pitch. Stop/panic and reconnect reset
  the wheel state. MIDI Reset All Controllers (CC121) smoothly centers its channel.

The oscillator phase stays continuous during bends and mid-glide changes.
Envelope age, mallet transients and release timing are independent of pitch.
This works across all seven synthesis voices. Unbent playback retains the
previous arithmetic and factory sound. The render owner performs all pitch
updates; the native input callback still only queues messages.

Keep That! captures the heard bend in WAV and stores the 14-bit gestures in MIDI.
A cropped rolling-capture start restores the active bend before held notes.
MIDI exports declare a two-semitone bend range on affected tracks and center
their wheels at the end. Existing no-bend MIDI exports retain their bytes.
Moment replay and song audio arrangement use the captured WAV.

The fixed range applies to the standalone application. Incoming RPN bend-range
changes, MPE configuration and a modulation-wheel mapping are not added here.
The native VST3 preview is unchanged. The 48 presets, Basic startup, saved
pipeline formats, 48 kHz complete sample frames and final output guard remain.

Message decoding follows the MIDI Association's
[MIDI 1.0 message summary](https://midi.org/summary-of-midi-1-0-messages):
two seven-bit data bytes, least significant first, centered at 8192.

Validation is silent: frequency/phase measurements, MIDI routing, sustain,
channel isolation, capture/export tests, existing-sound comparisons and private
desktop checks. No physical controller, audio device, visible desktop or
listening test was used. See VERIFICATION-0.44.1.json.
