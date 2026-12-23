# MESI travelling strings

These 35 multisamples are derived from [VS Chamber Orchestra Community
Edition](https://github.com/sgossner/VSCO-2-CE/tree/440300901dfe9275fd84e0b7763af1f8443ae62e),
released under [CC0 1.0 Universal](CC0-1.0.txt). Sam Gossner and Simon
Dalzell recorded the library. Elan Hickler of Soundemote cut the samples.

The harp bank has 18 concert harp notes. The pizzicato bank uses 13 cello
section notes and four solo violin notes. The source revision, exact source
paths, original and converted SHA-256 hashes and pitch corrections are in
[source.json](source.json). The source library's octave numbers differ
between instrument families. The local filenames use MIDI numbers, with
middle C at 60.

The conversion combined the two channels, removed subsonic noise, rolled
off highs above 14.4 kHz for transposition, trimmed the lead-in to retain a
short attack, resampled to 48 kHz, balanced levels against the first 125 ms
with peak headroom, and faded the ends. Durations are capped at 5.5 seconds
for harp and 1.7 seconds for pizzicato. The files are mono 16-bit PCM.
MESI renders them in floating point through its stereo rack and exports
24-bit WAV.

The app preloads the two banks before playing. Keep this folder together
with the rest of the instrument. No network access or additional libraries
are needed for playback.
