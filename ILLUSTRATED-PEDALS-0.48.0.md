# Illustrated Pantheon Pedalworks - 0.48.0

All twelve pedals now wear original Pantheon / Loafian illustrations across their
enamel faces. Raised brass-rimmed knobs sit over the artwork; engraved names and
the effect type remain readable below it. Basic keeps one simple knob per pedal.
All pedal controls carries the same art into the full rack.

| Pedal | Enclosure illustration |
| --- | --- |
| Moss Fuzz | Horned Moss resting among ferns and glowing mushrooms |
| Bram's Breakfast | Buttered hearth bread, copper skillet and curling steam |
| Angler's Delay | An etched deep-sea anglerfish and rings of light |
| Drowned Horizon | A distant sailboat above a submerged arch |
| Mamajuloosa's Pressure Cooker | Copper kitchen alchemy and starry steam |
| Moss Twins | Two Moss faces nestled among paired fern fronds |
| Night Lens Radio | A crescent within an orbital brass lens |
| Moss Cathedral | A luminous forest sanctuary formed from living trees |
| Angler's Lanterns | Glowing jellyfish bells and trailing golden lights |
| Great Bloodclatt | A volcanic crown and spiraling waves of creation |
| Seven Crumbs | A broken loaf and a floating constellation of crumbs |
| Free Willies | An open gate and a wandering coastal path |

The boutique illustrated-enclosure approach references
[Walrus Audio's Julianna](https://www.walrusaudio.com/products/julianna-deluxe-chorus-vibrato)
and [Slö](https://www.walrusaudio.com/products/slo-multi-texture-reverb).
Their artwork, logos, product photographs and controls are not bundled or copied.
The MESI illustrations are new musical interpretations of Pantheon and the
Loafian Bible, with a coordinated woodcut, enamel and gold-ink finish.

## Using the board

The controls and signal routing are unchanged. Drag a knob or use arrow keys;
double-click resets it. Mouse-wheel scrolling still moves the page without
changing a sound. Footswitches remain named, focusable buttons. The first row's
footswitches fit in the existing default window at Standard and Large text sizes.
The preset browser stays pinned while the board scrolls.

High contrast omits decorative images in both views and keeps bright controls
and labels. Missing illustration files fall back to plain enclosures. Resized
images are cached on the UI thread; knob motion reuses them, and the audio thread
never loads or renders artwork. The full-width compressor uses a centered scene
to avoid enlarging its picture into an unreadable crop.

## Assets, recovery and checks

Twelve original PNGs and the exact prompt set are saved in `art/pedals/`.
`art/pedals/provenance.json` records filenames, hashes, prompts and design
references. Generated with the built-in image_gen tool. These visual assets use
the separate Pantheon artwork terms; software remains MIT. No game files changed.

This is a standalone visual update. All 72 performances, 13 voices, saved-sound
formats and DSP remain unchanged. Native VST3 is unchanged. Checkpoint:
`checkpoint/pre-illustrated-pedals-0.48.0`; the 0.47.0 portable folder is preserved.

Verification includes the packaged app on an isolated, never-activated Windows
desktop, actual image presence in all twelve pedals in both views, contrast and
text-size checks, cached redraws, scroll safety, shared controls, preset recall,
and sound compatibility. No foreground windows, audio playback, or physical
MIDI/audio devices are used. See `VERIFICATION-0.48.0.json` and Interface previews.
