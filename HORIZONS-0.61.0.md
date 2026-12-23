# Horizons

Click **Try Horizons** in Basic. This selects **The Sea Remembers** without
playing anything. Play a low C, add G and a higher D and hold the chord.
Listen for the piano hammers to fall away as the bowed strings rise.
Keep holding and move the slider toward **Dream**.

![The Horizons blend in Basic](art/share/mesi-horizons-ui.png)

## Hear what each layer adds

* **Acoustic** isolates the lead recording. Play a gentle note and then
  accent it. The piano blends between two real strikes at each sampled key.
* **Dream** brings up the second instrument, a centred pitch and a moving
  stereo pair. The first instrument stays audible. Hold the note and move
  the slider in either direction. **Reset blend** recalls the loaded blend.
* The two buttons only control the sound source. To hear it without the
  effects, choose **FX on / bypass all**. Re-enable the pedals to bring the
  room back. The first five sounds play solo.
* **Save my sound** remembers the blend along with the effects, band and
  other settings. In Advanced, **Character** is the same control. You can
  assign it to a MIDI knob with the existing MIDI controls.
* **Keep That!** records the moving blend in the audio. A standard MIDI
  file uses an approximate instrument program. Keep a WAV for the exact sound.

## Eight ways in

| Sound | Try this |
| --- | --- |
| The Sea Remembers | Play a soft open chord. Let strings and slow stereo movement follow the piano. |
| Voyager's Wings | Hold two notes a fifth apart. Add a higher note as the flute emerges from the bowed strings. |
| Moss in the Nave | Play low pipes under scattered piano glints. Leave a long gap for the stone hall to fade. |
| Nella's Midnight Current | Bend a flute note and hear the low strings and octave move with it. |
| Bram's Window Seat | Play a repeated piano note very lightly, then with an accent. |
| Where the Lanterns Go | Leave spaces between short string phrases for a harp reply. |
| The Sleeping Orchard | Start a waltz on the organ. Plucked strings and shakers grow around your playing. |
| Angler's Last Descent | Play a slow 6/8 phrase. The companion brings handpan and shells. |

The last two performances can continue after you lift your hands. **Finish song**
brings the band home. **STOP / fade** eases out. **Esc** silences it immediately.
The original **Hearth Unfolding** opening sound and the full previous library
remain available. Change the collection to **All presets** to return to the
full list.

## Recordings and playback

The [75 new stereo WAVs](synth_workshop/horizons/README.md) come from
[VS Chamber Orchestra Community Edition](https://github.com/sgossner/VSCO-2-CE)
under CC0. They include 30 upright piano strikes at 15 pitches, 16 bowed
string section notes, 10 flute notes and 19 quiet organ notes. The sustained
instruments use prepared stereo loops. The piano decays naturally. Playing
beyond an instrument's recorded range stretches the closest sample to the
requested pitch. This is especially audible in the low flute.

The pack loads into memory before playback. Leave it in the app folder.
No sample service or account is required. In the portable build, the
**Listening examples / Horizons** folder includes a dry blend demonstration
and eight scripted performances rendered at 48 kHz.

## Cakewalk and recovery

**MES Native Preview 0.3** adds the four stereo hybrid leads and four solo
starting sounds. Choose **Band mixer** then **Export VST preset** to move the
supported controls to a VST3 preset. The native plugin has its own editor and
a smaller effects selection. Its accompaniment differs from the standalone.
Use the standalone to record the full treatment or save a complete MESI sound.

The optional plugin installer and its rollback guide are under **Extras** in
the portable package. Keep the previous installation and your user_presets
folder until your projects have been checked. Earlier builds cannot open the
new hybrid sounds. Source checkpoint `checkpoint/pre-horizons-0.61.0` preserves
the 0.60 release candidate.
