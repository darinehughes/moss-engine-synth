# Windows portable preview

The release layout is:

```text
Moss Engine Synth.exe
mes-portable.json
app/                 application code, artwork and original references
runtime/             private Python, NumPy, Pillow, SoundFile and Tcl/Tk
user_presets/        the recipient's data, separate from program files
```

The native launcher uses its own executable directory, a private interpreter,
`-I -B`, and a `python312._pth` file without `import site`. System Python paths,
user packages and `.pth` startup code do not enter the runtime. Python documents
this isolation mechanism in its [Windows module-path guide](https://docs.python.org/3.12/using/windows.html#finding-modules).
Tcl/Tk locations and numerical thread limits are process-local. There is no
installer, registry write or system audio setting change.

Normal launch uses `pythonw.exe`. `--check`, `--help`, and offline export use a
hidden synchronous `python.exe`, return its exit status, and forward captured
stdout/stderr. Relative export paths retain the caller's working directory.
The executable includes the MES icon, a version resource and an as-invoker
manifest; it requests no elevation.

The builder uses the already-installed Windows x64 Python 3.12 runtime. It
copies only explicit application/package directories, includes supplied runtime
licenses, and excludes owner presets, device names, Git data, caches, personal
shortcuts and environment files. It refuses an occupied output directory.

From this repository, with installed MSVC/Windows SDK and Python dependencies:

```powershell
& packaging/windows/build_launcher.ps1 -OutputPath C:/path/to/work/MossLauncher.exe -Version 0.5.1
python packaging/build_portable.py --launcher C:/path/to/work/MossLauncher.exe --output C:/path/to/new-release
```

No dependency installation or download is performed. Keep compiled outputs
outside the source tree. `Create MES Shortcut.cmd` and `Launch MES.cmd` remain
source-workshop conveniences; the portable recipient uses the EXE instead.

The marker is exactly `{"kind":"mes-portable","schema_version":1}`. With the
`app/` layout it places default data at `user_presets/` next to the EXE. An explicit
`--data-dir` overrides this choice. An unwritable folder produces an actionable
error; MES never silently falls back to the home directory or a system folder.

Headless validation covers private module paths, Tcl without Tk windows, WAV/MIDI
exports, poisoned external Python variables, native argument quoting, return
codes and assets. A relocated extracted copy is checked as well. These checks
do not establish clean-machine, native GUI, hardware, or listening acceptance.
The preview is unsigned and has no installer. Source code/artwork public
distribution terms remain undecided. It is not a VST plugin.

The separate [native marimba foundation](../native/README.md) is the first
plugin-facing DSP step. Its test executable is a console regression harness,
not the desktop player or a DAW-loadable instrument.
