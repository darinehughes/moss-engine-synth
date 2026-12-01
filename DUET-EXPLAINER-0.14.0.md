# MES 0.14.0 — hear and control what Duet adds

## Start here

Open **Duet**, select **2. Hear chords and bass**, then click **Play this example**.
The high glass phrase is the sequenced lead; soft keys and bass are generated below
it. Switch **Lead only**, **Partner only**, then **Together** to identify each part.
Change the partner voice or key while it loops. **Restore my sound** stops playback
and restores the complete setup you had before starting the first example.

The three examples are deliberately dry and use contrasting instruments:

1. **Hear the second melody**: wooden lead, bright glass countermelody above it.
   Change Activity, register and Variation while the phrase loops.
2. **Hear chords and bass**: a high lead with generated chord voicings and low bass.
   Compare the parts, change key/voice, then adjust their levels.
3. **Hear prediction change harmony**: the same E repeats. Prediction Off favors
   C major; On supplies a prepared rising-fourth (+5 semitones) statistical model
   that favors A minor. Toggle Prediction and watch the chord name change. This is
   a controlled demonstration, not a claim of knowing a musician's future notes.

Examples are live setups using the ordinary sequencer and Duet engines. They are
not recordings. Selecting an example does nothing until Play this example is
clicked. That button loads its settings and starts its loop through the selected
live audio output. Stop / Esc clears all parts, while leaving MIDI ready.

## Choose what Duet follows

Previously Duet ignored the sequencer entirely. Its two sources are now explicit:

- **My playing** follows MIDI and the screen keys. The sequence can still play,
  but it does not drive Duet in this mode. The panel says so when waiting for keys.
- **Sequencer** follows the drawn pattern at its exact sample-frame note offsets,
  including gate and swing. Press Play Sequence to start. Ordinary MIDI notes
  remain playable independently, and do not redirect the sequencer's partner.

Sequence and companion notes never train the human performance model. The learner
continues to learn only from played MIDI/screen input. Follow is saved with the
sound; listening isolation is temporary and always returns to Together on Stop.
The monitor changes gain over 20 ms and clears old FX tails so the other part does
not linger in the comparison. Main Level still controls the combined performance.

## Real-time edits and feedback

The old key/voice/mode reset discarded Duet's active phrase and could leave a held
note without accompaniment. An active phrase now resumes after those changes,
with a short 20 ms scheduling delay and release tails instead of abruptly dropping
old voices. Enabling Duet over an already-held key also works. These changes do not
retrigger or release the lead. Returning Activity from zero can resume held input.

Levels ramp over 20 ms; other changes reach the next relevant note. Prediction
On/Off updates backing harmony at the next eighth-note step. Normal harmony still
changes once per four-beat bar. Pattern and sequencer tempo edits take effect at
the next loop, as before; the sequencer shows pending edits. These are musical
scheduling choices, in addition to hardware audio-buffer latency.

Enabling Prediction while Duet is active no longer enables Arp and disables Duet.
The panel reports the selected source, last source note, currently gated partner
notes, bass and chord. Forecast notes are labelled estimates. Released notes and
room tails may still be audible after their gate indicator disappears.

## Persistence, exports and recovery

All 27 factory sounds and the approved original wood remain available. Guided
examples have their own menu in Duet. New complete sounds use pipeline schema 8;
versions 1–7 load with their previous settings and Follow: My playing. Older MES
versions cannot read schema 8. The sequence pattern format is unchanged.

Sequence WAV export includes the partner when Follow is Sequencer; sequence MIDI
remains the lead pattern only. General keyboard/phrase previews follow My playing;
use Play Sequence and its WAV button for a sequencer-led duet. There is no live
performance recording or separate companion MIDI export in this release.

Checkpoint: `checkpoint/pre-duet-explainer-0.14.0` (the working 0.13.0 source).
The previous portable folder is intact. Close the old MES and launch the new EXE.
Local personal sounds/preferences are carried forward only into the extracted
local release; the shareable ZIP excludes them. Restore my sound is an in-session
snapshot, not a disk backup, and intentionally leaves transport stopped.

## Verification and limits

Device-free regressions check sequence routing, exact block-size-independent
scheduling, source isolation, no generated-note learning, held-note edits,
Prediction On/Off harmony changes, monitoring ramps, Stop/restart, state migration
and restoration. The lead and partner audition renders add up to the same combined
performance without changing their levels. Hidden real Tk checks exercise the
example controls, monitoring, navigation and restore. The complete packaged test
suite, native launcher and isolated runtime are verified; details are in
VERIFICATION-0.14.0.json.

No visible window, hardware MIDI/audio access or listening test was used. Objective
checks cannot establish whether the accompaniment is musically satisfying; that
still needs musician feedback. This is local statistical and rule-based generation,
with a user-chosen key/scale. It is not automatic key detection or a hard realtime
VST callback. The limited VST prototype is unchanged. No Pantheon files were edited,
and nothing was published or pushed.
