# Make your first song

Press **Make my first song** at the top of MESI. A small guide stays with you
as you move from playing to arranging. No separate window or controller is needed.

1. **Choose a sound.** Keep your current sound or choose a musical starting point.
   Press **Use this sound**. Choosing a sound stays silent.
2. **Play a little idea.** Click the piano, play your MIDI keyboard, or press
   **Try a phrase** for an example. There is no Record button to arm.
3. **Keep your moment.** Press **KEEP THAT!**. The guide waits for the save to
   finish, then offers **Add to my song**. If saving fails, Retry keeps the frozen
   performance available. Existing song parts stay in place.
4. **Shape your song.** Your new part is selected on the timeline. Drag START and
   END on its waveform, press Repeat, or drag parts into order. You can also
   leave the whole moment as it is. Undo restores an edit. Press **Ready to listen**.
5. **Hear what you made.** Press **Play my song**. **Export song WAV** saves an
   audio file wherever you choose. The guide shows the result, including a failed
   or cancelled export. **Finish guide / keep creating** returns you to your song.

**Show me where** brings the relevant controls back into view. **Back** revisits
an earlier step. **Hide guide** gives you more room; press **Make my first song**
to resume during the same session. Your sound, moments and arrangement remain
available throughout. Finishing and starting the guide again never clears a song.

If you remove every part, the guide offers to add the kept moment again. The
original recording stays safe. A missing or unreadable song is reported before
the guide attempts to add anything. The normal library and timeline controls
remain available; the walkthrough does not take over your music.

Nothing starts playing when the guide opens, advances, hides or resumes.
**Try a phrase**, **Play this part** and **Play my song** are explicit auditions.
**STOP / Esc** remains available and cancels pending replay as usual. The example
phrase uses the same captured live audio path as the MIDI keyboard. Silent mode
does not play, open a device or claim to record that example.

Keep that! retains up to the last minute of live MESI audio, including playing
from before the guide opened. It does not start a separate recording session.
The walkthrough position lasts for the current app session; saved music survives
closing MESI. Keep your entire `user_presets` folder when updating.

The existing timeline remains one continuous lane, one working song, up to 32
parts and ten minutes. See [the timeline guide](SONG-TIMELINE-0.25.0.md) for trim,
repeat and older-song recovery details. No DSP, factory sounds, musical patterns,
generative models or VST3 features changed in this release.

Validation uses quiet automated tests and withdrawn Tk interactions at two text
sizes. It covers the complete path, save Retry, existing-song preservation,
duplicate clicks, filtered moments, Undo to an empty song, replay and WAV export.
Visible desktop, live controller/audio, MOTU listening, clean-machine and screen
reader checks remain deferred. Recovery checkpoint:
`checkpoint/pre-first-song-guide-0.26.0`.

Original code is MIT. Pantheon artwork and branding retain their separate terms.
