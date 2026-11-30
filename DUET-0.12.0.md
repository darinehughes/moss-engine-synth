# MES 0.12.0 - Duet mode

Open **Duet**, choose **On**, set the **Key** and **Scale** to match your music,
then play a melody on your MIDI keyboard. Your notes play directly in the main
instrument. A separate instrument improvises alongside them, with its own voice
pool, register and level. It starts only after a new human note; loading a sound
or turning the mode on never starts playback.

For an immediate starting point, choose a factory sound in **Sound Library**:

| Sound | Your melody | Partner | Harmony guide |
| --- | --- | --- | --- |
| Wood and Lantern | Wooden marimba | Soft keys below | C major pentatonic |
| Glass and Moss | Glass tones | Moss strings below | C minor pentatonic |
| Reed and Tide | Breathing reed | Sparse warm pad below | C major pentatonic |

The library now has 25 sounds. The original 22 remain available with Duet off.

**Partner voice** chooses the accompaniment instrument. **How busy** sets how
often it enters (zero silences new companion notes). **Adventure** widens its
pitch choices and the influence of learned interval motion. **Partner level**
changes its level relative to the main Level control, which still controls both
parts. **Above/Below** places it around your melody, within the
engine's C2-C7 note range. At the range edges it uses the nearest available notes.
The key and scale constrain the partner, leaving your own notes untouched; there
is no automatic key detection in this version.

The companion uses the main BPM, your latest melody note, a short onset history,
and the existing learner's interval/rhythm prediction plan. It favors scale notes
and consonant distances, makes room during dense passages, and varies between
half, regular and double-length steps when learned predictions are available.
With no learned pattern it can still play a rule-based companion from your first
note. New phrases steer the learned plan. This is a bounded local musical model,
not a cloud model or a claim to understand the entire composition.

Duet turns **Prediction on** and **Arp off** when you enable it in the UI. Enabling
Arp switches Duet off. Disabling Prediction later leaves the rule-based companion
available. Held notes and sustain keep it responding; once no notes are held it
stops starting notes within two beats of the last human onset, then releases its
sound. **Stop / Esc** immediately clears both voices, the sequencer and effect
tails, while keeping connected MIDI available. Fresh notes resume the duet.

Generated partner notes never train the human-performance learner, never release
your melody notes, and cannot keep themselves running. All parts pass through
the current shared FX rack and conservative output guard. The sequence can play
alongside them, but its generated notes do not trigger the partner. Only the
partner's pitch/timing and instrument are separate; there is no separate partner
FX rack in this version.

**Save sound** stores the partner settings together with the instrument, effects,
arp, sequence and learned model. Loading restores settings but clears activity.
Sounds now use pipeline format 6. Versions 1-5 still load with Duet off; older
executables cannot read format 6. Existing files are not rewritten automatically.
Instrument-only saving continues to save the main voice only.

**Export WAV** renders the current note/chord/phrase preview with both instruments
and current effects, using a snapshot of the prediction plan. It is not a
recording of the live performance. The **MIDI export remains the human melody
guide only**; the export status makes this explicit. Live MIDI recording and
separate MIDI tracks for the partner are not implemented. Dedicated sequence
exports retain their existing behavior.

Validation covers direct human notes, independent note-offs, scale/register
bounds, sample-frame timing across different block sizes, sustain and channel
mode messages, silent loading, Stop/restart, mutually exclusive Arp/Duet modes,
versioned save/load, WAV preview and the actual hidden Tk controls/navigation.
Audio renders and a bounded CPU check run without devices or playback. Actual
listening and latency on the owner's hardware remain untested.

Recovery checkpoint: `checkpoint/pre-duet-0.12.0`. Version 0.11.0 remains available.
This is a standalone update; the VST preview is unchanged. The Python/NumPy path
keeps work bounded but is not a hard real-time native plugin implementation.
