# MES Native Preview 0.3.0 for Windows x64

The standalone 0.61 package includes a separate Windows VST3 preview in Extras.
The plugin adds 75 stereo recordings to the existing 35 string samples.
Four hybrid leads bring the totals to 27 lead instruments, 23 partner voices,
23 starting sounds and 21 automatable parameters. Morph changes the balance
while a note is held. Previous native project states and automation IDs remain
supported. A new hybrid preset requires the 0.3 plugin.

All 47 Steinberg checks and three native test executables passed. Four
hybrid instruments at seven pitches each were compared to the standalone
with a maximum dry absolute error below 0.000000008. The release DLL and
Steinberg SDK host round-tripped 26 exported VST3 presets, including all
eight Horizons patches. The host ran on a hidden desktop with no devices.

The native implementation uses the same recordings and translated DSP.
The complete standalone effects, player model and song workspace remain
separate. Installation, actual Cakewalk projects, hardware and listening
still need testing. See the [native guide](native/vst3/README.md).

## Previous preview 0.2.0

The 0.60 standalone distribution includes an optional Windows VST3 instrument.
The native C++ audio engine uses the standalone's instrument definitions,
recordings and translated DSP algorithms. Python and Tk remain outside the
host callback. This is a separate implementation with a smaller editor.

The new preview has 23 instruments, 19 starting sounds, eight band grooves,
arpeggiation, tempo delay, a one-bar reply, sustain and pitch bend. There are
20 automatable parameters, a stereo main output and optional stereo outputs
for bass, chords and drums. It supports 32-bit and 64-bit host buffers from
44.1 to 192 kHz, up to 16,384 frames, host tempo and beat position, and
recall of previous native 0.1 project state. Active notes and tails are transient.

Standalone **Band mixer** exports a compatible VST3 preset. All 18 band
factory patches match the native control table. A test host loaded all 18
presets through Steinberg's preset API, checked their instrument selections
and all 20 parameters and restored the project state byte for byte.
Steinberg's validator passed all 47 checks. At C4 the maximum absolute
difference across 23 dry standalone and native voice probes was below 0.000004.
These checks cover specific inputs and exclude full wet performance parity.

The full adaptive accompaniment, learning, complete pedal chains, standalone
mixer, retrospective capture and timeline remain standalone features. The
portable build includes an optional admin installer. Program Files installation,
Cakewalk and physical listening have not been verified for 0.2. See the
[native guide](native/vst3/README.md) for building, installation and rollback.

## Historical assessment for the first preview

Checkpoint: `checkpoint/pre-vst3-0.6.0`, commit
`73692ff7e7bfce3ee5ab2ac2e3546cf7b3198298`. A complete Git recovery bundle is
saved alongside the source folder as `MES-pre-VST3-0.6.0.bundle`.

At the initial inspection, no MES VST3 implementation existed. The native CMake project built only a static
marimba library and regression executable. There is no VST factory, processor,
controller, editor adapter, or MES VST3 bundle in the checked installation folder.

The standalone uses Python/NumPy synthesis at 48 kHz, Tk controls, and separate
Windows audio/MIDI backends. Python rendering allocates arrays and its runtime
uses locks. It cannot simply become the host realtime callback.

The C++ marimba core has fixed voices, sample-offset events, six stable parameter
IDs, host-rate preparation, allocation-free processing, and validated parameter
state. It is not currently used by the standalone. Other voices, effects,
arpeggiation and learning remain Python implementations.

Required implementation boundaries:

1. Complete the host-neutral native DSP and provide a narrow native binding for
   the standalone, retaining the Python renderer as a reference and recovery path.
2. Add VST3 processor/controller, sample-accurate MIDI/automation handling,
   validated complete state, and bounded event processing. Audio processing must
   never call Python, Tk, devices, files, locks or allocation APIs.
3. Preserve the MES pedal design through a GUI-thread editor integration. The
   existing Tk application is not currently a host-embeddable VST editor.
4. Build x64 with the existing MSVC/CMake tools, run Steinberg's validator and
   numerical/state/automation tests, then test Cakewalk with desktop access.
5. Install only the validated MES bundle in the requested VST3 directory,
   retaining any prior MES installation for rollback.

The owner subsequently authorized downloads. The official Steinberg SDK and
validator were obtained from https://github.com/steinbergmedia/vst3sdk without
an installer, paid service or credentials. An x64 marimba preview was built and
passed 47 validator tests; DSP and concurrent-state tests passed too. See
`native/vst3/README.md` for the exact implemented subset and missing integration.

The requested full MES VST3 is not complete. The preview has a generic host
editor, six parameters, and native marimba only. Standalone still uses Python.
Program Files installation was attempted but denied by Windows permissions;
the output package contains an administrator-run installer for later use.
Existing standalone files and approved Pantheon references remain intact.
Cakewalk/editor/listening checks remain deferred under the desktop restriction.
