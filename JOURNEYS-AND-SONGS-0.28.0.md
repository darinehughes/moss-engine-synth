# Take your sound somewhere. Keep the songs you find.

MESI 0.28 adds a gradual **Journey** between soundscape textures and a shelf of
named song arrangements. The original voices, factory sounds and recordings
remain intact.

## A soundscape that moves with the performance

On **Play**, choose a starting **Soundscape**, then open **Journey...**. Choose
where to head next. Move the **Here / There** slider yourself, or press
**Drift there** for an 8-, 16- or 32-second move. Play notes, a sequence or your
USB keyboard while it travels. The Journey button changes the texture; it does
not start any notes or open a sound device.

Try **Moss Dreamwalk** toward **Night Lens Prism**: a warm reversed landscape
gradually gains bright octave fragments and wider motion. Or head toward
**Unlit Crown Undertow** to sink into a darker, slower-decaying wash.

**Pause here** holds an interesting point. **Drift there** continues from it.
**Back to start** restores the texture where this journey began, and
**Undo soundscape** restores the effects from before you started browsing.
Choosing another destination begins a new journey from your current point.

Echo timing and pattern stay steady throughout the move, so the rhythm remains
recognizable. Your instrument, compressor, fuzz, tremolo and note-generating
controls stay as set. Only the space, color and atmosphere amounts move. The
destination is its texture with your existing echo rhythm; choosing a normal
Soundscape directly also selects that scene's echo timing and pattern.

Adaptive and predictive effects can continue responding to your playing during
the move. **STOP / Escape** pauses the Journey and clears sounding notes and
tails. Loading a different sound or editing its effects retires the old journey
so it cannot overwrite the new settings. Switching views alone does not stop it.

**Save my sound** remembers the current point as a stationary sound. **KEEP
THAT!** records the audible movement in the WAV. Its MIDI and sound snapshot
do not contain a replayable effects-automation lane. Saved moments already
contain their effects; replaying one does not run it through the Journey again.

## More than one song

Inside **Songs & moments**, **Saved songs** keeps named arrangements of your
existing recordings. Your working timeline still saves its edits automatically.
Named songs are separate versions, updated only when you choose to save them.
The shelf stores references, trims, repeats, tempo and grid settings; it does not
duplicate the recordings.

- Give the working timeline a **Song name**, then **Save as new song**.
- **Update saved song** replaces the named version you opened or saved this
  session. Timeline edits alone leave that named version intact.
- Choose another entry and **Open song**. Your outgoing unsaved arrangement is
  kept on the shelf before switching. **Undo edit** brings it back.
- **Make alternate** opens an independent copy of the selected saved song.
- **Keep & start new** preserves your current idea and clears the working lane.

After restarting MESI, the working timeline is restored automatically. Open a
named song to establish which version **Update saved song** should update;
your restored working arrangement is kept before the switch if needed. Names
can be repeated, so numbered shelf entries distinguish them. Save as new song
always creates a separate version, even when its name already exists.

Copy the **entire `user_presets` folder** when updating or backing up, including
`takes`, its working `song-sketch.json`, and `takes/songs`. A saved song needs its
original Keep That! recordings to play. Missing references remain in the saved
arrangement so restored recordings can be found again.

Each arrangement retains the existing limits: 32 parts, ten minutes and one
continuous song lane. This release does not add layered tracks, time stretching
or effects automation editing.

## Validation and recovery

Quiet tests cover journey interpolation, fixed rhythm, pause/resume, Stop,
external edits, learned-effects continuity, song storage and save failures.
Withdrawn widget checks exercise real controls without visible windows or
device access. Existing factory, voice, percussion and default duet probes remain
sample-exact against 0.27. Audio runs at 48 kHz with complete stereo sample frames.

Actual listening, visible GUI, MIDI/MOTU latency, clean-machine and Cakewalk
acceptance remain deferred. The Python audio engine retains its bounded work
arrays and existing serialized processing; headless timing is not a hard
real-time guarantee. The separate limited VST3 preview is unchanged.

Keep the previous release and a backup of your music. The source recovery tag
is `checkpoint/pre-space-journey-0.28.0`. Complete sounds still use format 14,
FX format 6, and working timelines format 2. The named-song envelope is format 1.
Code remains MIT; Pantheon artwork and branding retain their separate terms.
