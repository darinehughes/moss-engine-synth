# MESI native DSP

The VST3 preview uses the 27-voice C++17 library, sample-clock session and
project state in this folder. [Read the current scope, Cakewalk guide and
build instructions](vst3/README.md). The standalone renders in Python. The
same 110 stereo recordings supply both implementations, including the 75
Horizons zones. See tests/compare_session.py and tests/compare_horizons.py
for dry comparisons, including live Morph changes on held notes.

## Original marimba core

The following describes the original six-parameter API retained in the
library for compatibility and reference testing.

## Implemented

- Six validated parameters: attack, decay, brightness, mallet, room, output.
- Original five wooden modes, rapidly damped upper modes, soft body transient,
  fixed -3 dB trim, and 71/139/251 ms room taps. No shimmer or vibrato.
- Sixteen fixed voice slots, MIDI 36–96, velocity, channel sustain, smooth 200 ms
  releases, 5 ms voice stealing, retrigger handling, and Panic.
- Host-supplied planar float32 stereo buffers and ordered sample-offset events.
- Sample-rate preparation from 44.1–192 kHz, with 44.1/48/96 kHz covered by tests.
- A conservative -18 dB default output level and a -6 dB final peak ceiling.
- Portable, validated 56-byte versioned parameter state.

`prepare()` allocates bounded room storage while processing is stopped. The
owner serializes all instance calls. `process()`, note operations, parameter
updates, and Panic use no C++ heap allocation, mutex, file, GUI, or device API.
The console harness instruments C++ allocation calls during a populated render.
This is evidence for these code paths, not a hard realtime guarantee for every
compiler, C runtime, or future host.

The maximum host block is 16,384 frames and maximum event count is 1,024.
Events must already be sorted by offset. An offset equal to the block length
applies after its last sample. Zero-frame blocks can flush events without audio
buffers. Invalid event structure is rejected before applying any event; writable
outputs are silenced. Unsupported pitches and malformed MIDI values are ignored.
Bad preparation or invalid buffer pointers return `false` without writing them.

Timbre parameters are captured at note onset. Room and output changes ramp over
20 ms. The state chunk contains only parameter values; it does not serialize held
notes, pedals, voices, room history, device choices, or the Python pipeline model.
State layout: `MESM`, little-endian uint32 version 1, then six little-endian
IEEE-754 binary64 values in the parameter order above. Unknown versions, wrong
sizes, non-finite values, and out-of-range values are rejected atomically.

## Quiet build and tests

From the chat workspace directory (the directory containing `outputs` and
`work`), using the existing Windows toolchain:

```powershell
cmake -S "outputs/Moss Engine Synth/native" -B work/native-build -G "Visual Studio 17 2022" -A x64
cmake --build work/native-build --config Release --parallel 1
ctest --test-dir work/native-build -C Release --output-on-failure --parallel 1
python "outputs/Moss Engine Synth/native/tests/compare_python.py" "work/native-build/Release/mes_native_tests.exe" work/native-fixtures
```

The Python comparison uses already-installed NumPy, limits numerical thread
pools to one, and writes raw test fixtures plus `comparison.json` under `work`.
It does not play them. No SDK download, installer, device enumeration, or visible
application window is involved. Build outputs stay outside the source tree.

The initial Windows validation used MSVC 19.44.35227, Windows SDK 10.0.26100.0,
and CMake 4.1.2. Console tests cover sample-offset timing, exact render equality
across 127/240/480/960-frame blocks, host-rate pitch/release timing, sustain,
retrigger/stealing, panic, bounded output, state validation, and allocation checks.

At 48 kHz, the first 24,000 samples of C2, dry C4, room C4, and C7 at velocity 72
were compared with the existing Python realtime marimba. The observed maximum
absolute error was **9.32e-9**; RMS error was at most **1.36e-9**. The regression
limits are 2e-7 maximum error and 2e-8 RMS. Native/Python sample-exact equivalence
is not claimed: scalar C++ and NumPy math implementations can differ slightly.

## Provenance

The formulas and factory values come from the owner-approved source already
archived in this separate application. Pantheon files were not edited.

| Read-only source | SHA-256 |
| --- | --- |
| `../reference/original_dsp.py` | `2258c8d3e654f756ce544de44d80cf3a1e194c10dd1d71f0222c1ee500c06e0a` |
| `../reference/preset.json` | `02e92d5b3efc78eb1123dc5e18f0c08ed1426e2fa08b928c831ea2c377d22497` |
| `../synth_workshop/realtime.py` | `f882384086c3f023a9a251724fc987ca48d1ea3e8eb7a7eca2a3368c2a9ec86c` |

The archived preset identifies Pantheon source commit `0269844` and approval on
29 November 2026. The native work ports the marimba section and its existing
MES realtime voice semantics; it uses no third-party instrument or sample pack.

## Future VST3 adapter

No VST3 SDK or JUCE source was found in the checked plausible SDK locations on
this workstation. The compiler prerequisites are available. A later adapter can
map host sample-rate setup and planar audio buffers to this core, feed ordered
sample-offset events, expose stable parameter IDs, and bridge component state.
Steinberg documents those responsibilities in its
[audio processor interface](https://steinbergmedia.github.io/vst3_doc/vstinterfaces/classSteinberg_1_1Vst_1_1IAudioProcessor.html),
[event structure](https://steinbergmedia.github.io/vst3_doc/vstinterfaces/structSteinberg_1_1Vst_1_1Event.html),
and [component state interface](https://steinbergmedia.github.io/vst3_doc/vstinterfaces/classSteinberg_1_1Vst_1_1IComponent.html).
The [official SDK repository](https://github.com/steinbergmedia/vst3sdk) provides
the real plug-in interfaces, build support, examples, and validator.

The present core covers only wooden marimba. Remaining ports include the other
three instruments, deep effects, arp/transport handling, and generative control.
Before a host adapter ships it also needs VST note-ID overlap semantics, host
parameter automation/state synchronization, event-capacity handling, bus/tail
reporting, the SDK validator, and actual DAW compatibility checks. No `.vst3`
binary, host compatibility claim, or installer is produced by this foundation.
