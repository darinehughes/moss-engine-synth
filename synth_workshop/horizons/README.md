# MESI Horizons stereo recordings

These 75 recordings come from [VS Chamber Orchestra Community Edition at
the pinned revision](https://github.com/sgossner/VSCO-2-CE/tree/440300901dfe9275fd84e0b7763af1f8443ae62e).
The recordings are available under [CC0 1.0 Universal](CC0-1.0.txt).
Sam Gossner and Simon Dalzell recorded the library. Elan Hickler of
Soundemote cut the samples. Simon Dalzell of Ivy Audio recorded the
upright piano and pipe organ in winter 2015–16.

| Bank | Recordings | MIDI roots | Character |
| --- | ---: | ---: | --- |
| felt | 15 | 37–93 | Soft upright, with medium strikes from F5 up to keep the tone clear |
| hammer | 15 | 37–93 | Stronger strikes on the same upright at the same pitches |
| bow | 16 | 36–86 | Eight cello, five viola and three violin section sustains with vibrato |
| air | 10 | 60–96 | Gently blown flute without vibrato |
| pipe | 19 | 36–96 | Quiet pipe organ manual |

## Playback

Keep this folder with the instrument. The WAVs are 48 kHz stereo 16-bit
PCM. [source.json](source.json) maps every WAV to its source path, original
and prepared SHA-256 hashes, MIDI root and pitch correction. Middle C is
MIDI 60. The sounding pitch in semitones is `midi + tuning_semitones`.

The piano notes decay naturally with a short fade at the end. Both loop
markers are zero. For the other banks, play the attack once and loop
`[start, end)`. Positions count stereo frames from zero. The overlap is
already blended into the WAV. Frame `end` repeats frame `start` for
fractional interpolation. Wrap before playing it as a separate frame.

## Preparation

From the repository root, run `python tools/build_horizons.py PATH_TO_VSCO_CHECKOUT`
with the pinned source files and the included manifest. Alternatively, run
`python tools/build_horizons.py PATH_TO_CACHE --fetch` to download just the
selected takes and verify them against the pinned Git tree. The offline
builder uses NumPy, SciPy and SoundFile. Playback needs no download.

The builder trims the lead-in, filters rumble, rolls off the top end for
transposition, resamples both channels and estimates pitch from the partials.
It gently narrows strongly anti-correlated stereo takes for mono compatibility.
The `narrowed` flag records this per note. Levels are matched across the
piano attack or the early sustained tone. Section swells receive broad gain
adjustments on both channels together. Sustains use a stereo correlation
search and a baked 660 ms overlap for strings or 410 ms for flute and organ.
