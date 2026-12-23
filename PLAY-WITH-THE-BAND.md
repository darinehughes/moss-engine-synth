# Play with the listening band

## Your first minute

Open **Basic**, choose **Travelling players** in the collection menu, then
**Angler's Steel Lagoon**. Try C, E, G, then G, E, C. Repeat a few times in
groups of three. Leave a gap, then come back in with a louder note. The
handpan is yours. The harp, bass and percussion are the band.

Open **Band mixer +**. When **Listening** changes to **Locked**, push your
pace forward a little. Select **Bram's Last Table** while you play to
change to a saxophone waltz on the next bar. Press **Finish song** for a
two-bar ending. Press **Keep That!** before your last minute rolls away.

![The six-channel Band mixer](art/share/mesi-band-mixer-ui.png)

## Choose a sound

| Travelling players | What to play |
| --- | --- |
| Nella's Courtyard Strings | Roll a nylon guitar chord from low to high over bossa keys. |
| PitGoat's Copper Wire | Repeat a short electric guitar riff. Accent its last note against the organ. |
| Voyager's Singing Bridge | Bend the second sitar note and let the strings ring. |
| Angler's Steel Lagoon | Alternate high and low handpan notes over a 6/8 harp figure. |
| Kali's Thumb Orchestra | Tap out two, two, three on kalimba for a seven-step dance. |
| Bram's Last Table | Hold the top note of a rising saxophone phrase over a 3/4 jazz groove. |
| Fen's Wind Through Reeds | Play a long bamboo flute note over short string answers. |
| Moss on the Back Porch | Bend a harmonica note down, then wait for the dub echo. |
| Sable's Harp of Stars | Let a concert harp arpeggio climb above a slow choir. |
| Pip's Pocket Orchestra | Bounce between two octaves with pizzicato strings and a house kick. |

All ten start with **Tempo follows you**. The band looks for at least four
consistent gaps between gestures and eases into your pulse from 60 to 160 BPM.
With a very syncopated line it may hear half or double time. Click the tempo
button to return to **Tempo fixed**. The sequencer and manually started drums
keep their own clock. Earlier sounds keep their original tempo setting.

While a live Song Garden or Jam Circle is growing, the last preset you choose
before the downbeat wins. The current mix and tempo mode stay with you during
a live change. Stopping cancels a queued change. When idle, selecting a preset
recalls its own mix. A manually running sequence or drum pattern can interrupt
a switch. Safe keys still apply when you change scale.

## Hear it answer

Try **Hearth Unfolding**. With **Predict** on, play C, E, G, A three or four times at a steady pace. Release each key cleanly. Pause just before the next C.

* Leave space between notes and listen for short answers that finish before your expected attack.
* Play a busier line, then skip a note. The band may finish the idea and leave you a beat to come back in. A new note from you releases a speculative answer.
* Try moving the same small phrase up the keyboard. The band can recognize matching intervals and rhythm even after a change of starting pitch.
* To give the band a more definite solo, use **Take the lead**. It takes two bars, then hands the melody back.

These short answers depend on timing, prediction strength and what the band has heard. The player still controls the melody. A held note counts as playing.

## Take a song somewhere

Repeat a figure you like. The band remembers the first convincing theme for this jam. After the opening eight bars, listen for a chorus. Keep the groove going to bring in a bridge, or leave space for a breakdown. The band can quote your opening theme when it comes back around. You can see the current section beside the band controls.

**Finish song** starts a two-bar ending on the next downbeat. The band resolves to the home chord and releases. Play again to start a new song. **STOP** fades right away and **Esc** clears the sound immediately. If you set a short continuation in Advanced, its time limit still applies.

## Try the same riff with another group

| Sound | Listen for |
| --- | --- |
| Bram's Blue Hour | A straight opening bar leading into long and short jazz eighths. Seventh chords turn back home. |
| Angler's Dub Yard | Missing offbeats let the dark echoes ring across a one-drop rhythm. |
| Nella's Bossa Veranda | Two different bars of syncopated chords over a steady bass pattern. |
| Kali's Interlocking Hearth | Brass and strings leave gaps for the hand drums to answer. |
| Pip's Six-Eight Circle | Two main pulses with a shifting pattern of clicks between them. |
| Fen's Seven-Step Feast | A 2 + 2 + 3 pulse with an extra bass pickup in the second bar. |
| Voyager's Dune Lantern | Rolling shakers, suspended color and a wandering bass response. |
| Free Willies Afterhours | A steady kick with spaces opening in the offbeat keys. |

The companion adds these variations during a live jam. Your saved drum grid stays editable, and muted or empty lanes stay silent. The band uses MESI's existing tuned scales. The arrangements are original, genre-inspired interpretations.


## Shape the mix and save it

Click **Band mixer +** above the preset list. Turn **You** up relative to the
band by lowering **Harmony**, **Bass** or **Drums**. **Sequence** controls the
drawn pattern. **Space** controls the spatial return. Use **Solo** to hear
one player with the space, or mute Space to check the dry part. **Reset mix**
clears mutes and solos and restores the six levels. **Save my sound** stores
levels and tempo mode. Mute and Solo are temporary.

**Use sound memory** is the default. Choose **My playing**, **Second player**
or **Third player** if the band should carry its learned patterns, chord
preferences and usual touch from one sound to the next. The active selection
and profile statistics live locally in `user_presets/midi/player-memory.json`.
Generated parts do not train the player profile. Choose **Forget player** then
**Confirm forget** to reset the selected profile. Saved sounds and takes
can still contain the learned model from the time you saved them.

## Turn a jam into a song

Press **Keep That!** or **Ctrl+K** to save up to the last minute of live audio.
In **Songs & moments**, choose the take and try **Add best phrase**. When two
separate phrases are available, **Build A / B / A** appends the first idea, a
second idea and the first one again. Trim and loop the clips on the timeline.
Your original mix stays intact. Suggestions use repeated shapes, accents and
bar lines, with estimated timing when a bar clock is unavailable.

**Show WAV parts** opens the take folder. Import the available Lead, Sequence,
Harmony, Bass and Drums WAVs at the same starting point in your DAW. They
contain individual parts before the mixer and shared effects. Use the stereo
mix to keep the sound as you heard it. Older takes remain playable without
the new files.

## Take a sound into a DAW

**Band mixer** then **Export VST preset** writes a `.vstpreset` for **MES
Native Preview 0.3**. Use your host's VST3 preset loader if available. In the
plugin, the eight Jam Circles and ten Travelling players are also available
directly in the starting sound menu.

This transfers the lead, its envelope and tone, compatible arp or Jam Circle
settings, delay and available band controls. Other accompaniments become solo.
The native arp maps As played to Up. Attack tops out at 120 ms, lead level at
a minimum of -48 dB, and native Reply starts off. Full pedal chains, note
learning, the sequence and the song stay in MESI. Keep a **Save my sound**
JSON for full recall and a mixed WAV for the exact performance.

## Recovery

The previous 0.52 folder can stay alongside the new app. Back up
`user_presets` before changing versions. Use a copy of a song or a sound
when experimenting. New mixer settings require 0.60 or later. Source
checkpoint `checkpoint/pre-listening-band-0.60.0` preserves 0.52.
