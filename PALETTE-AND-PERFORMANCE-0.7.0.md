# Sound palette and performance learning — 0.7.0

Open **Edit Sound** and choose an instrument. Seven voices are available:

- Approved wooden marimba: unchanged, including its fixed -3 dB trim.
- Coastal soft keys, glass tones and warm pad: unchanged.
- **Moss strings**: a plucked harmonic voice with quickly damped upper partials.
- **Root bass**: a rounded fundamental with a short, soft harmonic attack. Try
  the lower part of the keyboard; the supported range remains MIDI 36–96.
- **Breathing reed**: an odd-harmonic voice with gentle amplitude movement and
  a long decay. It is a decaying reed-like synth, not a sustained wind sampler.

The new voices are original additive synthesis with no downloaded samples.
Their live/offline oscillators share one implementation. Brightness shapes the
upper harmonics; Mallet changes their decay articulation. Factory reset still
recovers the approved marimba. WAV output stays at 48 kHz; MIDI export supplies
approximate GM guide programs, not the MES timbres.

## Play into the phrase predictor

1. In **Generative**, enable **Predictive Arp**. Keep Surprise low initially.
2. Play a short recurring melodic/rhythmic pattern. The local learner needs at
   least four transitions; sequence contexts need at least two observations.
3. Enable the arpeggiator and hold a chord. Its variations follow learned
   interval/rhythm sequences, constrained to your held notes and selected octaves.
4. Raise Prediction influence for more learned choices, or Surprise for more
   exploration. Freeze learning holds the memory; Clear learning starts over.
5. Save the sound/pipeline to retain the learned statistics and seed.

The previous model independently sampled intervals. The new model conditions
each generated step on the preceding interval/rhythm, using a bounded first-order
Markov model. Sparse contexts fall back to the original distribution. A learned
up/down motif can now continue alternating instead of becoming a shuffled set.
Only human onsets train it; generated arp notes do not train themselves.

This is an incremental performance instrument, not yet an autonomous accompanist.
It does not infer a key, invent unrestricted harmony, follow free tempo, or answer
after you release all notes (unless you deliberately enable arp latch). Enabling
prediction alone does not start playback. Stop and existing MIDI routing remain
unchanged. Adaptive and predictive FX remain available alongside the arp.

Model format 2 saves bounded interval/rhythm pair counts and an interval context,
not raw notes, timestamps or audio. Version 1 models and existing pipelines load.
Older MES builds cannot load newly saved version 2 models: retain originals when
sharing with older installations. The pre-change source checkpoint is
`checkpoint/pre-palette-0.7.0`; the 0.6.0 executable remains available separately.

The VST3 preview remains marimba-only. These standalone features need a native
port before they can join it. No visible GUI or listening checks were performed
under the desktop-access restriction; numerical, routing, persistence, UI wiring
and portable-runtime checks are performed headlessly.
