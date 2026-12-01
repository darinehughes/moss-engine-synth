# MESI - Moss Engine Synthetic Instrument

**Powered by MOSS. Make a little musical mess.**

![Pantheon companions at Hearth](art/pantheon-companions.png)

A Pantheon-themed musical workshop: play original synthesized instruments, draw
melodies, build drum grooves and improvise with a generative partner, all on one
scrolling stomp-pedal board. MESI runs independently of Pantheon and never edits
the game's worlds, saves or assets.

**[Windows setup](WINDOWS-INSTALL.md)** | **[Download releases](https://github.com/darinehughes/moss-engine-synth/releases)** | **[What's new in 0.19.0](HEARTH-PATHS-0.19.0.md)**

## Start making music

Open **Start / Hearth Paths** and choose **Play an instrument**, **Build a groove**
or **Improvise with a partner**. Preparing a setup is silent. Play your USB MIDI
controller, click a piano key, or press Play Together for the melodic sequencer
and drums. Stop / Escape clears all parts and leaves MIDI ready.

The portable Windows ZIP includes its private Python runtime. Extract everything
and open **Moss Engine Synth.exe**; the historical filename is retained. See the
Windows guide for source installation, device choices, updates and diagnostics.

## On the pedalboard

- Seven synthesized voices: the approved wooden marimba, soft keys, glass, pad,
  plucked strings, bass and reed. The original marimba remains recoverable.
- **Pantheon Pedalworks:** Mamajuloosa's Pressure Cooker compressor, Moss Fuzz,
  Bram's Breakfast tremolo, Angler's Delay and Drowned Horizon reverb/atmosphere.
- **The Broken Choir:** seven original drum voices, graphical and text step
  editors, accents, swing, mutes and six starter rhythms.
- **Voyager's Chart:** a melodic piano roll and 13 phrases in 4/4, 3/4, 6/8, 5/4
  and 7/8. Play Together shares a downbeat with the drum machine.
- **Hearth Companion:** an answering melody or chords and bass, following your
  playing or the sequencer. Compare lead, partner and both together.
- **Night Lens:** local pattern learning, predictive arp/Duet influence and
  adaptive effects. Forecasts are estimates learned from your performance.
- **Make Awesome:** reversible spatial treatments with a wet-mix control and
  original-FX comparison.
- Save complete sounds, individual voices or FX; export 48 kHz stereo WAV and
  MIDI note guides. No paid synthesis/AI service is used.

## Clearer controls in 0.19

Three guided setups, a complete sound restore point, persistent performance
status, larger labels, High contrast, keyboard shortcuts, a text parameter editor
and text step controls complement the graphical interface. Keyboard focus is
revealed as you move through the scrolling board. Screen-reader interoperability
is **not yet verified**; see the release guide for the exact accessibility scope.

The supplied Pantheon ensemble artwork is bundled unchanged, with provenance in
`art/pantheon-companions-provenance.json`.

## Guides

- [Windows installation and troubleshooting](WINDOWS-INSTALL.md)
- [Guided workflows, recovery and keyboard controls](HEARTH-PATHS-0.19.0.md)
- [Pantheon UI names and old-to-new preset map](PANTHEON-UI-0.18.0.md)
- [Broken Choir drums and combined exports](BROKEN-CHOIR-0.17.0.md)
- [Pressure Cooker compressor](PRESSURE-COOKER-0.16.0.md)
- [Duet examples and prediction](DUET-EXPLAINER-0.14.0.md)
- [Naming connections to Pantheon lore](LORE-NAMES.md)

## Development and scope

The current application uses Python/NumPy DSP, Tk, SoundFile WAV export and
Windows MIDI/audio adapters. Presets, DSP, performance logic and UI are separated.
The audio engine uses bounded voices/blocks, but Python allocations and locks
mean it is not a native hard-real-time plugin callback.

The full MESI VST3 is unfinished. A separate native marimba-only preview lives
under `native/vst3`; the standalone download is not a DAW plugin. See the
[VST3 assessment](VST3-ASSESSMENT.md).

Run the silent test suite with `python -B -m unittest discover -s tests -v`.
Release verification reports document their limits; hardware listening, other
computers and assistive technologies require additional acceptance testing.

Original DSP references and hashes are preserved in `reference` and
`PROVENANCE.json`. Personal presets and device preferences are excluded from Git
and shareable packages. Licensing terms for original MES code and Pantheon art
have not yet been finalized; bundled third-party notices accompany the runtime.
