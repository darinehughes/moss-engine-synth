"""Playable views of the existing band and learning controls; Tk thread only.

These are performance controllers, not additional processors in the audio chain.
Variables, callbacks and persistence belong to the original panels.
"""
import tkinter as tk
from tkinter import ttk
from .pedal_art import PedalArt
from .pedal_ui import RotaryDial, PedalSwitch
from .fx_pedal import BRANDS


class GenerativePedals:
    def __init__(self, parent, app):
        self.app = app
        self.gen, self.band = app.generative_panel, app.duet_panel
        self.frame = ttk.Frame(parent, style='Card.TFrame')
        self.frame.grid(row=2, column=0, columnspan=3, sticky='ew', pady=(8, 10))
        header = ttk.Frame(self.frame, style='Card.TFrame')
        header.grid(row=0, column=0, columnspan=3, sticky='ew', padx=4, pady=(0, 6))
        ttk.Label(header, text='YOUR IMPROV PEDALS', style='CardHeading.TLabel').pack(side='left')
        ttk.Button(header, text='Fine tune learning', command=lambda: app.show_page('generative')).pack(side='right')
        self.boxes, self.art, self.dials, self.switches, self.hints = {}, {}, {}, {}, {}
        self._states = {}
        specs = (
            ('band', 5, 'Moss & Muse', 'YOUR MUSICAL COMPANION', (
                ('Company', 'Sparse / full', self.band.values['density'], self.band.changed),
                ('Adventure', 'Familiar / exploring', self.band.values['adventure'], self.band.changed))),
            ('notes', 6, 'Night Lens Oracle', 'NOTES THAT LEARN YOUR PLAYING', (
                ('Instinct', 'Follow learned phrases', self.gen.values['arp_influence'], self.gen.changed),
                ('Surprise', 'Familiar / unexpected', self.gen.values['surprise'], self.gen.changed))),
            ('fx', 8, "Angler's Instinct", 'EFFECTS THAT PLAY ALONG', (
                ('Presence', 'Subtle / expressive', self.gen.values['fx_influence'], self.gen.changed),)),
        )
        for column, (key, index, title, subtitle, knobs) in enumerate(specs):
            self.frame.columnconfigure(column, weight=1, uniform='improv-pedals')
            palette = self.palette(index)
            box = tk.Frame(self.frame, bg=palette['panel'], relief='raised', borderwidth=5)
            box.grid(row=1, column=column, sticky='nsew', padx=4)
            box.columnconfigure(0, weight=1)
            self.boxes[key] = (box, index)
            art = self.art[key] = PedalArt(index, palette['panel'], palette['accent'], total=286,
                                         art_name='moss-and-muse' if key=='band' else None)
            controls = tk.Frame(box, bg=palette['panel'])
            controls.grid(row=0, column=0, sticky='ew')
            for pos, (label, detail, variable, callback) in enumerate(knobs):
                controls.columnconfigure(pos, weight=1, uniform=key)
                dial = RotaryDial(controls, label, detail, variable, 0, 1, variable.get(),
                                  lambda value, callback=callback: callback(), palette,
                                  lambda value: f'{value*100:.0f}%', compact=True)
                # Two controls fit the same enclosure width as one FX pedal.
                dial.canvas.configure(width=125)
                dial.grid(row=0, column=pos, sticky='ew')
                dial.paint_background = lambda canvas, a=art, n=len(knobs), p=pos: a.paint(canvas, 0, 108, columns=n, column=p, shade=.8)
                self.dials[label] = (dial, key)
            art.panel(box, 108, 80).grid(row=1, column=0, sticky='ew')
            art.panel(box, 188, 44, title=title, subtitle=subtitle).grid(row=2, column=0, sticky='ew')
            foot = tk.Frame(box, bg=palette['panel'])
            foot.grid(row=3, column=0, sticky='ew')
            switches = (('adaptive', 'React'), ('predictive_fx', 'Anticipate')) if key=='fx' else ((key, 'Band' if key=='band' else 'Predict'),)
            for pos, (name, label) in enumerate(switches):
                foot.columnconfigure(pos, weight=1, uniform=key)
                switch = PedalSwitch(foot, label, lambda name=name: self.toggle(name), palette,
                                     width=125 if key=='fx' else 220, compact=True)
                switch.grid(row=0, column=pos, sticky='ew')
                switch.paint_background = lambda canvas, a=art, n=len(switches), p=pos: a.paint(canvas, 232, 54, columns=n, column=p)
                self.switches[name] = switch
            hint = tk.StringVar(app.root, '')
            self.hints[key] = hint
            ttk.Label(box, textvariable=hint, style='CardMuted.TLabel', anchor='center',
                      wraplength=245).grid(row=4, column=0, sticky='ew', pady=4)
        self.freeze = ttk.Button(self.boxes['notes'][0], text='Hold learning', command=lambda: self.toggle('freeze_learning'))
        self.freeze.grid(row=5, column=0, pady=(0, 5))
        ttk.Button(self.boxes['band'][0], text='Choose role & instrument', command=lambda: app.show_page('duet')).grid(row=5, column=0, pady=(0, 5))
        ttk.Button(self.boxes['fx'][0], text='Choose what stays fixed', command=lambda: app.show_page('generative')).grid(row=5, column=0, pady=(0, 5))
        self.refresh()

    @staticmethod
    def palette(index, contrast=False):
        finish, accent = BRANDS[index][2:4]
        if index==5:
            finish, accent = '#2d1718', '#ffda94'
        if contrast:
            return dict(bg='#000000', panel='#000000', inset='#000000', hover='#222222',
                        border='#ffffff', accent='#ffe66d', text='#ffffff', muted='#ffffff')
        return dict(bg=finish, panel=finish, inset='#101b1b', hover='#46544e',
                    border='#82928a', accent=accent, text='#fff5de', muted='#d2d7c8')

    def toggle(self, name):
        if name=='band':
            enabled = self.band.enabled.get()!='On'
            self.band.enabled.set('On' if enabled else 'Off')
            if enabled and self.band.values['density'].get()==0:
                self.band.values['density'].set(.55)
            self.band.changed()
        else:
            field = 'predictive' if name=='notes' else name
            variable = self.gen.toggles[field]
            variable.set('Off' if variable.get()=='On' else 'On')
            self.gen.changed()
        self.refresh()

    def refresh(self):
        band, gen = self.app.live.duet_settings, self.gen.current()
        states = dict(band=band.enabled, notes=gen.predictive,
                      adaptive=gen.adaptive, predictive_fx=gen.predictive_fx)
        labels = dict(band='Band', notes='Predict', adaptive='React', predictive_fx='Anticipate')
        for key, active in states.items():
            if self._states.get(key)!=active:
                self.switches[key].configure(text=labels[key]+(' / on' if active else ' / off'), active=active)
                self._states[key] = active
        hints = {
            'band': ('No companion / solo' if not band.enabled else
                     'Company at zero / turn it up' if band.density==0 else
                     band.behavior+' / '+('sequencer' if band.follow=='Sequencer' else 'your keys')),
            'notes': ('Learning held / phrases remembered' if gen.freeze_learning else
                      'Learning your phrases as you play') if gen.predictive else 'Prediction off / your original pattern',
            'fx': ('FX rack bypassed' if not self.app.effects.current().enabled else
                   'Your effect locks stay protected' if gen.adaptive or gen.predictive_fx else 'Your pedal settings stay steady'),
        }
        if gen.predictive and not band.enabled:
            hints['notes'] = ('Held notes / predictive arp' if self.app.live.arp_on else 'Arp off / enable it in Playing tools')
        for key, text in hints.items():
            if self.hints[key].get()!=text:self.hints[key].set(text)
        self.freeze.configure(text='Resume learning' if gen.freeze_learning else 'Hold learning')

    def set_theme(self, colors):
        contrast = colors['bg']=='#000000'
        for key, (box, index) in self.boxes.items():
            box.configure(bg=self.palette(index, contrast)['panel'])
            self.art[key].set_contrast(contrast)
        for dial, key in self.dials.values():
            dial.set_theme(self.palette(self.boxes[key][1], contrast))
        for name, switch in self.switches.items():
            key = 'fx' if name in ('adaptive', 'predictive_fx') else name
            switch.set_theme(self.palette(self.boxes[key][1], contrast))

    def animate(self, now, playing=False):
        for dial, key in self.dials.values():
            enabled = (self._states.get('adaptive') or self._states.get('predictive_fx')) if key=='fx' else self._states.get(key)
            dial.animate(now, playing=playing, enabled=enabled, motion=self.app.effects.motion.get())
