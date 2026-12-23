# MES Native Preview 0.2.0

A 64-bit Windows VST3 instrument with 23 lead and partner voices, 19 starting
sounds, eight Jam Circle grooves, and an illustrated three-panel editor.
Choose **Bram's Last Table** for a saxophone waltz, **Angler's Steel Lagoon**
for handpan and harp in 6/8, or **Pip's Pocket Orchestra** for pizzicato house.

## Start in Cakewalk

1. Close Cakewalk. Keep the downloaded folder together. In an administrator
   PowerShell window opened in this folder, run `./Install-MES-Preview.ps1`.
   The script checks the binary hash and copies only `MESNativePreview.vst3`
   into `C:\Program Files\Common Files\VST3`. It stops if the target exists.
   For an upgrade, move the old bundle outside all VST scan folders first.
   Keep the backup to reopen earlier projects with the previous version.
2. Open Cakewalk and run a VST scan if needed. Insert **MES Native Preview**
   as a software instrument. A simple instrument track receives the full mix.
   Select the MIDI keyboard as input and enable input echo to play live.
3. Open the editor. **Choose a starting sound** loads a complete native patch.
   Hold a key for a backing groove. Play a chord to supply its harmony. The
   default wooden marimba plays solo and waits for your input.
4. To trade phrases, choose a Jam Circle, turn **Reply** to **One bar**, play
   three or more distinct notes and release all keys and sustain. The partner
   answers your contour for one bar. A fresh key takes over. Stopping DAW
   playback clears the band. Reply defaults to Off when loading a factory sound.
5. Drag a numeric row vertically. Right-click to restore the default. Choose
   **Partner** for the accompanying instrument. **From circle** follows the
   groove's recommended voice. **Free tempo** applies when no valid host tempo
   is available. The arp offers up, down and up/down at three note divisions.
6. For separate channels, request all stereo instrument outputs in the host.
   Bass, chords and drums each move from the main mix to their own stereo pair
   when the host activates that pair. Lead and tempo delay stay on the main
   pair. Lead level affects the lead. Each accompaniment level works separately.

To uninstall, close the DAW and move only this bundle out of the scan folder.
Restore the previous bundle there to roll back. The original class IDs and
parameter IDs 0 through 5 are preserved. Preview 0.1 state loads into 0.2.
Save a project copy before upgrading because 0.1 cannot read the newer state.

## Scope

- 44.1 to 192 kHz, up to 16,384 frames per block, 32-bit or 64-bit stereo host
  buffers. The synthesis engine mixes internally at float32. Use MIDI notes
  36 through 96 on any of 16 channels, sustain CC64 and pitch bend +/-2 semitones.
- Twenty automatable controls with sample-offset changes and versioned DAW
  state. Active keys, echo buffers and unfinished replies are temporary.
  Timbre settings act on new notes. The original attack range is 1 to 120 ms.
- Host tempo and musical position synchronize the arp, chord and bass rhythms,
  percussion and stereo delay. Each groove uses its authored meter. Match
  the DAW meter for bar-aligned accents. A host without timing uses free tempo.
- The stored native sounds adapt standalone lead, partner, articulation and
  echo settings. Chord voicing, three synthesized drum lanes, short room taps
  and a one-bar answer use the native engine. Advanced pedal chains, prediction
  history, tempo learning, song arrangement, Keep That and direct standalone
  JSON import remain standalone features. The two implementations use shared
  source recordings and exported rhythms with separate DSP runtimes.
- Setup loads the CC0 harp and pizzicato zones from embedded resources.
  No Python runtime, device, file, editor, mutex or heap operation is called by
  the audio loop. Fixed event capacity is 1,024 events per block. Overflow
  clears voices and silences the block. The non-audio state mailbox can retry,
  while the audio side makes one bounded restore attempt.

## Verification

The Steinberg validator reported 47 passed and 0 failed. Its rate sweep also
logs rejected unsupported sample rates outside 44.1 to 192 kHz. Three CTest
programs cover timing, state, sample rendering, sustain, bends, changes during
held keys, bounded replies and stop. A separate host opened the release DLL,
tested sample-offset notes and automation, four output buses, 64-bit buffers,
state and two editor attach/detach cycles on an inactive desktop.

For a dry middle C probe across all 23 voices at 48 kHz, velocity 72, 7 ms
attack and 24,000 frames per voice, maximum absolute error against the live
Python reference was below 0.000004. This comparison excludes effects, release
tails, automation and other notes. Actual Cakewalk operation, hardware,
audible quality and clean-machine installation remain unverified.

The standalone Band mixer exports native controls via **Export VST preset**.
The host test round-tripped all 18 Jam Circles and Travelling players files
using the Steinberg preset API, including byte-identical component state and
restoration of an earlier project. The export omits the full Python effects
rack, learning and arrangement. Use **Save my sound** for a standalone backup.

## Rebuild

Use CMake, Visual Studio 2022 x64 and Steinberg VST3 SDK 3.8.1 at commit
`3cdf9ca5d1f5b1b21e0a86832aa4abe55607bd96` with its submodules.
From the source repository, with the SDK in the adjacent workspace's work folder,
run these commands. The exporter is only necessary after editing factory sources.

```powershell
python -B native/tests/export_circles.py
cmake -S native/vst3 -B ../../work/vst3-build -G "Visual Studio 17 2022" -A x64 -DMES_VST3_SDK="$PWD/../../work/vst3sdk"
cmake --build ../../work/vst3-build --config Release --parallel 1 --target mes_vst_host_tests mes_session_tests mes_native_tests mes_state_tests validator
ctest --test-dir ../../work/vst3-build/mes-core -C Release --output-on-failure --parallel 1
& ../../work/vst3-build/bin/Release/validator.exe ../../work/vst3-build/VST3/Release/MESNativePreview.vst3
& ../../work/vst3-build/Release/mes_vst_host_tests.exe ../../work/vst3-build/VST3/Release/MESNativePreview.vst3/Contents/x86_64-win/MESNativePreview.vst3 ../../work/native60-editor.png
python -B native/tests/compare_session.py ../../work/vst3-build/mes-core/Release/mes_session_tests.exe ../../work/native60-fixtures
python -B native/tests/verify_preset_bank.py ../../work/vst3-build/Release/mes_vst_host_tests.exe ../../work/vst3-build/VST3/Release/MESNativePreview.vst3/Contents/x86_64-win/MESNativePreview.vst3 ../../work/new-verified-preset-bank
```

Code is MIT licensed. Artwork and branding have separate Pantheon terms.
The 35 prepared harp and pizzicato zones use CC0 recordings from Versilian
Studios Chamber Orchestra 2 Community Edition. The distribution includes
sample sources, their license and the Steinberg SDK license.
