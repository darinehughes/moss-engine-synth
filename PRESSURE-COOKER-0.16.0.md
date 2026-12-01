# Mamajuloosa's Pressure Cooker

The compressor is the first box under **FX**. Choose **Hearth Simmer**, play
some notes, and lower **Threshold** until the live readout shows a few dB of
reduction. Compare with the pedal's bypass footswitch. Loading a recipe is silent.

- **Threshold:** lower values catch more of your playing.
- **Ratio:** higher values squeeze peaks more strongly.
- **Attack:** fast settings catch transients; slower settings let the initial hit through.
- **Release:** how gradually the gain recovers after a loud note.
- **Knee:** softens the transition around the threshold; zero is a hard knee.
- **Makeup:** manual gain after compression, including negative trim. No automatic boost.
- **Parallel mix:** blends the compressed signal with your original attack.

The live readout shows reduction before makeup and parallel blending. It follows
live MIDI, sequencer and streaming keyboard playback. Offline rendered previews
do not animate it. The main output limit remains in place.

Signal order: **Pressure Cooker > Moss Fuzz > Bram's Breakfast > Space / Delay /
Atmosphere**. Compression therefore controls the instrument dynamics before
rhythmic tremolo and spacious tails. Both stereo channels receive the same gain;
the compressor adds no lookahead delay. Controls and pedal bypass ramp over 20 ms.
The rack's master bypass retains its existing exact-dry and clear-tails behavior.

## Three recipes with Pantheon roots

| Recipe / name | Musical purpose | MES lore connection |
|---|---|---|
| Mamajuloosa's Pressure Cooker | The compressor enclosure | The owner's playful nickname riffs on **Mamalosa**, the unresolved primordial dreamer in *Before the First Dawn*. This nickname and appliance are MES inventions, not new game canon. |
| Hearth Simmer | Gentle control with a slower attack | **Hearth**, the home settlement and Voyager's point of departure. |
| Mamalosa's Dream | More sustain control with a long release | The dreaming presence and **The Dream Before Names** reference. |
| Bloodclaatt Comp | Fast, strong compression with parallel dry signal | A deliberately ridiculous MES association with pressure beneath **The Unlit Crown**, the broken volcanic rim. |

Lore was checked read-only against Pantheon's `docs/LORE_BIBLE.md`,
`data/worlds/lore.json` and `docs/DROWNED_HORIZON.md`. No Pantheon files were
modified. Product metaphors do not establish new history or explain Mamalosa.

## Save and recovery

**Save FX** includes the compressor in FX format **5**. **Save Sound** includes
it in pipeline format **10**. Existing FX formats 1–4 and sound formats 1–9 load
with compressor mix at zero. The approved marimba and all 27 factory sounds retain
their settings and tested FX output. Older MES versions cannot load new-format
files, so retain earlier files if you need to return to an older release.

Checkpoint before this change: `checkpoint/pre-compressor-0.16.0` (`b025229`).
The 0.15 portable release remains intact. Make Awesome preserves compressor
character; its overall Dry/Full mix scales the compressor's parallel amount.

The DSP is an original Python/NumPy implementation of a feed-forward, stereo-linked
soft-knee compressor with attack/release smoothing in the gain-reduction domain.
The mathematical reference is [Giannoulis, Massberg and Reiss, JAES 2012](https://joshreiss.github.io/documents/2012/GiannoulisMassbergReiss-dynamicrangecompression-JAES2012.pdf).
No third-party DSP code, samples, packages or paid services were added.

Validation covers gain curves, time constants, stereo linking, parallel mix,
parameter changes, bypass/reset, bounded output, block partitioning, file migration
and real withdrawn Tk controls. Offline tests measure the complete FX chain's
runtime; these are not hardware-latency or hard real-time guarantees. Visible GUI,
listening and MIDI hardware checks remain deferred. This is a standalone update;
the separate limited VST preview is unchanged.
