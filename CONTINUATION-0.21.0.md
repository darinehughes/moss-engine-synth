# Keep playing - MESI 0.21.0

Hearth Companion can keep improvising after you stop supplying notes. This
extends the existing Duet melody or chord/bass generator; it does not add an
external AI service or claim to compose a complete song autonomously.

## Try it

1. In Hearth Playroom, choose **Meet your duet**, then **Your turn: follow my playing**.
2. Set **After input stops** to **Until Stop**.
3. Play a short melody on MIDI or the on-screen piano, then release the notes.
   **Play a phrase** also gives it input without a controller.
4. Let the companion carry on, then play another note to steer it again.
5. **STOP / Escape** ends the generated part and clears tails. MIDI remains ready.

The same selector is in Full workshop > Duet. It is saved in complete sounds.
Loading a sound or selecting Until Stop does not start playback; input must arm
the companion first. Changing an already idle reply to a longer one also waits
for input. Existing active replies respond to control changes.

## Reply choices

| Choice | Behavior |
| --- | --- |
| Short reply | The original behavior: stop scheduling about two beats after the last onset once no note is held. Long held notes may stop the reply immediately on release. |
| 1 bar | Continue for one bar after the last release. |
| 4 bars | Continue for four bars after the last release. |
| Until Stop | Keep generating until STOP, Duet Off, a source reset, or another explicit reset. |

Sustain-pedal notes count as held until the pedal is released. A new input phrase
refreshes the musical context and reply window. Bar lengths follow the selected
sequencer meter when following Sequence, and 4/4 when following My playing.
Tempo changes affect the reply duration. Finite replies stop new notes; ordinary
voice/effect tails may still ring. STOP clears them immediately.

The status shows **Continuing** while a longer reply is running without held
input. Prediction still uses the existing performance model; generated notes do
not train that model. Long replies may settle into repeated harmony around the
last phrase. This is continuation of the existing improviser, not new long-form
song-structure modeling. The arp's existing Latch behavior is unchanged.

## Save and export

Complete sounds now use schema 12. Versions 1-11 still load, with Short reply as
the neutral default. New schema-12 files need MESI 0.21.0 or newer; keep an older
copy if you also use an earlier build. The factory voices and existing sound
settings are preserved.

WAV exports remain finite. Until Stop renders four bars of reply followed by a
release tail. Existing 30-second preview/FX limits can shorten long exports.
Sequence/combined drum exports use their meter. MIDI exports remain the existing
lead/sequence/drum guides, not a capture of every generated companion note.

## Licensing

Original MESI software, documentation and musical preset/pattern material are
now MIT-licensed. Pantheon visual assets and branding have separate terms:
normal MESI use, screenshots/demonstrations, and free sharing of unchanged
official releases are permitted; general asset reuse and branding rights are
reserved. Third-party components retain their supplied licenses.

See LICENSE, LICENSING.md and PANTHEON-ASSETS.md. The same notices are included
in the portable package. These changes do not relicense the Pantheon game.

## Verification and recovery

Tests cover continuation, held notes/sustain, deterministic block sizes, live
parameter changes, Stop/rearm, human-only learning, state migration and finite
exports. Withdrawn UI checks cover the shared selector and status without visible
windows, device access or audio playback. Listening, Cakewalk, another computer
and screen-reader acceptance remain unverified. The native VST3 preview is unchanged.

The previous 0.20.0 release remains available. Source recovery checkpoint:
`checkpoint/pre-continuation-0.21.0` at `f184edc`.
See VERIFICATION-0.21.0.json for the test results.
