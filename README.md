# Moss Engine Synth (MES)

**Powered by MOSS!** Make a little musical mess.

A standalone synth with a single floor-pedal interface and the original sounds
created for Pantheon. Choose a voice, play, press Make Awesome, and save the
whole sound. It runs independently of the game.

## New in 0.18.0

The full board now shares Pantheon nameplates and clearer spacing. **Hearth
Workshop**, **Voyager's Chart**, **Hearth Companion**, **Night Lens** and
**Listening Gate** keep the usual Sound, Sequence, Duet, Generative and MIDI
shortcuts. **Drowned Horizon** replaces the Deep Sea Space reverb name. Factory
voices, sounds, patterns, FX recipes and atmosphere scenes have lore-linked
display names, with unchanged stored settings. There is one prediction switch
in Night Lens; the keyboard and Stop stay fixed. See the
[UI and name-change guide](PANTHEON-UI-0.18.0.md).

## New in 0.17.0

**The Broken Choir** adds seven synthesized drum pads and a graphical velocity
grid. Six lore-linked rhythms span 4/4, 3/4, 6/8, 5/4 and 7/8. **Play Together**
starts drums and the melodic sequencer on one downbeat; Duet can accompany that
melody. Save Sound keeps the complete setup. Drum and combined WAV exports plus
percussion MIDI export are included. See [the drum guide](BROKEN-CHOIR-0.17.0.md)
and [the names' Pantheon connections](LORE-NAMES.md).

## New in 0.16.0

**Mamajuloosa's Pressure Cooker** adds stereo compression before the other FX.
Use **FX** to reach its large Threshold and Ratio knobs, attack/release, knee,
makeup gain, parallel mix and bypass footswitch. Try **Hearth Simmer**, **Mamalosa's
Dream** or **Bloodclaatt Comp**. A live reduction readout shows the squeeze.
Old sounds retain compressor bypass. Save Sound and Save FX include its settings.
See [the compressor guide](PRESSURE-COOKER-0.16.0.md) for use and lore connections.

## New in 0.15.0

One scrolling pedalboard now holds every control. The top buttons jump to a
section; the keyboard, BPM, arp toggle and Stop stay visible. Scroll below the
main pedal to **Moss Fuzz**, **Bram's Breakfast** (tremolo), **Angler's Delay** and
**Deep Sea Space**. Each has its own knobs, finish and bypass footswitch.
**PitGoat Drive!** is a stronger recipe inside Moss Fuzz.

The sequence library adds twelve phrases to the recoverable original, with
**4/4, 3/4, 6/8, 5/4 and 7/8** meters, correctly sized grids and MIDI signatures.
Try Sequence > Lantern Waltz / 3/4 > Load pattern > Play Sequence. Loading is
silent and undoable; while playing, changes wait for the next loop. Duet's
chords and bass follow the meter when Follow is Sequencer. See the
[pattern and pedal guide](PATTERNS-PEDALBOARD-0.15.0.md).

## New in 0.14.0

Duet now explicitly follows **My playing** or **Sequencer**. Choose Sequencer and
press Play Sequence to hear it accompany your drawn pattern. The Duet panel shows
the source note, partner notes, chord and bass. **Lead only / Partner only / Together**
let you hear its contribution while the performance continues.

Three guided examples demonstrate a second melody, chords and bass, and a prepared
prediction model that changes the harmony of the same repeated note. Click **Play
this example**, adjust controls while it loops, then **Restore my sound**.
Active key/voice/mode edits resume the part without another keypress. Prediction
no longer enables the arp when Duet is active. See [release notes](DUET-EXPLAINER-0.14.0.md).

## New in 0.13.0

**Duet / Chords & bass** adds sustained triads and a separate warm bass beneath your
melody. Recent human notes and the learned forecast guide the next chord; you
choose the key and scale. Try **Lantern Ensemble** or **Midnight Ensemble** from
the Sound Library (27 factory sounds). Countermelody is still available.

**Sequence** now opens a graphical piano roll: click, drag, erase, edit velocity,
undo/redo and watch the playhead. It remains a 16-step, one-note-per-step pattern.
Editing is silent; Play Sequence starts it. Existing patterns and exports work.
See [release notes](GRAPHICAL-BACKING-0.13.0.md) for use, compatibility and limits.

## The pedal

**Tone**, **Space**, **Motion**, and **Level** are the four main knobs. Tone changes
instrument brightness; Space sets the reverb amount; Motion sets the echo amount;
Level controls output. Drag a knob up/down, use its arrow keys, or scroll over it.
Tone changes apply to new notes. Space and Motion enable the effect return when
adjusted; Level stays conservative.

**Make Awesome** chooses a complete spatial treatment from your recent playing.
Press again for another take. Compare the original effects with your chosen take,
use FX bypass for the dry instrument, and Save Sound to keep the entire setup.
**Awesome mix** fades the chosen treatment from Dry to Full while keeping its
echo timing and pattern fixed. Compare remains a separate exact Original FX
recall. Mix changes while comparing Original adjust your next Awesome audition.
Save Sound also keeps a local copy in **Saved Sound** for quick recall; the
instrument-only preset shelf is in Edit / Sound.
Stop / Escape clears notes and tails and keeps MIDI ready for your next note.

Voice and theme stay at the top; piano, arp and tempo stay at the bottom.
Scroll for all controls, or use **Edit**, **FX**, **Generative**, **Sequence**,
**Drums**, **Duet** and **MIDI** as section shortcuts. **Pedal** returns to the top.
Themes change the main finish; the branded FX retain their own colors.

## Inside the workshop

- Seven instruments: approved wooden marimba, soft keys, glass, warm pad, plucked strings, bass and reed.
- Pantheon, Moss, and Deep Sea visual themes using bundled Pantheon artwork.
- Attack, decay, overtone brightness, mallet body, room, and output controls.
- A clickable keyboard, chord previews, and a short original phrase.
- Named JSON presets and recoverable factory defaults.
- 48 kHz stereo WAV export and an editable MIDI note guide.
- USB MIDI input with velocity, sustain, channel selection, and MIDI Learn.
- A sample-clock arpeggiator with tempo, step division, direction, octaves, and latch.
- Optional Deep Sea reverb, delay, echo low-pass, and gentle noise-cut controls.
- A Generative panel with adaptive effects, a predictive arp, and reversible Make Awesome.
- Save/load the complete sound pipeline, including the learned interval/rhythm model.
- Explicit playback and an always-visible Stop control. No autoplay.

The wooden marimba preserves the approved rapidly damped upper modes, soft
mallet/body transient, dry room taps, and fixed −3 dB performance trim. Its raw
factory output matches the archived original DSP sample for sample at the
tested notes. The workshop adds a conservative master level.

## Run

Version 0.16.0 has a **Windows x64 portable preview** with a native MES EXE
and its own Python dependencies. Extract the entire portable ZIP and launch
`Moss Engine Synth.exe`; keep `app/` and `runtime/` beside it. The recipient's
presets live in `user_presets/` beside the EXE, and no owner presets/device
preferences are included. This is a development preview with headless checks,
not a VST or installer. See [portable packaging](packaging/README.md).

For the source workshop:

Use Windows Python with NumPy, SoundFile, Pillow, Tkinter, and winsound available.
See [requirements.txt](requirements.txt) and the [full guide](README.txt).

```powershell
python mes.py
```

You can also run `Launch MES.cmd`. The new moss M/leaf icon identifies the app
window. On this workstation, `Moss Engine Synth.lnk` opens MES with that icon
and no console window. After moving the folder or on another PC, run
`Create MES Shortcut.cmd` to make a new local shortcut using the installed Python.
It writes beside MES, not to your Desktop or Start menu. The ZIP includes the
creator, not a shortcut tied to this workstation. MIDI reconnects automatically; sound requires
incoming MIDI notes or an explicit key/Play action.
With Auto connect On, mouse previews and MIDI share the selected live output,
including a MOTU endpoint exposed by its driver. With Auto connect Off and no
live stream, ordinary previews use the Windows default output. MES does not
change system audio settings.

## Play with USB MIDI

1. Restart MES to load this version. It reconnects to the last-used MIDI input
   and output, or the first available input and Windows default output. If the
   controller is not ready, Auto connect retries every three seconds.
2. To change devices, open **Edit / MIDI**, Stop, then Refresh, choose the
   input/output, then Connect MIDI. During a connected session, changing the
   device or audio engine reconnects automatically when Auto connect is On.
   With Auto connect Off, connections remain manual.
3. Play notes. Velocity and sustain (CC64) work; the channel selector defaults to All.
4. For a knob, select a parameter under **MIDI LEARN**, click **Learn**, and move it.

Mappings save locally under `user_presets/midi/controls.json`. Sustain and
channel-mode controls are reserved. The supported note range is C2-C7 (MIDI
36-96). Timbre edits apply to new notes; room and
output level change smoothly during held notes. Stop / Escape disconnects MIDI,
closes the audio stream, and clears voices, sustain, arp latch, and effects tails.
Stop cancels automatic retries. Play, switching Arpeggiator from Off to On, or
explicitly selecting Auto connect On resumes automatic connection; Connect MIDI
also works. Editing tempo or other arp settings after Stop does not reconnect.
Silent mode never auto-connects. A mouse preview started before MIDI connects
keeps playing while the controller is attached to the same live stream.

Live audio now defaults to **WASAPI (shared)** at 48 kHz, using Windows audio
events and the endpoint's native buffer size. It shares the output with other
applications and does not change the default device, sample-rate settings, or
system volume. MIDI input still uses WinMM. No additional package is required.

**WinMM (compatibility)** remains available with Stable (85 ms), Responsive
(32 ms), and Extra buffer (171 ms) queues. These buffer choices apply only to
WinMM. Both backends fill their initial buffers before starting playback.
Neither is native ASIO.

### If keys feel delayed

Use **WASAPI (shared)** and reconnect MIDI. The stream status reports its actual
buffer capacity; the audio engine chooses this size, so the WinMM buffer selector
is disabled. The backend and device choice are remembered on future launches.
Buffer duration is not measured key-to-speaker latency: the MIDI device, driver,
output path, and instrument attack also contribute to the response you hear.

### If connecting MIDI causes crackling

Restart MES after updating to test WASAPI. If it is unavailable or crackles,
select **WinMM (compatibility)** with **Stable (85 ms)** and reconnect. Extra
buffer (171 ms) is available if needed, with more playing delay. The stream status
shows signal peak, empty-queue observations, and late renders. **Save audio
report** writes these counters, output-guard counts, and settings locally, without
recording audio. An empty-queue observation is not a measured audible dropout.

Version 0.2.1 fixes a reproduced startup/queue-starvation weakness and a separate
expired-room-buffer issue. Quiet generated samples were below clipping in tests;
the owner reported clean sound with Stable, but noticeable playing delay.
Responsive (32 ms) felt quicker and brought the crackling back, including mouse
notes while the live stream was connected. Disconnected mouse previews were clean.
WASAPI was added in response; its hardware compatibility and listening result
still need checking.

Implementation references: Microsoft's [MIDI input API](https://learn.microsoft.com/windows/win32/api/mmeapi/nf-mmeapi-midiinopen)
and [audio buffer format](https://learn.microsoft.com/windows/win32/api/mmeapi/ns-mmeapi-wavehdr),
plus [WASAPI event-driven initialization](https://learn.microsoft.com/windows/win32/api/audioclient/nf-audioclient-iaudioclient-initialize)
and [buffer padding](https://learn.microsoft.com/windows/win32/api/audioclient/nf-audioclient-iaudioclient-getcurrentpadding).

## Arpeggiator and Deep Sea

The arp toggle and BPM sit on the pedal. Turn it **On**; open **Edit / Generative**
for quarter/eighth/sixteenth steps, direction, one to three octaves, and latch. Hold MIDI
notes; there is no separate Play action for MIDI. Latch On keeps the pattern
going after release. The chord dropdown applies to mouse previews; MIDI uses the
notes you hold. Click a keyboard key / Play selection to use the selected chord or
phrase's pitches. Gate defaults to 65%. WAV/MIDI exports capture two bars; WAV includes
release and effect tails. MIDI contains notes and timing, not the sound effects.

Theme changes are visual only. The **Edit / Effects** settings start in Bypass. Click **Deep Sea preset** to explore long reverb, stereo echoes, feedback,
low-pass tone, and noise cut. The noise cut softly gates quiet effect input; it
is not a recording denoiser. **Dry / clear tails** bypasses the extra effects.
Instrument room remains independent. FX settings save/load separately from
instrument presets. **Restore approved wooden marimba** also bypasses Deep Sea FX.

## Generative and Make Awesome

**Make Awesome** is the central footswitch. Play a few notes, try a treatment,
compare its effects with your starting sound, and Save Sound when you like it.
The current treatment stays in the pedal display. Detailed controls are in
**Edit / Generative**. Both adaptive and predictive modes start Off. Everything
runs locally; there are no accounts, downloads, recordings, or service calls.

- **Adaptive FX** gently changes reverb, delay, tone and optionally feedback in
  response to recent note density, velocity and register. Sparse playing gets
  more space; busy playing gets tighter. **FX influence** controls the amount.
  The Deep Sea knobs remain your base values; the panel shows the effective
  values. Lock any of these four parameters; feedback is locked by default.
- **Predictive Arp** turns the arp on. Play a short sequence to teach it interval
  and rhythm tendencies, then hold a chord to hear variations using only those
  notes and the selected octaves. It uses normal arpeggiation until it has at
  least four learned transitions. **Prediction influence** blends predicted
  steps with the normal pattern; **Surprise** adds variety. It cannot start a
  performance without held, latched or explicitly previewed notes.
- **Make Awesome** chooses a treatment from recent note density, velocity and
  register. **Moss Bloom** gives warm long space with overlapping stereo cascades;
  **Prism Pulse** combines a tight bright room with dotted-eighth ping-pong echoes;
  **Deep Drift** carries slow echoes across dark eight-second space;
  **Orbit** adds an interlocking triplet pattern across six stereo tap positions.
  Timing follows BPM when clicked (base delay up to 900 ms; spatial taps up to
  three times that). Click again to explore another take.
  Variations start from one original, so effects do not accumulate each click.
  No recent playing is needed: the first take starts with Moss Bloom.
- **Original FX / Awesome FX** switches between your starting effects and
  the chosen take while you play. **Undo** returns to the starting settings and
  clears the comparison. A manual FX or generative-control edit starts a new
  experiment. Save Sound captures the side you are currently hearing.
  Reverb locks protect decay; delay locks protect timing and the stereo pattern. Make Awesome
  leaves the instrument and output controls alone, enables adaptive FX and, if
  the arp is on, gives its learned predictions a fresh seed. These are curated
  treatments guided by playing, not a subjective quality detector.
- **Freeze learning** preserves the learned interval/rhythm distribution while
  you keep playing; Adaptive FX still follows current activity. **Clear learning**
  starts a fresh model. Learning depth shows accumulated evidence, not a musical
  quality score. This is a small statistical learner, not a cloud music model.

Turning Adaptive FX on or clicking Make Awesome enables the effect rack.
You can still bypass it with **Dry / clear tails**. Stop clears held notes,
tails and recent adaptive influence, but retains learned memory. **Restore
approved wooden marimba** also clears learning, disables both generative modes,
turns arp/latch off and restores the protected instrument.

## Save the whole pipeline

Use **Save Sound...** on the pedal or **Save Pipeline...** in Edit / Generative and choose a name
in the save dialog. The current treatment supplies a suggested filename.
One portable JSON file contains the instrument and output level, original room,
all Deep Sea FX settings and bypass, BPM/arp/gate/latch, generative controls,
parameter locks, seed and learned interval/rhythm statistics. **Load Sound...**
restores them together. Instrument-only Save and FX-only Save remain available.

Save Sound writes the chosen JSON file and a quick-recall copy under
`user_presets/sounds/`. Selecting it from Saved Sound restores the complete
pipeline. Saving the same sound name updates that library entry; different names
stay separate. If the local copy fails, the chosen external file remains saved.
The saved snapshot includes the currently auditioned Awesome mix or Original FX
side. Loading recalls those settings as a new starting point; the temporary
comparison history and Mix slider session are not stored.

New pipeline and FX files use version 2. Complete version 1 files remain readable
and get zero stereo motion, preserving their classic echo. The new Stereo motion
and Echo pattern controls are available in Edit / Effects. The spatial returns
use fixed taps and smooth changes; they do not pitch-shift the approved instrument.

Recall starts with clean notes and effect buffers. An already connected Auto On
MIDI session reconnects; a stopped session stays stopped. Device names, MIDI CC
assignments, theme, current held notes and delay/reverb audio are not part of a
sound preset. The saved routing is the existing instrument -> room -> Deep Sea
chain. Base FX and the learned model are recovered; transient adaptive movement
resumes from new playing. This is not an editable pedal-order graph yet.

An optional [Moss current pipeline](pipeline_presets/Moss-current.json) includes
a small original learned pattern and restrained effects. Load it explicitly,
then play or hold a chord; it is never loaded automatically.

WAV/MIDI arp export freezes the current prediction plan into two bars. WAV also
uses the current effective FX values and adds tails. This captures a preview,
not a recording of an evolving live performance. MIDI carries notes and timing;
save the pipeline alongside it to retain the sound.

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

Version 0.2 adds a buffered live synth, MIDI input, arpeggiation, and Deep Sea
effects. All automated device tests use simulated drivers; the development agent
did not open hardware. The owner has tried USB MIDI and reports that the 0.2.1
crackling issue appears fixed with Stable WinMM buffering, but returns at 32 ms.
WASAPI listening acceptance, measured latency, broader controller compatibility,
and extended listening checks remain pending. This is not yet a self-contained
installer or VST.
The original factory/offline renderer remains unchanged. The original 0.1.0
checks are retained in [VERIFICATION.json](VERIFICATION.json).
Version 0.2.2 repairs skipped automatic MIDI connection, including early previews,
late controllers, and reconnection after device changes. Version 0.3.0 adds local
adaptive effects, predictive arpeggiation, Make Awesome/Undo, and full pipeline
presets. Version 0.3.1 expands Make Awesome to four tempo-linked treatments,
adds immediate comparison and keyboard-side patch controls, and gives MES its
own icon and local shortcut. Latest headless validation is recorded in
[VERIFICATION-0.3.1.json](VERIFICATION-0.3.1.json); the new panel and sound changes
still need the owner's GUI and listening checks.

Version 0.4.0 adds the isolated portable runtime/native launcher and a separate
C++ marimba foundation with host buffers, sample-offset events, sample-rate
preparation and validated parameter state. The desktop sound engine is unchanged.
The latest checks are in [VERIFICATION-0.4.0.json](VERIFICATION-0.4.0.json).

## Moss Engine family

- **ME — Moss Engine:** shared engine and identity.
- **MES — Moss Engine Synth:** this instrument workshop.
- **MEE — Moss Engine Effects:** future effects and pedal ideas.

The [roadmap](ROADMAP.txt) captures player distribution, a future VST instrument,
and MEE pedals. DSP, presets, MIDI routing, native I/O, effects, and UI remain
separate. Live rendering uses bounded blocks and voices; Python/NumPy and the
native audio adapters are not a hard realtime VST callback implementation.
The [native foundation](native/README.md) now ports the approved wooden voice
and tests it numerically against Python. It is not yet a VST3 adapter and does
not yet include the other instruments, FX, arp or generative model.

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
