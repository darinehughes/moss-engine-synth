"""The optional Deep Sea space rack; visual themes never enable it implicitly."""
from dataclasses import asdict, replace
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog
from .effects import FXSettings, deep_sea
from .fx_recipes import RECIPES
from .fx_format import FX_FORMAT_VERSION, decode_effects
from .presets import atomic_write
from .fx_pedal import build_box, format_value, WET_FIELDS, WET_DEFAULTS
from .compressor import RECIPES as COMP_RECIPES
from .lore_ui import panel_heading, FX_NAMES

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
                            ('mist', 'Mist breath', 0, 1), ('reverse', 'Reverse trails', 0, 1),
                            ('prism', 'Octave prism', 0, 1), ('noise_cut_db', 'Noise cut', -90, -35))),
    ('COMPRESSOR', (('comp_threshold_db','Threshold',-60,0),('comp_ratio','Ratio',1,20),
                    ('comp_attack_ms','Attack',.2,100),('comp_release_ms','Release',20,2000),
                    ('comp_knee_db','Knee',0,24),('comp_makeup_db','Makeup',-12,12),('comp_mix','Parallel mix',0,1))),
)
GROUPS += (('CHORUS', (('chorus_mix','Double',0,1),('chorus_hz','Sway',.05,3))),
           ('RING', (('ring_mix','Strange',0,1),('ring_hz','Tune',20,1600))))
GROUPS += (('CATHEDRAL', (('cathedral_mix','Dream mix',0,1),('cathedral_seconds','Tail length',3,18))),
           ('LANTERNS', (('lantern_mix','Echo glow',0,1),('lantern_ms','Echo spacing',250,1400))))
GROUPS += (('FOLD', (('fold_drive','Fold drive',0,1),('fold_mix','Fold mix',0,1))),
           ('CRUMBS', (('crumb_bits','Bits',4,16),('crumb_mix','Crumb mix',0,1))),
           ('WILLIES', (('willies_hz','Wander rate',.05,6),('willies_mix','Wander mix',0,1))))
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
        self.motion=tk.BooleanVar(root,True)
        self.meter_text=tk.StringVar(root,'Live gain reduction: 0.0 dB')
        self.labels = {};self.dials={};self.switches={};self.boxes=[];self.art_surfaces={}
        self._wet_memory=[dict(values) for values in WET_DEFAULTS]

    def build(self, parent, row=3):
        frame = ttk.Frame(parent, padding=14, style='Card.TFrame')
        frame.grid(row=row, column=0, sticky='ew', pady=(12, 0))
        frame.columnconfigure(0, weight=1, uniform='pedals')
        frame.columnconfigure(1, weight=1, uniform='pedals')
        top = ttk.Frame(frame, style='Card.TFrame')
        top.grid(row=0, column=0, columnspan=2, sticky='ew', pady=(0, 10))
        panel_heading(top,'Effects').pack(side='top',fill='x')
        toolbar=ttk.Frame(top,style='Card.TFrame');toolbar.pack(side='top',fill='x')
        enabled = ttk.Combobox(toolbar, textvariable=self.enabled, values=('Bypass', 'Enabled'), state='readonly', width=9)
        enabled.pack(side='left', padx=(0, 8))
        enabled.bind('<<ComboboxSelected>>', lambda e: self.changed())
        ttk.Button(toolbar, text='Drowned Horizon', command=lambda: self.apply(deep_sea())).pack(side='left', padx=(0, 8))
        ttk.Button(toolbar, text='Dry / clear tails', command=self.bypass).pack(side='left', padx=(0, 8))
        ttk.Button(toolbar, text='Save FX...', command=self.save).pack(side='right')
        ttk.Button(toolbar, text='Load FX...', command=self.load).pack(side='right', padx=(0, 8))
        recipes = ttk.Frame(frame, style='Card.TFrame')
        recipes.grid(row=1, column=0, columnspan=2, sticky='ew', pady=4)
        ttk.Label(recipes, text='FX recipes', style='Card.TLabel').pack(side='left', padx=(0, 10))
        for name, settings in RECIPES.items():
            ttk.Button(recipes, text=FX_NAMES[name], command=lambda settings=settings: self.apply(settings)).pack(side='left', padx=4)
        ttk.Checkbutton(recipes,text='Knob motion',variable=self.motion).pack(side='right',padx=8)
        for index,(_,rows) in enumerate(GROUPS):
            self.boxes.append(build_box(self,frame,index,rows))
        ttk.Label(frame,text="Signal order: Pressure Cooker > Moss Fuzz > Bram's Breakfast > Spanish Moss > Night Lens Radio > Great Bloodclatt > Seven Crumbs > Free Willies > Space / Delay / Atmosphere / Cathedral / Lanterns. Each footswitch bypasses its wet amount. The rack switch bypasses all FX. Save Sound keeps the entire setup.",style='Hint.TLabel',wraplength=860).grid(row=5+(len(GROUPS)-5+1)//2,column=0,columnspan=2,sticky='w',pady=(8,0))
        self.loading = False
        self.update_labels()

    def set_theme(self,colors):
        from .fx_pedal import BRANDS
        contrast=colors['bg']=='#000000'
        def recolor(widget,finish,ink):
            if widget.winfo_class()=='Frame':widget.configure(bg=finish)
            elif widget.winfo_class()=='Label':widget.configure(bg=finish,fg=ink)
            for child in widget.winfo_children():recolor(child,finish,ink)
        for index,box in enumerate(self.boxes):
            finish,accent=BRANDS[index][2:4]
            if contrast:finish,accent='#000000','#ffe66d'
            palette=dict(bg=finish,panel=finish,inset='#000000' if contrast else '#101b1b',
                         hover='#222222' if contrast else '#46544e',border='#ffffff' if contrast else '#82928a',
                         accent=accent,text='#ffffff' if contrast else '#fff5de',muted='#ffffff' if contrast else '#d2d7c8')
            recolor(box,finish,palette['text'])
            self.art_surfaces[index].set_contrast(contrast)
            for field in BRANDS[index][4]:self.dials[field].set_theme(palette)
            self.switches[index].set_theme(palette)

    def compressor_recipe(self,name):
        self.apply(replace(self.current(),enabled=True,**COMP_RECIPES[name]))
        self.on_status(name+': Pressure Cooker engaged. Lower Threshold for more compression; Parallel mix blends your original attack back in.')

    def update_meter(self,reduction_db):
        active=self.enabled.get()=='Enabled' and self.values['comp_mix'].get()>0
        value=max(0.,min(60.,float(reduction_db))) if active else 0.
        text=f'Live gain reduction: {value:.1f} dB'
        if text!=self.meter_text.get():self.meter_text.set(text)

    def animate(self, now, playing=False):
        motion=self.motion.get()
        enabled=self.enabled.get()=='Enabled'
        for index,(_,rows) in enumerate(GROUPS):
            active=enabled and any(self.values[name].get()>0 for name in WET_FIELDS[index])
            for name,*_ in rows:
                if name in self.dials:
                    self.dials[name].animate(now,playing=playing,enabled=active,motion=motion)

        if hasattr(self,'front'):self.front.animate(now,playing)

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
        for name,label in self.labels.items():label.configure(text=format_value(name,self.values[name].get()))
        for index,switch in self.switches.items():
            active=self.enabled.get()=='Enabled' and any(self.values[name].get()>0 for name in WET_FIELDS[index])
            switch.configure(text='On / bypass' if active else 'Off / engage',active=active)

        if hasattr(self,'front'):self.front.refresh()

    def toggle_box(self,index):
        fields=WET_FIELDS[index]
        current={name:self.values[name].get() for name in fields}
        active=self.enabled.get()=='Enabled' and any(current.values())
        self.loading=True
        if active:
            self._wet_memory[index]=current
            for name in fields:self.values[name].set(0.)
        else:
            self.enabled.set('Enabled')
            if not any(current.values()):
                for name,value in self._wet_memory[index].items():self.values[name].set(value)
        self.loading=False;self.changed()

    def pitgoat(self):
        self.apply(replace(self.current(),enabled=True,fuzz_mix=.7,fuzz_drive=.85,fuzz_tone_hz=3000,fuzz_level_db=-10))
        self.on_status('PitGoat Drive! More grit with a conservative fuzz output trim. Other pedals stay as set.')

    def breakfast(self,hz,depth):
        self.apply(replace(self.current(),enabled=True,tremolo_hz=hz,tremolo_depth=depth))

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
