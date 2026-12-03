# Get MESI / the listening band — 0.49.0

Choose a preset, play a phrase, and explore **GET MESI** below the preset browser.
Move from **Hearth** through **Wander** and **Wild** to **Otherworldly**:
more space, movement, dream trails and adventurous accompaniment.
**Back home** restores the settings where this journey began.

The starting point is your chosen sound, not a generic dry preset. The journey
leaves your lead instrument, key, tempo, echo timing, compressor and output levels
alone. It respects the existing effect locks. A solo preset stays solo; a
Song Garden's existing partner grows more active. Turning it never starts music.

Save my sound saves the actual resulting effect, generative and companion
settings. Loading that sound makes it the new Hearth. Manual sound edits begin
a new journey; Back home does not undo those later edits. The journey's slider
position and original return point are session controls, not new preset fields.
Keep That! still captures the actual audio and MIDI performance.

## The band learns a riff

Song Gardens now recognize repeating note shapes as well as rhythmic confidence.
Play a two-to-eight-note figure several times. Repeated timing and pitch shape
are both required; a regular beat alone is not called a learned melody.
Transposed repetitions are recognized. Chords count as single gestures.

The band uses a recognized riff as additional harmonic evidence, borrows its
contour for optional figures, and can develop it into an invitation when you
leave a gap. The pinned listening cue distinguishes learning, following, lifting
and offering an idea. The core drum groove still supports busy playing.
Your next phrase interrupts an invitation; STOP / fade and Esc retain their
existing behavior.

This is bounded musical pattern recognition, not a cloud model or a claim to
understand a musician's intent. It follows the selected input source: your keys
or the sequencer. Generated accompaniment never trains itself. Riff memory is
temporary and clears on Stop; the existing learned model keeps its own semantics.

## Recovery and validation

Checkpoint: `checkpoint/pre-listening-band-0.49.0`.
The 0.48.0 portable folder is preserved. Preset schemas and the 72 authored
performances are unchanged; all 13 synthesis voices retain their DSP.

New regression coverage checks motif evidence, transposition, timing, expiry,
musical influence, partition-independent scheduling, bounded journey mapping,
locks, exact return and pipeline persistence. Private-desktop checks exercise
the actual UI with devices blocked, including live-note survival and save/load.
See `VERIFICATION-0.49.0.json` for completed results.

This update is for the Python standalone. The native VST3 preview was not
changed or reinstalled. Physical MIDI/audio latency, listening quality and
Cakewalk acceptance still need an owner-led session.

Next: explicit Follow me / Take the lead, stronger preset-world identities,
and keeping the buildup and band response together with another-take variations.
