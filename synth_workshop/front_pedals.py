"""The Basic pedalboard: a small view of the existing FX rack, never a second rack."""
import tkinter as tk
from tkinter import ttk
from .fx_pedal import BRANDS, WET_FIELDS, format_value
from .pedal_ui import RotaryDial, PedalSwitch
from .pedal_art import PedalArt, titles

# Space and the much-loved compressor are within the first screenful.
PEDALS = (
    (2, 'delay', 'Echo', 'Repeats behind your notes'),
    (3, 'reverb', 'Space', 'Surround your sound'),
    (4, 'comp_threshold_db', 'Threshold', 'Lower = more squeeze'),
    (9, 'fold_mix', 'Fold', 'Glorious harmonic disorder'),
    (10, 'crumb_mix', 'Crumbs', 'A little digital crunch'),
    (11, 'willies_mix', 'Wander', 'Let the sound roam'),
    (0, 'fuzz_mix', 'Grit', 'Warmth into wildness'),
    (1, 'tremolo_depth', 'Pulse', 'Make the sound breathe'),
    (5, 'chorus_mix', 'Double', 'A wider, richer voice'),
    (7, 'cathedral_mix', 'Dream', 'Long, floating tails'),
    (8, 'lantern_mix', 'Glow', 'Echoes in the distance'),
    (6, 'ring_mix', 'Strange', 'Step into the unknown'),
)


class FrontPedals:
    def __init__(self, parent, app):
        from .effects_panel import ROWS
        self.app, self.panel = app, app.effects
        self.frame = ttk.Frame(parent, style='Card.TFrame')
        self.frame.grid(row=2, column=0, sticky='ew')
        toolbar = ttk.Frame(self.frame, style='Card.TFrame')
        toolbar.grid(row=0, column=0, columnspan=3, sticky='ew', pady=(4, 6))
        ttk.Label(toolbar, text='YOUR PEDALBOARD', style='CardHeading.TLabel').pack(side='left')
        self.rack_button = ttk.Button(toolbar, text='FX bypassed / enable', command=self.toggle_rack)
        self.rack_button.pack(side='right')
        ttk.Button(toolbar, text='All pedal controls', command=lambda: app.show_page('effects')).pack(side='right', padx=8)
        self.dials, self.switches, self.boxes, self.plates = {}, {}, [], {}
        self.art = {}
        self.contrast = False
        self._active = {}
        limits = {name: (low, high) for name, _, low, high in ROWS}
        for position, (index, field, label, detail) in enumerate(PEDALS):
            title, subtitle, finish, accent, *_ = BRANDS[index]
            self.frame.columnconfigure(position % 3, weight=1, uniform='front-pedals')
            colors = dict(bg=finish, panel=finish, inset='#101b1b', hover='#46544e',
                          border='#82928a', accent=accent, text='#fff5de', muted='#d2d7c8')
            box = tk.Frame(self.frame, bg=finish, relief='raised', borderwidth=5, padx=0, pady=0)
            box.grid(row=1+position//3+(1 if position>=3 else 0), column=position % 3, sticky='nsew', padx=4, pady=5)
            box.columnconfigure(0, weight=1)
            art=PedalArt(index,finish,accent)
            self.art[index]=art
            hero=art.panel(box,108,106)
            hero.grid(row=1,column=0,sticky='ew')
            printed_title,printed_type=titles(index,title,subtitle)
            plate=art.panel(box,214,44,title=printed_title,subtitle=printed_type)
            plate.grid(row=2,column=0,sticky='ew')
            self.plates[index]=plate
            low, high = limits[field]
            dial = RotaryDial(box, label, detail, self.panel.values[field], low, high,
                              self.panel.values[field].get(), lambda value, i=index: self.adjusted(i),
                              colors, lambda value, name=field: format_value(name, value), compact=True)
            dial.grid(row=0, column=0, sticky='ew')
            dial.paint_background=lambda c,art=art:art.paint(c,0,108,shade=.8)
            self.dials[index] = dial
            switch = PedalSwitch(box, 'Off / engage', lambda i=index: self.panel.toggle_box(i), colors, width=180, compact=True)
            switch.grid(row=3, column=0, sticky='ew')
            switch.paint_background=lambda c,art=art:art.paint(c,258,54)
            self.switches[index] = switch
            self.boxes.append(box)
        from .generative_pedals import GenerativePedals
        self.improv = GenerativePedals(self.frame, app)
        self.panel.front = self
        self.refresh()

    def adjusted(self, index):
        # A deliberate knob gesture enables the rack, just like a footswitch.
        self.panel.enabled.set('Enabled')
        if index == 4 and self.panel.values['comp_mix'].get() <= 0:
            self.panel.values['comp_mix'].set(self.panel._wet_memory[4]['comp_mix'])
        self.panel.changed()

    def draw_plate(self, index):
        self.art[index].set_contrast(self.contrast)

    def set_theme(self, colors):
        self.improv.set_theme(colors)
        self.contrast = colors['bg'] == '#000000'
        for box, (index, *_) in zip(self.boxes, PEDALS):
            finish, accent = BRANDS[index][2:4]
            palette = dict(bg=finish, panel=finish, inset='#101b1b', hover='#46544e',
                           border='#82928a', accent=accent, text='#fff5de', muted='#d2d7c8')
            if self.contrast:
                palette.update(bg='#000000', panel='#000000', inset='#000000', hover='#222222',
                               border='#ffffff', accent='#ffe66d', text='#ffffff', muted='#ffffff')
            box.configure(bg=palette['panel'])
            self.art[index].set_contrast(self.contrast)
            self.dials[index].set_theme(palette)
            self.switches[index].set_theme(palette)
            self.draw_plate(index)

    def toggle_rack(self):
        # Preserve tails/settings and all individual amounts for an A/B comparison.
        self.panel.enabled.set('Bypass' if self.panel.enabled.get() == 'Enabled' else 'Enabled')
        self.panel.changed()

    def refresh(self):
        self.improv.refresh()
        enabled = self.panel.enabled.get() == 'Enabled'
        self.rack_button.configure(text='FX on / bypass all' if enabled else 'FX bypassed / enable')
        for index, switch in self.switches.items():
            active = enabled and any(self.panel.values[name].get() > 0 for name in WET_FIELDS[index])
            if self._active.get(index) != active:
                switch.configure(text='On / bypass' if active else 'Off / engage', active=active)
                self._active[index] = active

    def animate(self, now, playing=False):
        self.improv.animate(now, playing)
        for index, dial in self.dials.items():
            dial.animate(now, playing=playing, enabled=self._active.get(index, False), motion=self.panel.motion.get())
