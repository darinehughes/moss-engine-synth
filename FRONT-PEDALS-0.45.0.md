# Presets and pedals up front — 0.45.0

Basic opens on the music: a pinned preset browser and nine raised effects pedals.
The first row puts Angler’s Delay, Drowned Horizon and Mamajuloosa’s Pressure
Cooker within reach. Scroll for Moss Fuzz, Bram’s Breakfast, Moss Twins, Moss
Cathedral, Angler’s Lanterns and Night Lens Radio. The keyboard, Volume,
STOP / fade, MAKE AWESOME and KEEP THAT! stay at the bottom.

Choose a collection to narrow the 48 presets. Filtering preserves your sound;
the arrows browse inside that collection. Selecting a preset stays silent until
you play. Save my sound and Load sound are always beside the browser.

Each front pedal has one main knob and its own bypass footswitch. Drag vertically
or focus a knob and use arrow keys. Scrolling never changes a knob or preset.
The Pressure Cooker knob lowers the compression threshold for more squeeze.
All pedal controls opens the full existing editor. Shape sound, Atmosphere &
companion and Playing tools remain below the pedalboard. The large illustration
now sits below the controls, leaving the opening screen for making music.

The front and Advanced views share the same parameter variables and effects
controller. Presets, saved pipelines, Make Awesome, undo and adaptive effects use
the existing paths. There is no second FX engine or new saved-file format.
The original sound, all 48 presets, MIDI pitch wheel, safe keys, DSP and output
levels are unchanged. Native VST3 is unchanged; this is a standalone UI update.

## Validation and recovery

Verified with device-free regression tests and our actual Tk interface on a
private Windows desktop that was never activated. No audio played, no hardware
opened, and no owner desktop input was sent. Physical MIDI and listening checks
remain with the owner. See VERIFICATION-0.45.0.json for results.

Checkpoint: `checkpoint/pre-front-pedals-0.45.0`. Keep the previous portable
folder to roll back. Local sounds and moments are copied forward; the previous
build is preserved. No public release archive is created by this update.
