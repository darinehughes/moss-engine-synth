# Moss Engine Synth (MES)

**Powered by MOSS!** Make a little musical mess.

A standalone Python synth workshop using the original sounds created for
Pantheon. Choose a sound, shape its character, play a note or phrase, and save
your experiment. It runs independently of the game.

## Inside the workshop

- Four instruments: the approved wooden marimba, soft keys, glass tones, and a warm pad.
- Pantheon, Moss, and Deep Sea visual themes using bundled Pantheon artwork.
- Attack, decay, overtone brightness, mallet body, room, and output controls.
- A clickable keyboard, chord previews, and a short original phrase.
- Named JSON presets and recoverable factory defaults.
- 48 kHz stereo WAV export and an editable MIDI note guide.
- USB MIDI input with velocity, sustain, channel selection, and MIDI Learn.
- A sample-clock arpeggiator with tempo, step division, direction, octaves, and latch.
- Optional Deep Sea reverb, delay, echo low-pass, and gentle noise-cut controls.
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
Ordinary previews use the Windows default output. Live MIDI and arpeggios can
use an explicitly selected Windows output, including a MOTU output exposed by
its driver. MES does not change system audio settings.

## Play with USB MIDI

1. Restart MES to load this version. Scroll to **USB MIDI / LIVE SOUND**.
2. Click **Refresh**, choose your MIDI input and sound output, then **Connect MIDI**.
3. Play notes. Velocity and sustain (CC64) work; the channel selector defaults to All.
4. For a knob, select a parameter under **MIDI LEARN**, click **Learn**, and move it.

Mappings save locally under `user_presets/midi/controls.json`. Sustain and
channel-mode controls are reserved. The supported note range is C2-C7 (MIDI
36-96). Timbre edits apply to new notes; room and
output level change smoothly during held notes. Stop / Escape disconnects MIDI,
closes the audio stream, and clears voices, sustain, arp latch, and effects tails.
Click Connect MIDI to resume. No devices are opened automatically on startup.

The dependency-free Windows WinMM backend queues 32 ms of audio at 48 kHz;
driver/system latency is additional. It is a compatibility backend, not native
ASIO. Hardware performance and the owner's particular USB interface still need
an explicit listening/device check.

Implementation references: Microsoft's [MIDI input API](https://learn.microsoft.com/windows/win32/api/mmeapi/nf-mmeapi-midiinopen)
and [audio buffer format](https://learn.microsoft.com/windows/win32/api/mmeapi/ns-mmeapi-wavehdr).

## Arpeggiator and Deep Sea

The arp controls sit above the keyboard. Turn it **On**, set BPM, quarter/eighth/
sixteenth steps, direction, one to three octaves, and optional latch. Hold MIDI
notes or click a keyboard key / Play selection to use the selected chord or
phrase's pitches. Gate is 65%. WAV/MIDI exports capture two bars; WAV includes
release and effect tails. MIDI contains notes and timing, not the sound effects.

Theme changes are visual only. The separate **DEEP SEA SPACE** rack starts in
Bypass. Click **Deep Sea preset** to explore long reverb, stereo echoes, feedback,
low-pass tone, and noise cut. The noise cut softly gates quiet effect input; it
is not a recording denoiser. **Dry / clear tails** bypasses the extra effects.
Instrument room remains independent. FX settings save/load separately from
instrument presets. **Restore approved wooden marimba** also bypasses Deep Sea FX.

For a visible editor that cannot play audio:

```powershell
python mes.py --silent
```

For checks and exports with no window or sound:

```powershell
python mes.py --check
python -m unittest discover -s tests -v
python mes.py --phrase --export-wav my-phrase.wav --export-midi my-phrase.mid
python mes.py --arp --phrase --deep-sea-fx --export-wav deep-sea.wav --export-midi deep-sea.mid
```

## Status

Version 0.2.0 adds a buffered live synth, MIDI input, arpeggiation, and Deep Sea
effects. All device tests use simulated drivers; no hardware was opened during
development. New UI layout, actual playback, MOTU routing/latency, and listening
acceptance remain pending. This is not yet a self-contained installer or VST.
The original factory/offline renderer remains unchanged. The original 0.1.0
checks are retained in [VERIFICATION.json](VERIFICATION.json).
The latest run is recorded in [VERIFICATION-0.2.0.json](VERIFICATION-0.2.0.json).

## Moss Engine family

- **ME — Moss Engine:** shared engine and identity.
- **MES — Moss Engine Synth:** this instrument workshop.
- **MEE — Moss Engine Effects:** future effects and pedal ideas.

The [roadmap](ROADMAP.txt) captures player distribution, a future VST instrument,
and MEE pedals. DSP, presets, MIDI routing, native I/O, effects, and UI remain
separate. Live rendering uses bounded blocks and voices; Python/NumPy and the
WinMM adapter are not a hard realtime VST callback implementation.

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
