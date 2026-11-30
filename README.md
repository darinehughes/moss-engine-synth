# Moss Engine Synth (MES)

**Powered by MOSS!** Make a little musical mess.

A standalone Python synth workshop using the original sounds created for
Pantheon. Choose a sound, shape its character, play a note or phrase, and save
your experiment. It runs independently of the game.

## Inside the workshop

- Four instruments: the approved wooden marimba, soft keys, glass tones, and a warm pad.
- Pantheon and Moss themes using bundled Pantheon artwork.
- Attack, decay, overtone brightness, mallet body, room, and output controls.
- A clickable keyboard, chord previews, and a short original phrase.
- Named JSON presets and recoverable factory defaults.
- 48 kHz stereo WAV export and an editable MIDI note guide.
- Explicit playback and an always-visible Stop control. No autoplay.

The wooden marimba preserves the approved rapidly damped upper modes, soft
mallet/body transient, dry room taps, and fixed −3 dB performance trim. Its raw
factory output matches the archived original DSP sample for sample at the
tested notes. The workshop adds a conservative master level.

## Run

Use Windows Python with NumPy, SoundFile, Pillow, Tkinter, and winsound available.
See [requirements.txt](requirements.txt) and the [full guide](README.txt).

```powershell
python mes.py
```

You can also run `Launch MES.cmd`. Nothing plays until you click a key or Play.
The app uses the current Windows default output and does not change device settings.

For a visible editor that cannot play audio:

```powershell
python mes.py --silent
```

For checks and exports with no window or sound:

```powershell
python mes.py --check
python -m unittest discover -s tests -v
python mes.py --phrase --export-wav my-phrase.wav --export-midi my-phrase.mid
```

## Status

Version 0.1.0 is ready for desktop testing. Nineteen headless checks passed,
including factory fidelity, PCM frame alignment, WAV readback, MIDI timing,
presets, cancellation, and mocked UI wiring. The source bundle was also checked
from a separate location. See [VERIFICATION.json](VERIFICATION.json).

Visible layout, actual playback, MOTU routing/latency, and listening acceptance
remain pending. This is an offline note renderer with a desktop interface;
it is not yet a self-contained installer, realtime MIDI instrument, or VST.

## Moss Engine family

- **ME — Moss Engine:** shared engine and identity.
- **MES — Moss Engine Synth:** this instrument workshop.
- **MEE — Moss Engine Effects:** future effects and pedal ideas.

The [roadmap](ROADMAP.txt) captures player distribution, a future VST instrument,
and the effects direction. The DSP, preset model, transport, and UI are separated
to support that evolution.

## Sources and recovery

The original DSP excerpts, approved preset specification, and short reference
WAVs are preserved in [reference](reference). [PROVENANCE.json](PROVENANCE.json)
records their origins and hashes. No Pantheon game files are required at runtime.

Factory definitions remain separate from saved user presets. User presets and
caches are ignored by Git; the bundled factory presets and reference audio are
tracked. The original [bundle checksums](BUNDLE-SHA256.json) describe the initial
portable snapshot, before repository metadata and this GitHub README were added.

This repository is private while the prototype is being developed. Distribution
terms for the original code and Pantheon artwork have not yet been selected.
