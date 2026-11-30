"""The optional Deep Sea space rack; visual themes never enable it implicitly."""
from dataclasses import asdict
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog
from .effects import FXSettings, deep_sea
from .fx_recipes import RECIPES
from .fx_format import FX_FORMAT_VERSION, decode_effects
from .presets import atomic_write

GROUPS = (
    ('FUZZ', (('fuzz_mix', 'Fuzz mix', 0, 1), ('fuzz_drive', 'Fuzz drive', 0, 1),
              ('fuzz_tone_hz', 'Fuzz tone', 500, 12000), ('fuzz_level_db', 'Fuzz level', -24, 0))),
    ('TREMOLO', (('tremolo_depth', 'Tremolo depth', 0, 1), ('tremolo_hz', 'Tremolo rate', .1, 20),
                 ('tremolo_stereo', 'Stereo phase', 0, 1))),
    ('DELAY', (('delay', 'Delay amount', 0, .5), ('delay_ms', 'Left / base time', 40, 2400),
              ('delay_right_ratio', 'Right time ratio', .25, 2), ('feedback', 'Feedback', 0, .9),
              ('delay_crossfeed', 'Cross feedback', 0, 1), ('delay_duck', 'Duck while playing', 0, 1),
              ('stereo_spread', 'Pattern mix', 0, 1), ('tone_hz', 'Wet low-pass', 300, 18000))),
    ('REVERB & ATMOSPHERE', (('reverb', 'Reverb depth', 0, .65), ('decay_seconds', 'Reverb decay', .5, 8),
                            ('bloom', 'Bloom wash', 0, 1), ('drift', 'Slow drift', 0, 1),
                            ('mist', 'Mist breath', 0, 1), ('noise_cut_db', 'Noise cut', -90, -35))),
)
ROWS = tuple(row for _, rows in GROUPS for row in rows)


class EffectsPanel:
    def __init__(self, root, on_change, on_status, *, bpm=None):
        self.root, self.on_change, self.on_status = root, on_change, on_status
        self.bpm = bpm
        self.loading = True
        self.enabled = tk.StringVar(root, 'Bypass')
        defaults = FXSettings()
        self.echo_pattern = tk.StringVar(root, defaults.echo_pattern)
        self.values = {name: tk.DoubleVar(root, getattr(defaults, name)) for name, *_ in ROWS}
        self.labels = {}

    def build(self, parent, row=3):
        frame = ttk.Frame(parent, padding=14, style='Card.TFrame')
        frame.grid(row=row, column=0, sticky='ew', pady=(12, 0))
        frame.columnconfigure(0, weight=1)
        frame.columnconfigure(1, weight=1)
        top = ttk.Frame(frame, style='Card.TFrame')
        top.grid(row=0, column=0, columnspan=2, sticky='ew', pady=(0, 10))
        ttk.Label(top, text='FX PEDALS', style='CardHeading.TLabel').pack(side='left', padx=(0, 14))
        enabled = ttk.Combobox(top, textvariable=self.enabled, values=('Bypass', 'Enabled'), state='readonly', width=9)
        enabled.pack(side='left', padx=(0, 8))
        enabled.bind('<<ComboboxSelected>>', lambda e: self.changed())
        ttk.Button(top, text='Deep Sea preset', command=lambda: self.apply(deep_sea())).pack(side='left', padx=(0, 8))
        ttk.Button(top, text='Dry / clear tails', command=self.bypass).pack(side='left', padx=(0, 8))
        ttk.Button(top, text='Save FX...', command=self.save).pack(side='right')
        ttk.Button(top, text='Load FX...', command=self.load).pack(side='right', padx=(0, 8))
        recipes = ttk.Frame(frame, style='Card.TFrame')
        recipes.grid(row=1, column=0, columnspan=2, sticky='w', pady=4)
        ttk.Label(recipes, text='Try a sound', style='Card.TLabel').pack(side='left', padx=(0, 10))
        for name, settings in RECIPES.items():
            ttk.Button(recipes, text=name, command=lambda settings=settings: self.apply(settings)).pack(side='left', padx=4)
        timing = ttk.Frame(frame, style='Card.TFrame')
        timing.grid(row=2, column=0, columnspan=2, sticky='w', pady=4)
        ttk.Label(timing, text='Set delay from current BPM', style='Card.TLabel').pack(side='left', padx=(0, 10))
        for label, beats in (('1/8', .5), ('Dotted 1/8', .75), ('1/4', 1.), ('1/2', 2.)):
            ttk.Button(timing, text=label, command=lambda beats=beats: self.set_delay_beats(beats)).pack(side='left', padx=4)
        next_row = 3
        for heading, rows in GROUPS:
            ttk.Label(frame, text=heading, style='CardHeading.TLabel').grid(
                row=next_row, column=0, columnspan=2, sticky='w', pady=(12, 4))
            next_row += 1
            for index, (name, title, low, high) in enumerate(rows):
                row, col = next_row+index//2, index%2
                cell = ttk.Frame(frame, style='Card.TFrame')
                cell.grid(row=row, column=col, sticky='ew', padx=(0, 18 if col == 0 else 0), pady=5)
                cell.columnconfigure(1, weight=1)
                ttk.Label(cell, text=title, style='Card.TLabel', width=16).grid(row=0, column=0, sticky='w')
                ttk.Scale(cell, from_=low, to=high, variable=self.values[name], command=lambda v: self.changed()).grid(row=0, column=1, sticky='ew', padx=8)
                self.labels[name] = ttk.Label(cell, text='', style='CardAccent.TLabel', width=10, anchor='e')
                self.labels[name].grid(row=0, column=2, sticky='e')
            next_row += (len(rows)+1)//2
        pattern = ttk.Frame(frame, style='Card.TFrame')
        pattern.grid(row=next_row, column=0, columnspan=2, sticky='ew', pady=(8, 0))
        ttk.Label(pattern, text='Echo pattern', style='Card.TLabel').pack(side='left', padx=(0, 10))
        choices = ttk.Combobox(pattern, textvariable=self.echo_pattern,
                               values=('pingpong', 'cascade', 'orbit', 'scatter', 'dub'), state='readonly', width=12)
        choices.pack(side='left', padx=(0, 12))
        choices.bind('<<ComboboxSelected>>', lambda event: self.changed())
        ttk.Label(pattern, text='Pattern mix at zero uses the stereo delay directly.', style='Hint.TLabel').pack(side='left')
        ttk.Label(frame, text='Signal order: Fuzz > Tremolo > Reverb / Delay / Atmosphere. Zero Fuzz mix or Tremolo depth bypasses that pedal. Feedback above 70% creates long trails. Save Sound keeps the complete setup.', style='Hint.TLabel', wraplength=860).grid(row=next_row+1, column=0, columnspan=2, sticky='w', pady=(8, 0))
        self.loading = False
        self.update_labels()

    def set_delay_beats(self, beats):
        try:
            bpm = float(self.bpm.get()) if self.bpm is not None else 96.
            if not 60 <= bpm <= 160:
                raise ValueError('Choose a BPM between 60 and 160 first.')
            self.values['delay_ms'].set(60000/bpm*beats)
            self.changed()
            self.on_status(f'Delay set to {60000/bpm*beats:.0f} ms at {bpm:g} BPM. Click again after tempo changes.')
        except (ValueError, tk.TclError) as error:
            self.on_status(str(error))

    def current(self):
        return FXSettings(enabled=self.enabled.get() == 'Enabled', echo_pattern=self.echo_pattern.get(),
                          **{name: var.get() for name, var in self.values.items()})

    def update_labels(self):
        for name, var in self.values.items():
            value = var.get()
            if name == 'decay_seconds':
                label = f'{value:.1f} s'
            elif name == 'delay_ms':
                label = f'{value:.0f} ms'
            elif name in ('tone_hz', 'fuzz_tone_hz'):
                label = f'{value:.0f} Hz'
            elif name == 'tremolo_hz':
                label = f'{value:.1f} Hz'
            elif name == 'delay_right_ratio':
                label = f'{value:.2f}x'
            elif name in ('noise_cut_db', 'fuzz_level_db'):
                label = f'{value:.0f} dB'
            else:
                label = f'{value*100:.0f}%'
            self.labels[name].configure(text=label)

    def changed(self):
        if self.loading:
            return
        self.update_labels()
        self.on_change(self.current())

    def apply(self, settings):
        self.loading = True
        self.enabled.set('Enabled' if settings.enabled else 'Bypass')
        self.echo_pattern.set(settings.echo_pattern)
        for name, var in self.values.items():
            var.set(getattr(settings, name))
        self.loading = False
        self.changed()

    def bypass(self):
        self.enabled.set('Bypass')
        self.changed()
        self.on_status('FX pedals bypassed and tails cleared. The instrument room control remains independent.')

    def save(self):
        path = filedialog.asksaveasfilename(parent=self.root, title='Save MES effects', defaultextension='.json',
                                          filetypes=[('MES effects', '*.json')], initialfile='MES-FX.json')
        if path:
            try:
                payload = {'schema_version': FX_FORMAT_VERSION, 'effects': asdict(self.current())}
                atomic_write(Path(path), (json.dumps(payload, indent=2)+'\n').encode('utf-8'))
                self.on_status('Saved effects. Instrument presets and MIDI mappings remain separate.')
            except (OSError, ValueError) as error:
                self.on_status(f'Could not save effects: {error}')

    def load(self):
        path = filedialog.askopenfilename(parent=self.root, title='Load MES effects', filetypes=[('MES effects', '*.json')])
        if path:
            try:
                path = Path(path)
                if path.stat().st_size > 16384:
                    raise ValueError('FX file is too large.')
                data = json.loads(path.read_text(encoding='utf-8-sig'))
                if not isinstance(data, dict) or set(data) != {'schema_version', 'effects'}:
                    raise ValueError('Expected a MES effects file.')
                self.apply(decode_effects(data['effects'], data['schema_version']))
            except (OSError, ValueError, TypeError) as error:
                self.on_status(f'Could not load effects: {error}')
