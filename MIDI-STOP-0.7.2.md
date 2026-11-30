# MES 0.7.2 — Stop keeps MIDI ready

Previously STOP / Esc closed the MIDI input and audio output. A later Play action
could reconnect them, which made the loss of keyboard response seem intermittent.

STOP / Esc now clears the current notes, sustain state, arp latch, mouse-preview
timers and effect tails while retaining an existing MIDI/audio connection. Held
notes do not automatically resume. A fresh keypress plays without reconnecting.

The **Arp On/Off setting is preserved**. If it remains On, fresh notes drive the
arp again. Choose **Arp Off** for ordinary keyboard playing. Stop does not change
your saved sound, prediction settings or learned memory.

Use **Edit → MIDI → Disconnect MIDI** to release the devices. Closing MES also
releases them. Error recovery and internal operations that require a disconnected
session (such as replacing a complete pipeline) retain their full cleanup path.
Stop with no existing connection does not open a device or start playback.

The audio worker owns the note/tail reset while streaming, and its session identity
is preserved so incoming MIDI and error callbacks remain valid. Regression tests
cover direct playing, arp with and without latch, sustain, atmosphere tails,
repeated Stop, fresh note-ons arriving before the next audio block, returning to
Arp Off, idle Stop, and explicit Disconnect. Tests use simulated devices; live
hardware/listening checks remain deferred.
