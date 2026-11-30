MOSS ENGINE SYNTH (MES) · 0.1.0
Powered by MOSS!
Make a little musical mess.

A standalone Python synth workshop with Pantheon roots. This application lives
entirely in its own folder; it does not load or edit Pantheon worlds, saves,
assets, or the tutorial. No account, network connection, music service, or
credentials are used.

START WHEN YOU ARE READY

On the current Windows workstation, double-click Launch MES.cmd, or run:

    python mes.py

Nothing plays at startup. Choose an instrument, then click a piano key or
Play selection. STOP and Escape stop playback and invalidate pending renders.
Clicking another key replaces the current preview rather than layering windows
or players. Parameter, instrument, and preview changes stop the old preview.
Changing the visual theme preserves the sound.

For a visible editor with playback completely disabled:

    python mes.py --silent

This still opens a window. It was NOT launched while desktop access was reserved.
Use --check for a genuinely headless dependency check.

THE FRONT PANEL

* Four instruments: approved wooden marimba, soft keys, glass tones, warm pad.
* Moss and Pantheon themes with unchanged copies of existing Pantheon artwork.
* Attack, decay/tail, overtone brightness, mallet body, room, and master level.
  Mallet body applies to the marimba. Decay controls the body of percussive notes
  and the pad's final fade. Marimba upper modes always damp rapidly.
* A clickable octave, octave selection, major/minor/suspended chords, and a
  short original coastal phrase. BPM affects the phrase's note spacing.
* Named JSON presets and a preset shelf. Saving the same name updates that user
  preset. Load JSON opens a preset without silently copying it into the shelf;
  Save named preset adds it. Invalid files are rejected rather than executed.
* Reset this instrument restores its factory values. Restore approved wooden
  marimba returns to the owner's original instrument from anywhere in the editor.
* WAV exports: 48 kHz, stereo, signed 24-bit PCM, complete sample frames.
* MIDI exports: standard type-1 MIDI with tempo, note timing, velocity, and a GM
  program guide. MIDI does not embed the custom synth sound; keep the JSON preset
  and WAV when you want the exact timbre.

The keyboard and Stop remain visible if the editor above needs scrolling.
The waveform shows the last render, with 4x visual magnification for quiet audio.
Edits are heard on the next explicit preview, not as continuous live modulation.
This version is a bounded offline note renderer, not a DAW or live MIDI host.

APPROVED MARIMBA / RECOVERY

The frozen v1 sound retains its stable fundamental, rapidly damped upper modes,
soft mallet/body transient, no metallic shimmer or vibrato, original dry room
taps, and a fixed -3 dB performance trim. The trim is separate from the workshop
master, which starts at -18 dB and is limited to -48 through -6 dB. Event velocity
also scales each note. A peak guard only reduces level when necessary; it never
normalizes a quiet sound upward. The exported default phrase peaks at -23.5 dBFS.

Factory voice parameters are defined in synth_workshop/presets.py. User edits
and preset files cannot redefine those defaults. Keep the reference folder:
it contains the original specification, README, two 48 kHz / 24-bit reference
WAVs, and verbatim original DSP functions for comparison. Those reference WAVs
have the original -3 dB trim but do not include the workshop's quieter master.

Recovery is simple: use Restore approved wooden marimba. If a user preset is
damaged, leave it aside and choose a factory preset. To move to another folder,
copy this whole application folder; back up user_presets for your experiments.
No registry entries, device changes, or external game paths are needed.

PLAYBACK AND MOTU

All synthesis and exports use 48,000 sample frames per second. Preview uses
Windows' default playback output through the standard-library winsound API,
with a temporary stereo 16-bit PCM WAV for broad Windows playback compatibility.
Export stays 24-bit. MES does not select an audio device or change its settings.
If MOTU is the default Windows output, previews follow that selection. Native
ASIO, direct MOTU device selection, and low-latency live MIDI are future work.
Actual device routing, latency, and listening have not yet been checked.

PCM sample counts are always calculated in complete frames. The original
pcm_timeline.py is copied intact and its alignment checks are applied to WAV
data. There is no odd-byte silence padding and no FFmpeg dependency.

QUIET COMMANDS

    python mes.py --check
    python -m unittest discover -s tests -v
    python mes.py --phrase --export-wav my-phrase.wav --export-midi my-phrase.mid
    python mes.py --instrument pad --export-wav warm-pad.wav
    python mes.py --preset user_presets/YOUR-PRESET.json --export-wav my-sound.wav

These commands do not open the GUI or play audio. Export paths are explicit.
The examples folder contains an already-rendered approved-marimba phrase and
its MIDI guide. Preview rendering uses one worker and is limited to 64 notes
and 30 seconds. The launcher restricts numerical thread pools to one thread
inside its own process.

DEPENDENCIES / PORTABILITY

Prepared using Windows Python 3.12.10, NumPy 2.4.3, SoundFile 0.13.1, Tk 8.6,
and the already-installed Pillow. Nothing was installed or downloaded.
requirements.txt records the small Python dependency set; tkinter and winsound
are supplied by the standard Windows Python distribution. On a different PC,
those dependencies must already be available. The ZIP is a portable source
bundle, not a self-contained executable or player installer.

For a read-only application location, choose a writable preset directory:

    python mes.py --data-dir C:\path\to\my-presets

CURRENT VALIDATION LIMITS

19 automated headless checks passed: original DSP fidelity, dry and room
references, control effects, conservative levels, presets, PCM alignment,
WAV readback, MIDI timing, transport cancellation, and mocked UI wiring.
The 24-bit dry reference is within one quantization step; room is within three.
The approved raw marimba is sample-exact to the copied original DSP.

No visible GUI was opened. No sound was played. No audio-device settings were
queried or changed. Actual layout, Windows playback, MOTU routing, and artistic
listening checks remain pending the owner's explicit desktop handback.
VERIFICATION.json records the bounded checks and source-preservation results.

See ROADMAP.txt for ME / MES / MEE and the future VST direction.
See PROVENANCE.json and art/pantheon-branding-provenance.json for source lineage.
