# Play something. Keep the best bit. Make a song.

MESI 0.25.0 adds a graphical song timeline and a simpler front page.
The main choices are **Play**, **More controls**, and **Songs & moments**.
Your detailed sound editors and existing keyboard shortcuts remain available.

## Make your first song

1. Play an idea and press **KEEP THAT!**.
2. Open **Songs & moments** at the top, or press **Ctrl+M**. Choose a recording
   and press **Add to song**.
3. Click its part in the timeline. Drag **START** and **END** on the waveform
   below to keep the bit you like. Press **Play this part** to hear the result.
4. Press **Repeat** to play that bit again. Drag parts left or right to change
   their order. They join automatically, so you do not need to manage empty gaps.
5. Press **Play song**, then **Export song WAV** when you want to keep the song.

Nothing plays just because you browse, select, trim, or arrange. **STOP / Esc**
always stops replay; a new MIDI or onscreen note returns you to your instrument.
Editing a part stops song replay so you hear the saved edit next time you press Play.

## Shape the song

- **Split here:** click a point inside a selected part, then split it into pieces.
  Splitting a repeated part preserves all of its material and its total length.
- **Undo edit / Redo:** recover recent edits, including trims, order, repetitions,
  splits and removals. The last 32 edits are available during this session.
- **Zoom in / Zoom out / Fit song:** see a short phrase closely or the whole song.
  The horizontal scrollbar moves along a zoomed song; Shift + wheel also scrolls.
- **Timing details:** optionally type Start and End times, choose 1–16 plays, or
  snap waveform trims to a beat grid. Tempo changes the grid, not playback speed.
- **List view:** an alternative to dragging, with keyboard selection and Move
  left / Move right controls. On the timeline, Left/Right select parts, Enter
  auditions the selection, Delete removes it, and Ctrl+Z / Ctrl+Y undo/redo edits.

Source waveforms show the complete original moment with the chosen section
highlighted. Repeated sections are marked in the song lane, and a playhead shows
where the song or selected part is playing. Display names and notes still help
you find ideas. **Use this sound** brings back a moment's instrument and effects;
**Bring back my sound** restores the previous setup.

## Your recordings stay safe

Edits save automatically and never rewrite the original recordings. **Remove
part** removes it from the song only. Failed saves leave the previous song and
Undo history intact. Playback and WAV export share the same selected sections,
repeat counts and order, with short 5 ms edge fades to avoid clicks.

Existing 0.24 song sketches open as full-length parts. Before the first timeline
save, MESI preserves the old document as
`user_presets/takes/song-sketch-before-timeline.json`. Current edits use version 2
of `song-sketch.json`; the old application cannot read that new format. Keep the
whole `user_presets` folder when updating. Older executable folders are retained.

This remains one continuous song lane, with one working song, up to 32 parts and
ten minutes. Parts can repeat up to 16 times within that limit. There is no layered
multitrack editing, time stretching, gap placement or combined MIDI export yet.
Original MIDI files remain available in each Keep folder. Undo history lasts for
the current session; the saved song survives closing the app.

## Simpler controls, same instruments

The Play page now says **Find your sound**, **Volume**, and **Play alongside me**.
The theme picker is **Look**. Detailed timing starts collapsed, and the graphical
timeline replaces the song list as the main arrangement view. No instrument gain,
factory sound, effects behavior or generative model changed in this UI pass.

This release was checked with headless audio/file tests and withdrawn Tk actions
at two text sizes. Tests cover original-file preservation, old-song migration,
trim accuracy, repeated sections, split order, drag edits, Undo/Redo, save failures,
and matching playback/export frame counts. No visible desktop or real audio/MIDI
device was used for acceptance. Listening, live controller/MOTU and Cakewalk
checks remain deferred. The separate VST3 preview is unchanged.

Recovery checkpoint: `checkpoint/pre-song-timeline-0.25.0`. Original code remains
MIT; Pantheon artwork and branding remain under their separate terms.
