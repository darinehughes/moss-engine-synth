# Hold a little world beneath your playing

MESI 0.29 adds the **Hearth Lantern**: a soft, held atmosphere made from your
own recent playing. It also adds a complete backup of the song you are arranging,
including its original recordings.

## Hold this space

1. On **Play**, choose a **Soundscape**, then open **Journey / Hold...**.
2. Play a chord and let it bloom for a moment. The Lantern shows when it is ready.
3. Press **Hold this space**. Play a fresh melody above the captured bed.
4. Turn **Bed level** to balance the atmosphere. **Let it go** fades the bed away.

Try a gentle C minor chord—C, E-flat and G—with **Moss Dreamwalk**. Hold its
atmosphere, then play a few higher notes with gaps between them. The captured
layer softens beneath new notes and comes forward when you leave space.
**Journey** can change the fresh sound while the held bed stays as captured.

The Lantern uses short overlapping pieces of the last second of your sound,
softens them, and repeats them at their original pitch. It is a musical texture,
not a chord detector or a new note generator. It cannot create sound from an
empty history, and it never feeds itself back into its recorder or effects.
Its return has a conservative level and shares the existing final peak guard.

**STOP / Escape** clears the bed, notes and tails while leaving MIDI ready.
Loading another complete sound or instrument, bypassing the FX rack, or disconnecting
also clears it. Changing tone or Journey amounts while playing preserves the
captured bed. **Let it go** releases only the bed; fresh notes keep playing.
The transport shows **Space: held**, even when you close the Journey controls.

The button uses an already running live output. It does not open a device,
start notes, or arm a later capture when you have not played enough sound.
For another capture, release the old bed first and play something new.

## Keep the performance

**KEEP THAT!** records the held layer in the performance WAV along with your
notes, effects and companions. **Save my sound** stores the ordinary sound
settings; it does not store or restore the frozen audio. MIDI captures the played
notes, without recreating the held audio layer. No sound or FX format changed.

The download includes **Listening examples / Hearth Lantern**. Two original
12-second WAVs play the same chord and melody, with and without the held bed.
The matching JSON recalls their starting sound. Open a WAV when you want to
listen; nothing plays automatically.

## Back up the whole song

In **Songs & moments**, **Back up this song...** saves the current arrangement
and the full source moments it uses. Repeated parts share one copy of their
recording. Audio stays byte-for-byte identical; trims, repeats and tempo stay
editable. Available MIDI, sound snapshots and moment notes travel with them.
Open a named song first if you want to back up that version.

The ZIP includes a ready-to-use `takes/song-sketch.json`, its referenced Keep
folders, a file-hash manifest, and restoration instructions. It excludes
unrelated moments, other songs, interface preferences and device settings.
Because complete source recordings are preserved, a heavily trimmed song's
backup can be considerably larger than its final WAV.

There is no in-app import button in this release. Restore into a **new empty
data folder or a newly extracted MESI build**, following the ZIP's README.
Keep your existing data folder untouched. The restored working timeline is
ready to open; use **Save as new song** if you also want it on the named shelf.
Continue backing up your entire `user_presets` folder when updating MESI.

## Quiet checks and remaining work

Tests cover capture/release, finite storage, silence rejection, level smoothing,
buffer partitioning, no self-feedback, Stop winning queued commands, retained
MIDI readiness, Keep capture and replay routing. Default factory, instrument,
percussion and duet probes remain sample-exact against 0.28. Audio and exports
use complete stereo sample frames at 48 kHz.

The held-space processor keeps under 1 MB of persistent audio storage. Offline
timing is a useful check, not a hard real-time guarantee for the Python engine.
Actual listening, MIDI/MOTU latency, visible GUI, clean-machine and Cakewalk
acceptance remain deferred. The separate limited VST3 preview is unchanged.

Source recovery checkpoint: `checkpoint/pre-held-space-0.29.0`. Earlier releases
and user recordings remain preserved. Code is MIT; Pantheon artwork and
branding retain their separate terms. Hearth Lantern is MES's musical use of
the existing Pantheon Hearth theme.
