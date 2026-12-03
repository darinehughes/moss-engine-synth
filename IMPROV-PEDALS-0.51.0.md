# Your improv pedalboard

In Basic, scroll just past Echo, Space and the compressor to find three new
illustrated performance pedals. Presets, GET MESI, lead handoff, Stop and the
keyboard remain in reach while you scroll.

![The three illustrated improv pedals in the running standalone interface](art/share/mesi-improv-pedals-ui.png)

This is an actual application capture from the isolated UI check. The enclosures
reuse the project's existing illustrations; it is not a generated interface mockup.

* **Moss & Muse** invites or bypasses your companion. Company controls how much
  it plays; Adventure controls how far it explores. The loaded sound still
  chooses its instrument, musical role, key, meter and source. The caption says
  whether it follows your keys or the sequencer. Choose role & instrument opens
  the detailed companion controls.
* **Night Lens Oracle** engages note prediction. Instinct controls its influence;
  Surprise encourages less familiar choices. With a companion it shapes the
  companion; in solo it enables the existing predictive arpeggiator. Turning
  prediction off leaves the ordinary arp running. Hold learning pauses updates
  to the learned prediction model; Resume learning lets it adapt again. This
  does not freeze the separate live groove/riff detector or the whole band.
* **Angler's Instinct** brings the effects along with your playing. React enables
  adaptive FX; Anticipate enables predictive FX. Presence controls their shared
  influence. Existing effect locks remain respected. Either footswitch can be
  used independently. Turning both off returns control to the base FX settings.

Try a Song Garden, play a repeating phrase, then turn Adventure and Presence.
Use Take the lead to hand your phrase to the band for two bars. GET MESI still
offers the broader, reversible journey; Back home restores that journey's start.
An ordinary pedal edit establishes a new starting point, as other manual edits do.
Keep that! captures the actual performance. Save my sound stores pedal settings
in the existing complete sound format.

These pedals are controllers for the existing musical engines, not serial audio
processors. No new DSP, audio callbacks, preset schema, gain changes or automatic
playback were introduced. Adjusting a knob does not engage a bypassed pedal;
press its footswitch. Engaging a companion whose Company was zero sets it to 55%
so the invitation is audible. All other companion settings are retained.

As of 0.51.2, the companion has its own amber firefly-conductor illustration;
Spanish Moss chorus has a distinct silver-green moonlit oak design.
Night Lens Radio and Angler's Lanterns supply the other enclosure illustrations
with distinct titles. Code remains MIT;
Pantheon imagery and branding remain under their separate asset terms.

## Recovery and limits

The prior 0.50.0 portable folder remains intact. The source checkpoint is
`checkpoint/pre-generative-pedals-0.51.0`. The new portable build copies existing
local user sounds and moments after clean-package verification; originals stay put.
No game files are changed. Native VST3 is unchanged; these controls are in the
Python standalone interface. Hardware playback and a listening check remain for
the owner. Validation uses device-free tests and an isolated, never-activated
Windows desktop, not the owner's active desktop.

Validation: 882 tests passed, 5 skipped; zero failures. Packaged UI checks cover
shared knobs and switches, sound save/recall, wheel scrolling, navigation and
Standard/Large/High Contrast layouts. All 72 existing preset settings and the
checked instrument, FX, percussion and backing renders match 0.50.0 exactly.
