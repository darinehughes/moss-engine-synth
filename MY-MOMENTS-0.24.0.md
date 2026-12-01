# My moments — MESI 0.24.0

Open **My moments** at the top of MESI, or press **Ctrl+M**. Hearth Memory is a
section of the existing scrolling pedalboard. Browsing and selecting are silent.

## Find and keep a musical idea

1. Play and press **KEEP THAT!** as before. The catalog refreshes after saving.
2. Open **My moments**. Your existing 0.23 recordings appear automatically,
   newest first, with their recording date and duration.
3. Select a moment. Enter a **Moment name** and **Notes / song idea**, then press
   **Save name + notes**. Search matches names, notes and original folder IDs.
4. Press **Replay moment**, Enter on a selected row, or double-click it to listen.
   **STOP / Esc** stops replay; a fresh MIDI or onscreen key returns to live playing.
5. **Recall its sound** loads the original complete sound snapshot without
   playback. **Undo sound recall** returns to the previous setup.

Names and notes are display metadata in `moment.json`. Renaming does not move the
Keep folder or change its WAV, MIDI, sound snapshot or event report. Duplicate
names are allowed; references always use the stable original folder ID.

Replay uses the output selected in MESI's MIDI / Listening Gate. It plays the
recorded mix, so current instrument/FX controls do not alter it. Playback does
not feed back into Keep that! or overwrite the recent live capture. Five-millisecond
edge fades prevent clicks at retrospective cut points; the stored WAV is unchanged.
No device settings are changed. Silent mode prepares replay without playing it.

## Turn moments into a song sketch

Use **Add to sketch**, **Move up**, **Move down**, and **Remove from sketch** to
arrange an order. Add the same moment again to repeat a verse or chorus. Removing
an entry only removes its reference from the sketch; it does not delete the take.

Enter a song name and press **Save song name**. Order edits save automatically to
`user_presets/takes/song-sketch.json`; the working sketch returns next time you
open My moments. There is one working sketch in this version.

**Play sketch** auditions the complete order. **Export song WAV** writes that
order as a 48 kHz / 24-bit stereo WAV, using the same short edge fades as replay.
Exports preserve the recordings' full lengths, including silence and effects
tails. There is no beat matching, time stretching, trimming, layering, or joined
MIDI export yet. The original five-part MIDI files remain in each Keep folder
for editing in a DAW. Sketches support up to 32 entries and ten minutes of audio.

Browsing, loading and saving run on a worker outside the audio thread. Stop also
cancels a replay that is still loading. Closing hides the window and lets an
accepted metadata save or song export finish before exiting. A failed rename or
sketch write leaves the previous saved metadata in place; a failed export keeps
the previous destination file. Errors appear inside the browser.

## Recovery and updates

Copy the **entire user_presets folder**, including `takes`, into a new release.
The library ignores unfinished `.saving` folders. It reports damaged recordings
and missing references without deleting anything. A malformed display-name file
can be repaired by saving a new name. A missing sketch reference stays in the
order so its original Keep folder can be restored later.

The previous executable remains available. Git checkpoint
`checkpoint/pre-moments-0.24.0` marks the prior working source. Factory voices,
effects, Make Awesome, generative features and saved sound formats are unchanged.
No new art, samples, services or dependencies are required.

Validation covers legacy captures, metadata persistence, order/repetition, replay
timing, Stop and MIDI interruption, late-result cancellation, original-file
preservation, export frame counts and isolated portable execution. Tk layout and
actions were checked with withdrawn windows at two text scales and native audio
devices forbidden. Live listening, controller/MOTU acceptance and Cakewalk checks
remain deferred. This is a standalone update; the separate VST3 preview is unchanged.
