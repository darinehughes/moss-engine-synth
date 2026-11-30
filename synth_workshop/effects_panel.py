"""The optional Deep Sea space rack; visual themes never enable it implicitly."""
from dataclasses import asdict
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog
from .effects import FXSettings, deep_sea
from .presets import atomic_write

ROWS = (
    ('reverb', 'Reverb depth', 0, .65),
    ('decay_seconds', 'Reverb decay', .5, 8),
    ('delay', 'Delay amount', 0, .5),
    ('delay_ms', 'Delay time', 80, 900),
    ('feedback', 'Delay feedback', 0, .7),
    ('tone_hz', 'Echo low-pass', 300, 18000),
    ('noise_cut_db', 'Noise cut', -90, -35),
)


class EffectsPanel:
    def __init__(self, root, on_change, on_status):
        self.root, self.on_change, self.on_status = root, on_change, on_status
        self.loading = True
        self.enabled = tk.StringVar(root, 'Bypass')
        defaults = FXSettings()
        self.values = {name: tk.DoubleVar(root, getattr(defaults, name)) for name, *_ in ROWS}
        self.labels = {}

    def build(self, parent, row=3):
        frame = ttk.Frame(parent, padding=14, style='Card.TFrame')
        frame.grid(row=row, column=0, sticky='ew', pady=(12, 0))
        frame.columnconfigure(0, weight=1)
        frame.columnconfigure(1, weight=1)
        top = ttk.Frame(frame, style='Card.TFrame')
        top.grid(row=0, column=0, columnspan=2, sticky='ew', pady=(0, 10))
        ttk.Label(top, text='05   DEEP SEA SPACE', style='CardHeading.TLabel').pack(side='left', padx=(0, 14))
        enabled = ttk.Combobox(top, textvariable=self.enabled, values=('Bypass', 'Enabled'), state='readonly', width=9)
        enabled.pack(side='left', padx=(0, 8))
        enabled.bind('<<ComboboxSelected>>', lambda e: self.changed())
        ttk.Button(top, text='Deep Sea preset', command=lambda: self.apply(deep_sea())).pack(side='left', padx=(0, 8))
        ttk.Button(top, text='Dry / clear tails', command=self.bypass).pack(side='left', padx=(0, 8))
        ttk.Button(top, text='Save FX...', command=self.save).pack(side='right')
        ttk.Button(top, text='Load FX...', command=self.load).pack(side='right', padx=(0, 8))
        for index, (name, title, low, high) in enumerate(ROWS):
            row, col = index//2+1, index % 2
            cell = ttk.Frame(frame, style='Card.TFrame')
            cell.grid(row=row, column=col, sticky='ew', padx=(0, 18 if col == 0 else 0), pady=5)
            cell.columnconfigure(1, weight=1)
            ttk.Label(cell, text=title, style='Card.TLabel', width=15).grid(row=0, column=0, sticky='w')
            ttk.Scale(cell, from_=low, to=high, variable=self.values[name], command=lambda v: self.changed()).grid(row=0, column=1, sticky='ew', padx=8)
            self.labels[name] = ttk.Label(cell, text='', style='CardAccent.TLabel', width=10, anchor='e')
            self.labels[name].grid(row=0, column=2, sticky='e')
        ttk.Label(frame, text='Optional sound effects, independent of the theme. Noise cut gently gates quiet effect input; low-pass darkens the echoes. FX save separately from instrument presets.', style='Hint.TLabel', wraplength=930).grid(row=5, column=0, columnspan=2, sticky='w', pady=(8, 0))
        self.loading = False
        self.update_labels()

    def current(self):
        return FXSettings(enabled=self.enabled.get() == 'Enabled', **{name: var.get() for name, var in self.values.items()})

    def update_labels(self):
        for name, var in self.values.items():
            value = var.get()
            if name == 'decay_seconds':
                label = f'{value:.1f} s'
            elif name == 'delay_ms':
                label = f'{value:.0f} ms'
            elif name == 'tone_hz':
                label = f'{value:.0f} Hz'
            elif name == 'noise_cut_db':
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
        for name, var in self.values.items():
            var.set(getattr(settings, name))
        self.loading = False
        self.changed()

    def bypass(self):
        self.enabled.set('Bypass')
        self.changed()
        self.on_status('Deep Sea effects bypassed and tails cleared. The instrument room control remains independent.')

    def save(self):
        path = filedialog.asksaveasfilename(parent=self.root, title='Save Deep Sea effects', defaultextension='.json',
                                          filetypes=[('MES effects', '*.json')], initialfile='Deep-Sea-FX.json')
        if path:
            try:
                payload = {'schema_version': 1, 'effects': asdict(self.current())}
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
                if not isinstance(data, dict) or set(data) != {'schema_version', 'effects'} or type(data['schema_version']) is not int or data['schema_version'] != 1:
                    raise ValueError('Expected a version 1 MES effects file.')
                if not isinstance(data['effects'], dict) or set(data['effects']) != set(FXSettings.__dataclass_fields__):
                    raise ValueError('FX parameter set is incomplete or unsupported.')
                self.apply(FXSettings(**data['effects']))
            except (OSError, ValueError, TypeError) as error:
                self.on_status(f'Could not load effects: {error}')
