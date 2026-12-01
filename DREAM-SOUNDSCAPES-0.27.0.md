# Play a few notes. Let the world answer.

MESI 0.27 adds **Soundscapes** to the **Play** page, beneath the musical controls.
Choose a landscape, play a phrase or chord, then leave a little space. **Depth**
blends the landscape; **Undo soundscape** brings back the effects you had before
browsing. Selecting a landscape never starts playback.

Four new landscapes join the four existing atmosphere scenes:

| Soundscape | Try this | What changes |
| --- | --- | --- |
| Moss Dreamwalk | A short wooden phrase, then pause | Reversed fragments swell into warm echoes |
| Night Lens Prism | A slow arpeggio, then release | Octave fragments spread above and below circling echoes |
| Unlit Crown Undertow | Low notes with gaps between them | Dark reversed swells move through a slow submerged space |
| Broken Choir Halo | A gentle chord with room to decay | Octave fragments hang inside a luminous, blooming wash |

These names are MES musical interpretations of existing Pantheon lore.

Your instrument, melody, drum/sequence patterns and learned musical memory stay
as you set them. Soundscapes replace the ambience and enable the FX rack; your
compressor, fuzz and tremolo settings remain in place. Depth changes the wet
strength without sweeping echo times or changing your dry instrument level.
At zero, the chosen landscape is quiet; other pedals and instrument room remain.
Manual FX edits or loading another sound retire the old Depth/Undo reference so
it cannot unexpectedly put an earlier setup back.

## New trails that follow your playing

**Reverse trails** plays short, overlapping pieces of your recent audio backward.
**Octave prism** layers fragments an octave above and below it in stereo. These
are transformations of what you actually play, not a new note-generating model.
They duck beneath fresh notes and come forward in the gaps. They do not create
sound from silence, feed back indefinitely, or delay your original note attack.

Both are available as individual amounts in **More controls > FX > Drowned
Horizon**. Its footswitch includes the new layers, and the rack bypass clears
their memory. **STOP / Esc** still clears playback and tails. Existing reverb
and echo tails can last longer than the short captured fragments.

**Make Awesome** now gives its four directions distinct reverse/octave textures.
Compare, Undo and Awesome mix include them. The existing Reverb lock protects
both new amounts. When Predictive FX is enabled and has a useful forecast, it
also makes room in these trails before an anticipated note; the ordinary input
follower works without a learned prediction. No online AI service is involved.

## Keep the sound and the performance

**Save my sound** stores the complete effects, instrument and performance setup.
**Save FX** stores the effects alone. **KEEP THAT!** captures the heard result;
your saved moments and graphical song timeline work as before.

New full sounds use format 14 and effects-only files use format 6. Existing
full-sound formats 1–13 and FX formats 1–5 load with both new amounts at zero.
Older MESI versions cannot read new-format saves. Keep your previous release
and a backup of `user_presets`; no original preset file is rewritten merely by
loading it. The approved warm marimba and existing factory sounds remain
recoverable and unchanged in their old settings and rendered audio.

The portable download includes **Listening examples / Dream soundscapes**:
four rendered performances plus a dry reference and matching complete sounds.
Open a WAV when you want to listen, or use **Load sound** on a matching JSON.
These are original Python synthesis; no external sample downloads or services.

## Checks and remaining listening work

Quiet tests cover reversed timing, octave frequencies, alias filtering, finite
memory, ducking, arbitrary sample-frame buffers, bypass, peak limits, prediction
locks and save/load migration. Withdrawn UI checks exercise the chooser, Depth,
Undo, pedal bypass and full-sound recall at two text sizes. Existing factory,
instrument, percussion and default duet probes match 0.26 sample for sample.

The Python engine still allocates bounded work arrays and uses its existing
serialized audio processing. Headless timing is not a hard real-time guarantee.
Actual listening, MIDI/MOTU latency, visible GUI, clean-machine and Cakewalk
acceptance remain deferred. This release does not update the separate limited
VST3 preview. Recovery checkpoint: `checkpoint/pre-dream-soundscapes-0.27.0`.

Code remains MIT. Pantheon artwork and branding retain their separate terms.
