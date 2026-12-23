"""Write the shared controls as a Windows MES Native Preview VST3 preset."""
from math import log10
from pathlib import Path
import struct

from .presets import atomic_write

# Stable automation positions in native/include/mes/session.hpp. Never sort
# these by display name or derive them from the current UI collection order.
VOICES = ('marimba', 'key', 'glass', 'pad', 'pluck', 'bass', 'reed', 'tine',
          'organ', 'choir', 'bowed', 'brass', 'pulse', 'nylon', 'electric',
          'sitar', 'handpan', 'kalimba', 'sax', 'flute', 'harmonica', 'harp', 'pizz')
FALLBACKS = {'tideglass': 'key', 'velvet': 'bowed', 'sanctuary': 'organ', 'undertow': 'flute'}
CIRCLES = ('Jazz waltz', 'Dub yard', 'Bossa circle', 'Afrobeat circle',
           'Six-eight circle', 'Seven-step dance', 'Desert blues', 'House circle')
CLASS_ID = b'A57C9341CE56422993484909548E3401'


def native_controls(sound):
    s, arp, duet, fx = sound.instrument, sound.arp, sound.duet, sound.effects
    lead, _, harmony, bass, drums, wet = sound.band.levels
    level = max(-48., s.output_db + 20 * log10(max(.001, lead)))
    circle = 1 + CIRCLES.index(duet.behavior) if duet.enabled and duet.behavior in CIRCLES else 0
    hybrid = tuple(FALLBACKS).index(s.instrument)+1 if s.instrument in FALLBACKS else 0
    voice = VOICES.index(FALLBACKS.get(s.instrument, s.instrument))
    partner = 1 + VOICES.index(FALLBACKS.get(duet.instrument, duet.instrument)) if duet.enabled else 0
    direction = {'Up': 1, 'Down': 2, 'Up & down': 3, 'As played': 1}
    # Ignore inactive arp settings so the result matches native factory programs.
    values = (min(120., s.attack_ms), s.decay, s.brightness, s.mallet, s.room, level,
            voice, direction[arp.direction] if arp.enabled else 0,
            circle, ('1/8', '1/16', '1/4').index(arp.division) if arp.enabled else 0,
            arp.gate if arp.enabled else .65, arp.bpm, min(.8, fx.delay * wet) if fx.enabled else 0.,
            min(.75, fx.feedback), fx.stereo_spread, .68 * bass, .55 * harmony, .68 * drums,
            partner, 0)
    return values + (hybrid,) if hybrid else values


def export_vst_preset(path, sound):
    path = Path(path)
    if path.suffix.lower() != '.vstpreset':
        raise ValueError('Use .vstpreset for a MES Native Preview sound.')
    values = native_controls(sound)
    n = len(values)
    state = struct.pack(f'<4sBBBB{n}d', b'MESM', 3 if n == 21 else 2, n, 0, 0, *values)
    header = struct.pack('<4sI32sQ', b'VST3', 1, CLASS_ID, 48 + len(state))
    chunks = struct.pack('<4sI4sQQ', b'List', 1, b'Comp', 48, len(state))
    atomic_write(path, header + state + chunks)
