# MES Native Preview 0.1.0

This is a working x64 VST3 **marimba prototype**, not the complete MES product.
It reuses `mes_native_core`, the tested C++ translation of the approved original
marimba. The standalone still uses Python/NumPy; a common source tree is not yet
a shared runtime. Its existing executable and functionality are unchanged.

Implemented: stereo float32 audio, host sample rates 44.1–192 kHz, variable
blocks through 16,384 frames, sample-offset note on/off and six automation
parameters, MIDI CC64 sustain on 16 channels, and six-parameter project state.
Unsupported pitches outside MIDI 36–96 are ignored, matching standalone.
64-bit *Windows binary* does not imply float64 audio-buffer support.

Not implemented: the MES pedal editor (hosts use their generic parameter UI),
soft keys/glass/pad, atmospheric FX, Make Awesome, predictive effects, arp,
complete pipeline JSON import/export, pitch bend, expression, and note-ID-based
polyphonic expression. Factory values are defaults; DAW state restores only
the six marimba controls. Do not use this preview as a substitute for a full
standalone patch. Class IDs and parameter IDs are now reserved for this preview;
a later incompatible product must not silently replace its project identity.

## Audio thread boundary

The processor runs C++ only. Fixed voice and event arrays, prepared room buffers,
bounded event sorting, and lock-free atomic cells are used in `process()`.
There is no Python, Tk, device, file, heap allocation or mutex access in that
callback. State restore uses a coherent mailbox with one bounded read attempt
per block; state serialization may retry only on the non-audio thread.
Overflow of the 1,024-event budget silences the block and clears voices rather
than leaving stuck notes. Timbre changes affect new notes; output and room ramp.

This code review and test coverage are not a guarantee of dropout-free playback
in every DAW. Cakewalk, GUI and listening validation still require desktop access.

## Rebuild

Use the official Steinberg SDK checkout at commit
`3cdf9ca5d1f5b1b21e0a86832aa4abe55607bd96` (SDK 3.8.1), including its submodules.
The SDK is MIT licensed; retain its license in binary distributions.
From the workspace containing `outputs` and `work`:

```powershell
cmake -S "outputs/Moss Engine Synth/native/vst3" -B work/vst3-build -G "Visual Studio 17 2022" -A x64 -DMES_VST3_SDK="$PWD/work/vst3sdk"
cmake --build work/vst3-build --config Release --target MESNativePreview validator mes_native_tests mes_state_tests --parallel 1
ctest --test-dir work/vst3-build/mes-core -C Release --output-on-failure --parallel 1
& ./work/vst3-build/bin/Release/validator.exe ./work/vst3-build/VST3/Release/MESNativePreview.vst3
```

Validation on 2026-11-30: Steinberg validator 47 passed / 0 failed; native DSP
regression and 20,000-restore concurrency test both passed. Float64 audio cases
are reported unsupported by the validator. No audio device was opened.

## Remaining integration

1. Port the remaining voices and effects into the host-neutral engine with
   numerical comparison against the Python reference, then add the standalone
   binding. Preserve the original renderer and saved pipelines as recovery.
2. Port the sample-clock arp and immutable predictive control plans; keep learning
   off the audio callback. Add complete, versioned plugin state and stable IDs.
3. Reproduce the existing MES pedal interface in a host-embeddable editor. Tk's
   application event loop cannot be dropped into a DAW audio plugin unchanged.
4. Validate automation, preset recall, offline bounce, multiple instances,
   tempo/transport, device-independent routing, and GUI lifecycle in Cakewalk.

Installation to Program Files was attempted but denied by Windows ACLs. The
output package includes a fixed-target administrator install script. No UAC
prompt or visible DAW was opened. Rollback of this preview is removal of its
single `MESNativePreview.vst3` bundle while the DAW is closed; standalone recovery
is `checkpoint/pre-vst3-0.6.0` and the adjacent Git bundle.
