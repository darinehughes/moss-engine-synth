"""Rebuild the original MES geometric icon using the already-installed Pillow.

No source images, fonts, external renderers, downloads or native APIs are used.
Run from any directory: python tools/build_icon.py
"""
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw


APP_ROOT = Path(__file__).resolve().parents[1]
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)
COLORS = {'tile': '#102A20', 'border': '#34533B', 'moss': '#C5E787', 'cream': '#F5EAC7'}
WAVE = ((38, 177), (63, 177), (63, 84), (128, 145), (193, 84), (193, 177), (218, 177))


def _cubic(start, first, second, end, steps=40):
    points = []
    for index in range(steps + 1):
        t = index / steps
        points.append(tuple((1-t)**3 * start[axis] + 3*(1-t)**2*t * first[axis]
                            + 3*(1-t)*t*t * second[axis] + t**3 * end[axis] for axis in (0, 1)))
    return points


def render_icon(size=512):
    """Draw at 4x requested resolution, then antialias complete RGBA pixels."""
    if type(size) is not int or not 16 <= size <= 512:
        raise ValueError('Icon size must be an integer from 16 to 512.')
    scale = size * 4 / 256
    image = Image.new('RGBA', (size * 4, size * 4), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(tuple(value * scale for value in (8, 8, 248, 248)),
                           radius=52 * scale, fill=COLORS['tile'], outline=COLORS['border'],
                           width=round(3 * scale))
    points = [(x * scale, y * scale) for x, y in WAVE]
    draw.line(points, fill=COLORS['moss'], width=round(22 * scale), joint='curve')
    radius = 11 * scale
    for x, y in points:
        draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=COLORS['moss'])
    leaf = (_cubic((139, 50), (159, 29), (194, 29), (211, 39)) +
            _cubic((211, 39), (200, 64), (165, 79), (139, 50)))
    draw.polygon([(x * scale, y * scale) for x, y in leaf], fill=COLORS['cream'])
    return image.resize((size, size), Image.Resampling.LANCZOS)


def svg_text():
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256" role="img" aria-label="Moss Engine Synth: moss waveform M and cream leaf">
  <title>Moss Engine Synth</title>
  <desc>Original geometric MES icon. A lime M waveform and cream leaf on a deep green rounded tile.</desc>
  <rect x="9.5" y="9.5" width="237" height="237" rx="50.5" fill="{COLORS['tile']}" stroke="{COLORS['border']}" stroke-width="3"/>
  <path d="M38 177 H63 V84 L128 145 L193 84 V177 H218" fill="none" stroke="{COLORS['moss']}" stroke-width="22" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M139 50 C159 29 194 29 211 39 C200 64 165 79 139 50 Z" fill="{COLORS['cream']}"/>
</svg>
'''


def build(output_directory=None):
    directory = Path(output_directory) if output_directory is not None else APP_ROOT / 'art'
    directory.mkdir(parents=True, exist_ok=True)
    png, ico, svg = (directory / f'moss-engine.{suffix}' for suffix in ('png', 'ico', 'svg'))
    master = render_icon(512)
    master.save(png, format='PNG')
    master.save(ico, format='ICO', sizes=[(size, size) for size in ICON_SIZES])
    svg.write_text(svg_text(), encoding='utf-8')
    provenance = {
        'name': 'Moss Engine Synth icon',
        'origin': 'Original geometric artwork authored directly in SVG and Pillow drawing code for MES.',
        'source': 'tools/build_icon.py',
        'external_artwork': [],
        'fonts': [],
        'design': 'Bold moss M waveform, small cream leaf, deep green rounded tile; transparent outer corners.',
        'palette': COLORS,
        'png_size': [512, 512],
        'ico_sizes': list(ICON_SIZES),
        'rebuild': 'python tools/build_icon.py',
        'sha256': {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (svg, png, ico)},
    }
    (directory / 'moss-engine-icon-provenance.json').write_text(json.dumps(provenance, indent=2) + '\n', encoding='utf-8')
    return svg, png, ico


if __name__ == '__main__':
    for path in build():
        print(path)
