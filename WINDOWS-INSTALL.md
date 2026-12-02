# Install and run MESI on Windows

MESI is the **Moss Engine Synthetic Instrument**. Current Windows releases keep
the filename **Moss Engine Synth.exe**. This is a standalone development preview.

## Portable Windows x64 download

1. Open [GitHub Releases](https://github.com/darinehughes/moss-engine-synth/releases).
   Choose the Windows ZIP attached to the desired release, such as
   `Moss-Engine-Synth-0.30.0-Windows.zip`. GitHub's automatically generated
   “Source code” archives do **not** include the portable Python runtime.
2. Extract the **entire ZIP** into a writable folder, for example
   `Documents\MESI`. Keep `app`, `runtime` and `user_presets` beside the EXE.
3. Double-click **Moss Engine Synth.exe**. No separate Python installation,
   administrator access, account or internet connection is required to play.
4. Press **Make my first song** at the top for a five-step walkthrough, or open
   **Basic**, choose a **Preset**, and play a piano key. **Hear preset** plays an
   example. In 0.45.0, presets stay at the top while you scroll the nine pedals.
   Choose a collection to browse fewer sounds. **Save my sound / Load sound**
   are beside the presets; **All pedal controls** opens the full FX editor.
   **Playing tools** below the board opens chords and guided tools;
   **Advanced** opens every editor and allows all notes. In Basic, gray keys
   stay silent on both the screen and USB MIDI keyboard. From 0.43.1, every
   launch starts in Basic, regardless of the last-used view. In older versions,
   these views are labeled **Play** and **Pedalboard** (or **More controls**).
   Setup selection itself is silent. **STOP / fade** eases out; **Esc** silences immediately.

The package is an unsigned Windows x64 development build. A SHA-256 file is
provided alongside a published ZIP. In PowerShell you can compare it with:

```powershell
Get-FileHash -Algorithm SHA256 '.\Moss-Engine-Synth-0.30.0-Windows.zip'
```

## USB MIDI and sound output

Connect your controller before starting MESI. It reconnects to the remembered
MIDI input, or the first available input, and uses the default/remembered sound
output. Select **MIDI / Listening Gate** to choose another input or output.
Use **Refresh**, then **Connect MIDI** if automatic connection has not completed.
Stop keeps MIDI ready; the connection controls can disconnect devices explicitly.
The MIDI pitch wheel works automatically from 0.44.1, bending your lead or arp
up/down two semitones. It also works in Basic; no Learn assignment is needed.
Returning the wheel to center restores pitch. Stop resets the bend, and Keep
That! includes the gesture in its audio and MIDI files.

Audio is stereo **48 kHz**. WASAPI shared is the default backend. If it is
unavailable, select **WinMM compatibility** and a stable buffer. Device and driver
latency still apply. MESI does not change Windows audio-device settings. Close
another application using the MIDI input if that driver does not allow sharing.

For a quiet package diagnostic from the extracted directory:

```powershell
& '.\Moss Engine Synth.exe' --check
```

This check opens no GUI or audio/MIDI device. If normal launch fails, use:

```powershell
& '.\runtime\python.exe' -I -B '.\app\mes.py' --check
```

## Exploring soundscapes

On **Basic**, choose a **Soundscape** below the musical controls. Play notes,
then leave a gap to hear reverse trails and octave fragments. **Depth** changes
the amount; **Undo soundscape** restores your earlier effects. The download
includes original WAV demos in `Listening examples/Dream soundscapes`.
Open **Journey...** to move toward another texture; **Pause here** holds it.
**STOP / Esc** also pauses the move. Save my sound saves the current point;
KEEP THAT! captures the audible journey.
New saves use sound format 14 / FX format 6; older sounds still load. Keep backups
if you want to return to an earlier application version.

Under **Journey / Hold...**, play a chord and let it bloom, then **Hold this
space**. **Bed level** balances its captured layer; **Let it go** fades it out.
STOP clears it. The held audio is a performance gesture and is not restored
by Save my sound.

To hold it hands-free, open **Learn pedal** and press/release an assignable
MIDI pedal or button. The learning gesture only assigns it. Play a chord, then
press to capture and release to fade. Ordinary sustain stays sustain.
See [MIDI Lantern controls](MIDI-LANTERN-0.30.0.md) for setup and recovery.

## Keeping a performance

Press **KEEP THAT!** below the piano, or **Ctrl+K**, after a moment you like.
The last up to 60 seconds are saved inside `user_presets/takes/Keep-.../`:
`performance.wav`, `performance.mid`, `sound.json` and a timing report.
Open **Songs & moments** at the top of the app to name, search and replay recordings,
or trim, repeat and drag parts into a song on the graphical timeline.
**Play song** auditions your edits; **Export song WAV** saves the result.
**Saved songs** keeps named versions; include `takes/songs` and all original
recordings in your backups. Copying a song JSON alone does not copy its audio.
Older sketches open as full-length parts and get a recovery copy before editing.
You can keep playing while it saves. Stop and idle silence preserve the recent
moment; closing MESI discards anything you have not kept. Copy the entire
`user_presets` folder when updating, including its `takes` subfolder.

**Back up this song...** saves a ZIP with the current arrangement and full
original moments. Its README explains restoring into a new data folder or
fresh MESI build. In-app importing is not available yet. Existing backups are
never overwritten; choose a new filename. Cancel backup leaves the originals
untouched.

## Updating and removing

Close MESI before updating. Extract each release into its own folder. Copy your
old `user_presets` folder into the new release, keeping a backup. Complete sound
JSON files saved elsewhere should also be backed up. Keep the previous release
until you have checked the new one. Do not replace the private runtime piecemeal.

To remove MESI, back up your sounds and delete its extracted folder. The portable
package does not install a service or write Start-menu, registry or audio settings.

## Run from source

If a portable asset is unavailable, download this repository using Code → Download
ZIP, or clone it with Git. Install **64-bit Python 3.12** with pip and Tcl/Tk; the
portable build was assembled from Python 3.12.10. See Python's official
[Windows installation documentation](https://docs.python.org/3.12/using/windows.html).
From the extracted repository folder, use PowerShell:

```powershell
py -3.12 -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
& '.\.venv\Scripts\python.exe' mes.py --check
& '.\.venv\Scripts\python.exe' mes.py
```

The dependency install needs internet access. Normal playing and synthesis are
local. There are no paid music or AI-service dependencies. Building the portable
launcher itself also requires the MSVC/Windows SDK toolchain described under
`packaging/windows`; source users do not need to build that launcher.

## VST and validation limits

The standalone EXE/ZIP cannot be loaded as a VST in Cakewalk. `native/vst3`
contains a separate, limited native marimba preview; it does not yet include the
full MESI UI, palette, effects, drums or generative features. See
[VST3 assessment](VST3-ASSESSMENT.md) for its exact scope.

Current verification uses silent tests and withdrawn UI layouts on the developer's
Windows workstation. Another computer, hardware MIDI/audio, visible GUI and
screen-reader acceptance still need checking. Bundled dependency notices are in
the portable `THIRD-PARTY-NOTICES.txt` file.

## Licensing

MESI original code is MIT-licensed. Pantheon artwork and branding use separate
terms. LICENSE, LICENSING.md and PANTHEON-ASSETS.md are included in the source
and portable package. Third-party runtime notices remain in place.
