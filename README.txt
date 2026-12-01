PERFORMANCE SCENES / 0.22.0

Choose a scene at the top of Hearth Playroom, then play a key. Try Pip Answers:
play three notes and release; the glass partner answers in the gap. Hear this
scene plays a prepared example; Your turn hands it back to your keyboard.
Tone / Space / Motion / Companion shape the actual saved sound. Companion zero
keeps you solo. Answer me waits for gaps; Support me follows your harmony;
Build with me gradually adds bass pickups. STOP / Escape always ends playback.
New complete sounds use schema 13; versions 1-12 load with their old behavior.
See WHAT IS NEW.md for the twelve scenes and remaining acceptance checks.

COMPANION CONTINUATION / 0.21.0

In Hearth Playroom: Meet your duet > Your turn > After input stops > Until Stop.
Play a phrase, then release the keys and let the companion carry on. New notes
steer it again. STOP / Escape always ends it. Short reply remains the default;
1 bar and 4 bars provide finite replies. Full workshop > Duet has the same control.
New complete sounds use schema 12; earlier sounds load with their old behavior.
Code is MIT-licensed; art/branding have separate terms. See LICENSE,
LICENSING.md, PANTHEON-ASSETS.md and WHAT IS NEW.md.

HEARTH PLAYROOM / 0.20.0

New installations open in Hearth Playroom. Press Play a phrase, click the piano,
or try a chord. No MIDI controller is required. Build a groove and Meet your duet
prepare examples silently; press their Play buttons to listen. Your turn lets
the duet follow your own melody. STOP / Escape always clears playback.
Full workshop opens all editors. Switching views keeps your work and remembers
your preferred view. Save my sound keeps settings; audio export is in Workshop.
See WHAT IS NEW.md and WINDOWS-INSTALL.md.

HEARTH PATHS / 0.19.0

Click Start or press F1 for three silent guided setups, full-sound recovery,
current performance status and a direct numeric parameter editor. Drums and
Sequence include text step controls. Text > Larger labels and Finish > High
contrast improve readability. The piano supports Left/Right then Enter/Space.
Screen-reader interoperability remains unverified. See WHAT IS NEW.md and
WINDOWS-INSTALL.md. The executable retains the name Moss Engine Synth.exe.

MOSS ENGINE SYNTHETIC INSTRUMENT (MESI) - 0.19.0
Powered by MOSS!
Make a little musical mess.

PANTHEON PEDALBOARD / 0.18.0

Sound is Hearth Workshop; Sequence is Voyager's Chart; Duet is Hearth Companion;
Generative is Night Lens; MIDI is Listening Gate. Drowned Horizon is the renamed
Deep Sea Space pedal. Factory sounds and patterns have new display names, with
the same stored settings and sound. The shortcut order matches the board and
there is one Note prediction switch in Night Lens. All controls remain on the
scrolling front panel; keyboard and Stop stay fixed. See WHAT IS NEW.md in the
portable folder or PANTHEON-UI-0.18.0.md in the source for the name-change guide.


NEW: THE BROKEN CHOIR DRUM MACHINE

Open Drums, choose Bram's Table / 3/4, Load rhythm, then Play drums. Seven original
percussion pads and six rhythms are named for Pantheon characters and places.
Click steps to toggle, right-click for accents, M to mute a lane. Play Together
starts drums and the melodic sequence on a shared downbeat. Save Sound keeps it
all. Drums WAV / Together WAV / Drums MIDI export your rhythm. Stop remains fixed.
See WHAT IS NEW.md in the portable folder or BROKEN-CHOIR-0.17.0.md in the source.

A standalone Python synth workshop with Pantheon roots. This application lives
entirely in its own folder; it does not load or edit Pantheon worlds, saves,
assets, or the tutorial. No account, network connection, music service, or
credentials are used.

NEW: MAMAJULOOSA'S PRESSURE COOKER

FX now includes a compressor with Threshold, Ratio, attack/release, knee, makeup,
parallel mix, bypass and a live reduction readout. Try Hearth Simmer, Mamalosa's
Dream or Bloodclaatt Comp. Save Sound and Save FX keep it. Old files load bypassed.
See PRESSURE-COOKER-0.16.0.md for details and the names' Pantheon connections.

SCROLLING PEDALBOARD AND PATTERNS

Scroll down from the main pedal to every control, or use the top buttons as
section shortcuts. The keyboard and Stop stay fixed below. Moss Fuzz (including
PitGoat Drive!), Bram's Breakfast tremolo, Angler's Delay and Deep Sea Space each
have a branded enclosure and individual bypass switch. Save Sound keeps the FX.

Sequence includes 13 patterns with 4/4, 3/4, 6/8, 5/4 and 7/8 meters. Try Lantern
Waltz / 3/4 > Load pattern > Play Sequence. Load/edit is silent and undoable.
Duet chords and bass follow this meter when Follow is Sequencer. See
PATTERNS-PEDALBOARD-0.15.0.md for the current guide and compatibility notes.

START WHEN YOU ARE READY

A separate Windows x64 portable preview now includes Moss Engine Synth.exe,
app/, runtime/, and a clean user_presets/ folder. Extract the whole portable ZIP
and launch the EXE. It includes Python dependencies, requires no installation,
and contains none of the owner's presets or remembered devices. This is a
headless-validated development preview; native GUI, hardware and clean-machine
acceptance remain pending. It is not a VST plugin or installer.

On the current Windows workstation, double-click Launch MES.cmd, or run:

    python mes.py

For the new moss M/leaf icon and no console window, use Moss Engine Synth.lnk
on this workstation. After moving the application, run Create MES Shortcut.cmd
to generate a shortcut beside MES using the installed Python. The portable ZIP
includes the creator, not a machine-specific shortcut. Nothing is installed in
the Start menu, Desktop or registry. Launch MES.cmd remains the diagnostic fallback.

MIDI connects automatically to your remembered device (or first available
input and Windows default output). No notes are generated automatically.
Choose an instrument, then use your controller or click a piano key or
Play selection. STOP and Escape stop playback and invalidate pending renders.
Clicking another key replaces the current preview rather than layering windows
or players. Parameter, instrument, and preview changes stop the old preview.
Changing the visual theme preserves the sound.

For a visible editor with playback completely disabled:

    python mes.py --silent

This still opens a window. It was NOT launched while desktop access was reserved.
Use --check for a genuinely headless dependency check.

THE FLOOR PEDAL

One enclosure, four main knobs: Tone (instrument brightness), Space (reverb
amount), Motion (echo amount), and Level (master output). Drag up/down or use
arrow keys; scrolling over a knob adjusts it too. Tone affects new notes.
Space and Motion turn on the effects return when adjusted.

Make Awesome is the central footswitch. Press once for a complete treatment,
again for another take. Compare with the original effects, bypass FX to hear
the dry instrument, or Undo to restore the starting effect controls. Stop and
Escape clear notes/tails and keep MIDI ready. Save Sound / Load Sound
on the pedal keep the entire pipeline, including learned patterns.

Awesome mix fades the chosen treatment from Dry to Full. Echo timing, pattern,
voice and master output stay fixed; only wet strength and adaptive FX influence
scale. Compare separately restores Original FX. While Original is active,
moving Mix prepares the next Awesome audition without changing Original.
Mix at Dry bypasses the extra effects and clears their tails. Cycling Awesome
keeps the mix amount; Undo, factory reset or manual FX edits end that session.

The top buttons scroll to Sound, FX, Generative, Sequence, Duet and MIDI details.
All sections share one board. The theme changes the main finish only.


* Seven instruments: wooden marimba, soft keys, glass, pad, pluck, bass and reed.
* Moss, Pantheon, and Deep Sea visual themes with unchanged Pantheon artwork.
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
* Generative controls: adaptive FX, predictive arp, parameter locks, learning
  freeze, and a reversible Make Awesome button. Both modes start Off.
* Save Pipeline / Load Pipeline recalls the whole instrument/FX/arp setup and
  its learned model in one portable JSON file.

USB MIDI / LIVE SOUND

Restart MES to load this update. Normal GUI launches reconnect to your last-used
MIDI input and sound output. With no saved device, the first available MIDI
input and Windows default output are used. Auto connect can be turned Off.
If the controller is not ready, Auto connect retries every three seconds. An
early mouse preview no longer cancels this; MIDI joins the existing live stream.
Device/audio-engine changes reconnect automatically during an active Auto On
session; with Auto Off they require Connect MIDI.
Live audio defaults to WASAPI (shared); WinMM (compatibility) is available as a
fallback. Backend and device choices are saved. A saved connection from an older
version uses WASAPI initially; its previous WinMM buffer choice is retained.
To change devices, open Edit / MIDI, click Stop, then Refresh, choose your
USB input and sound output, then Connect MIDI. Device names are remembered even
if their enumerated position changes. Silent mode never auto-connects.
If your unit is a USB-to-MIDI interface, connect a keyboard/controller to its input.
Play C2-C7 notes (MIDI 36-96) with velocity and sustain (CC64). Select All or a
specific MIDI channel.
Use MIDI Learn: choose a parameter, click Learn, and move a knob/fader. Learned
controls save in user_presets/midi/controls.json. Sustain and channel-mode
messages cannot be assigned. Cancel learn and Clear mapping are provided.

The live synth renders short blocks with bounded polyphony and continuous voice
state. Room/output change smoothly on held notes; other tone edits affect new
notes. Stop/Escape disconnects devices and clears voices, sustain, arp latch,
pending notes, and effect tails. Stop cancels pending automatic connections.
Play, switching Arpeggiator Off to On, explicitly selecting Auto connect On,
or Connect MIDI resumes. Merely editing tempo or arp settings after Stop does
not restart connection. A failed device cleanup also blocks reconnection until
Stop completes successfully.

ARPEGGIATOR

On the pedal: On/Off and BPM. In Edit / Generative: step division (1/4, 1/8, 1/16),
direction (Up, Down, Up & down, As played), one to three octaves, and latch;
gate defaults to 65%. Hold MIDI notes or click a key / Play selection to use the selected
note, chord, or phrase's pitches. Latch retains released MIDI notes until a new
chord or Stop. Timing uses audio sample frames, not GUI timers. Arp WAV/MIDI
exports capture two bars; WAV adds release/effect tails. MIDI cannot embed FX.

DEEP SEA SPACE

The Deep Sea theme changes colors and artwork only. Sound experiments live in
Edit / Effects: reverb depth and decay, delay amount and time,
feedback, echo low-pass, and noise cut. Click Deep Sea preset to enable its
starting sound, or Dry / clear tails for bypass. The noise cut is a soft gate on
quiet effect excitation; it is not speech or recording denoising. Low-pass
darkens the echoes. Save FX / Load FX store these settings separately from the
instrument's named preset. Restore approved wooden marimba also bypasses this
rack; Reset this instrument changes only that instrument's parameters.

GENERATIVE / MAKE AWESOME

Open Edit / Generative. Adaptive FX gently shapes reverb, echo amount, tone and
optionally feedback from recent note density, velocity and register. Sparse
playing gets more space; dense playing gets tighter. FX influence controls how
far it moves around your base knobs. Effective values appear in the panel while
the knobs stay put. Lock reverb, delay, tone or feedback to preserve that value;
feedback is locked by default. Output level and instrument character are untouched.

Predictive Arp turns arpeggiation on. Play several notes in sequence, then hold
a chord. The model learns interval/rhythm tendencies and chooses variations from
the held/latched notes and selected octaves. It uses the normal arp until at
least four transitions have been learned. Prediction influence mixes predicted
steps with the normal arp; Surprise adds variety. Generated notes never train
the model. This is bounded local statistical learning, with no cloud calls,
model downloads, recordings, account or credentials.

Make Awesome explores four tempo-linked treatments: Moss Bloom (long warm space
and overlapping stereo cascades), Prism Pulse (tight bright room/dotted ping-pong
echoes), Deep Drift (dark eight-second space with slow side-to-side echoes), and
Orbit (triplet echoes across six stereo tap positions).
Recent note density, velocity and register choose the first treatment. No recent
notes starts with Moss Bloom. Click again for another take, always calculated
from your starting settings rather than accumulating effects. Echo time uses
the BPM at the click: base delay is capped at 900 ms; stereo taps can reach
three times that. Fixed taps and smooth transitions avoid pitch-shifting.

Make Awesome, compare, Undo, and Save/Load Sound stay on the pedal.
Play, try, compare, save. The current treatment stays in the display.
Comparison switches settings while you play; Undo restores the starting FX and
generative controls. Manual FX or generative edits start a fresh experiment.
Reverb locks preserve decay; delay locks preserve timing and stereo pattern. The instrument
and output controls remain unchanged. Adaptive FX is enabled and, when the arp
is on, its learned predictions get a fresh seed. No listening-quality judgement
or cloud service is involved. Dry / clear tails still bypasses the effect rack.

Freeze learning preserves the learned distribution; adaptive effects still
respond to current activity. Clear learning starts fresh. Learning depth measures
accumulated evidence, not musical quality. Stop clears notes, tails and recent
influence while retaining learned statistics. Restore approved wooden marimba
clears learning, disables both modes and arp/latch, bypasses Deep Sea effects,
and restores the protected original instrument.

SAVE THE ENTIRE PIPELINE

Use Save Sound on the pedal (or Save Pipeline in Edit / Generative) and name it
in the save dialog. The current treatment supplies a suggested filename.
Saving also keeps a local full-pipeline copy under user_presets/sounds, available
from Saved Sound on the pedal. Same-name saves update that entry. Different
names stay separate. If the quick copy fails, your chosen external file stays
saved. Instrument-only presets now live in Edit / Sound. Recall loads the
auditioned settings as a new starting point, without temporary A/B history.
The JSON stores instrument/output, original room, every Deep Sea control and
bypass, BPM/arp/gate/latch, generative settings, locks, seed and learned interval/
rhythm statistics. Load Pipeline restores everything together. Loading clears
held notes and effect buffers; an already-connected Auto On MIDI session resumes,
while a stopped session stays stopped. The saved name survives loading and saving.

Pipelines use the current fixed instrument -> room -> Deep Sea routing. Device
preferences, MIDI knob mappings, visual themes, held notes and effect-tail audio
remain separate. Base FX and the learned model are recovered; adaptive movement
starts again from fresh playing. This is not an editable pedal-order graph.
Save instrument and Save FX still work independently for smaller presets.
New pipeline and FX documents use version 2. Complete version 1 files load with
Stereo motion at zero, preserving their classic echo. Edit / Effects exposes
Stereo motion and Echo pattern. Invalid or incomplete files leave the sound alone.

pipeline_presets/Moss-current.json is an optional starting pipeline with modest
effects and a small original learned pattern. Load it explicitly, then play.
WAV/MIDI arp exports freeze the current prediction plan into two bars. WAV also
uses the current effective FX values and adds tails; it does not record live
adaptive evolution. Keep the pipeline alongside MIDI to preserve the sound.

The main pedal needs no scrolling. Detailed controls are in the Edit view.
The waveform shows the last render, with 4x visual magnification for quiet audio.
The original offline renderer still supplies regular previews/exports; live
MIDI and arpeggiation use the block engine. This remains a small synth, not a DAW.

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

All synthesis and exports use 48,000 sample frames per second. With Auto connect
On, mouse previews and MIDI share the selected live output. With Auto Off and no
live stream, ordinary preview uses Windows' default output through winsound,
with a temporary stereo 16-bit PCM WAV for broad Windows playback compatibility.
Export stays 24-bit. Live MIDI/arp default to event-driven Windows WASAPI shared
mode with stereo float32 audio at 48 kHz. Windows chooses the endpoint buffer
capacity, which is reported in the interface. MES fills the initial buffer before
starting and renders only the frames that the endpoint has made available.
Other applications can share the output. The WinMM buffer selector is disabled
while WASAPI is selected. There is no exclusive-mode connection or change to
the system default device, device sample-rate setting, or system volume.

WinMM (compatibility) retains reusable stereo 16-bit buffers: Stable queues about
85 ms, Responsive 32 ms, and Extra buffer about 171 ms, plus driver/system latency.
The entire queue is primed while paused before playback begins. Output selection
includes the endpoints exposed by the selected backend, including MOTU outputs
provided by its driver. Neither backend is native ASIO.

The owner reports clean sound with Stable WinMM but noticeable playing delay;
Responsive (32 ms) feels quicker but brings the crackling back (2026-11-29).
WASAPI was added for the next hardware test. Restart and use WASAPI (shared).
If it cannot open or crackles, select WinMM (compatibility), Stable (85 ms), then
Connect MIDI. Extra buffer (171 ms) is also available if needed. Choices are
remembered across launches. Buffer capacity is not measured key-to-speaker
latency; the MIDI device, driver, output path, and instrument attack add delay.

The stream status shows buffer information, signal peak, empty-queue observations,
and late renders. Save audio report exports these counters, output-guard counts,
and settings without recording sound or MIDI performances. An empty-queue
observation is not a measured audible dropout.

PCM sample counts are always calculated in complete frames. The original
pcm_timeline.py is copied intact and its alignment checks are applied to WAV
data. There is no odd-byte silence padding and no FFmpeg dependency.

QUIET COMMANDS

    python mes.py --check
    python -m unittest discover -s tests -v
    python mes.py --phrase --export-wav my-phrase.wav --export-midi my-phrase.mid
    python mes.py --instrument pad --export-wav warm-pad.wav
    python mes.py --arp --phrase --deep-sea-fx --export-wav deep-sea.wav --export-midi deep-sea.mid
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

The original 19 automated headless checks covered DSP fidelity, dry and room
references, control effects, conservative levels, presets, PCM alignment,
WAV readback, MIDI timing, transport cancellation, and mocked UI wiring.
New simulated-driver and block-render tests cover MIDI, sustain, mappings, arp,
Stop, realtime DSP, and Deep Sea effects. The 24-bit dry reference is within one
quantization step; room is within three.
The approved raw marimba is sample-exact to the copied original DSP.

The development agent opened no visible GUI, played no sound, and queried or
changed no audio-device settings. The owner tried USB MIDI independently and
reported clean sound at Stable WinMM buffering but returning crackles at Responsive
on 2026-11-29. WASAPI has headless checks only; listening acceptance, measured
latency, and extended hardware checks remain open.
VERIFICATION.json retains the original 0.1.0 snapshot; VERIFICATION-0.2.0.json
records the initial feature checks; VERIFICATION-0.2.1.json records the streaming
fix and its hardware-validation limits. VERIFICATION-0.2.2.json records repairs
to automatic MIDI connection, preview-first startup, and connection retries.
VERIFICATION-0.3.0.json covers the local learner, predictive note timing,
adaptive FX, pipeline recovery, and Make Awesome/Undo. The new panel has only
headless UI tests; visible layout and listening acceptance remain the owner's
next checks. No desktop access or audio playback was used to prepare this update.
VERIFICATION-0.3.1.json covers stronger distinct treatments, comparison/Undo,
portable pipeline recall, icon assets and mocked startup identity. Synthetic
audio checks measure differences and conservative peaks; listening quality
and the native taskbar/shortcut appearance still need the owner's acceptance.

See ROADMAP.txt for ME / MES / MEE and the future VST direction.
See packaging/README.md for the private runtime/native launcher and safe data paths.
See native/README.md for the compiled C++ marimba foundation and its limitations.
VERIFICATION-0.4.0.json records portable/native checks; the current Python player
still supplies the full MES sound, FX and generative features.
See PROVENANCE.json and art/pantheon-branding-provenance.json for source lineage.

VERSION 0.6.0: ATMOSPHERE AND PREDICTIVE FX
Atmosphere on the pedal offers four scenes. Edit / Effects exposes Bloom wash,
slow wet-only Drift, and input-driven Mist. All start at zero for old sounds.
Edit / Generative: turn Predictive FX On, play a repeated sequence, then inspect
the forecast in the learning status. It estimates an interval and onset from
learned pattern frequency, not a calibrated probability. It eases reverb, delay
and Bloom shortly before the expected onset. Missed forecasts expire. It never
generates notes. Save Sound retains settings and learned counts.
