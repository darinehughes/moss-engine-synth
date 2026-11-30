# MES 0.8.0 — expanded effects rack

Open **Edit → Effects**. Choose **Enabled**, or try **Fuzz forest**, **Stereo
tremolo**, or **Dub constellation**. Choosing a preset changes the FX setup;
it does not start playback. Save Sound preserves the whole instrument and FX
pipeline. Save FX preserves just the rack.

## Fuzz

Mix blends the original signal with soft-clipped saturation. Drive adds harmonic
content; Tone filters the fuzz return; Level attenuates that return. This is an
original digital fuzz, not a model of a specific hardware pedal. The tone filter
adds a short delay to the fuzz return; the dry path has no added latency.

## Tremolo

Depth controls amplitude modulation, Rate spans 0.1–20 Hz, and Stereo phase moves
from both channels rising together to opposing left/right movement. Tremolo
attenuates rather than boosts. Its rate is free-running, not tempo-synchronized.

## Delay

- Base time spans **40–2,400 ms**.
- Right time ratio spans **0.25–2×** the base time, for asymmetric stereo echoes.
- Feedback reaches **90%** for long trails; Stop still clears notes and tails.
- Cross feedback sends repetitions between channels. It is independent of the
  output pattern mix and preserves a feedback gain below unity.
- Duck while playing lowers the delay return under new input, then releases it
  with a 150 ms envelope. Reverb remains independent of delay ducking.
- Five patterns: pingpong, cascade, orbit, scatter and dub. Pattern mix at zero
  uses the stereo delay directly. Pattern taps can reach three base-delay lengths.
- Timing buttons set eighth, dotted-eighth, quarter or half-note delays from the
  main BPM. These capture the current tempo as milliseconds; click again after
  changing BPM. They do not continuously synchronize to tempo.

## Signal order and recall

Instrument/room → Fuzz → Tremolo → Reverb/Delay/Atmosphere → final peak guard.
New pedal amounts and delay extensions are neutral by default. Global bypass is
sample-exact, and old sounds retain their original signal path. Drive, modulation,
mix and feedback changes are smoothed; delay taps crossfade without pitch sweeps.
The Awesome mix also scales fuzz mix and tremolo depth.

FX and complete sounds now save as format 4. Formats 1–3 load with neutral defaults
for new controls. Older MES releases cannot read format 4, so keep original saved
sounds when sharing with someone using an earlier executable. Existing files are
not rewritten automatically. The pre-change checkpoint is
`checkpoint/pre-expanded-fx-0.8.0`.

WAV export remains 48 kHz stereo and is bounded to 30 seconds with a final fade.
Long high-feedback trails can outlast that export window. All new effects run in
the standalone Python engine; the VST3 marimba preview is unchanged.

Tests cover harmonics, tremolo rate/stereo phase, stereo delay timing, ducking,
high-feedback bounds, block partitioning, reset/bypass, preset migration and full
pipeline recall. Hidden Tk checks cover the new editor and presets. A short
16-voice offline benchmark stayed within a 10 ms block budget on this workstation;
it is not a real-time hardware guarantee. Listening checks remain deferred.
