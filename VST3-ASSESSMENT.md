# VST3 assessment — 30 November 2026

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
