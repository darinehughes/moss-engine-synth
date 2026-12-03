"""A compact, reversible performance gesture; all methods run on Tk's thread."""
import math
import tkinter as tk
from tkinter import ttk
from .mesi_journey import journey, stage


class MesiControl:
    def __init__(self, root, app):
        self.app = app
        self.amount = tk.DoubleVar(root, 0.)
        self.caption = tk.StringVar(root, 'Hearth')
        self.listening = tk.StringVar(root, 'Band: ready for your first note')
        self.base = self.result = None
        self.pending = None
        self.applying = False

    def current(self):
        return (self.app.effects.current(), self.app.generative_panel.current(),
                self.app.live.duet_settings)

    def build(self, parent):
        self.frame = ttk.Frame(parent, style='Card.TFrame')
        self.frame.pack(fill='x', pady=(6,0))
        self.frame.columnconfigure(1, weight=1)
        ttk.Label(self.frame, text='GET MESI', style='CardHeading.TLabel').grid(row=0,column=0,padx=(0,12))
        self.scale = ttk.Scale(self.frame, from_=0, to=100, variable=self.amount,
                               command=self.request, takefocus=True)
        self.scale.grid(row=0,column=1,sticky='ew')
        ttk.Label(self.frame,textvariable=self.caption,width=14,style='CardAccent.TLabel').grid(row=0,column=2,padx=8)
        self.home = ttk.Button(self.frame,text='Back home',command=lambda:self.request(0))
        self.home.grid(row=0,column=3)
        ttk.Label(self.frame,text='Hearth  /  Wander  /  Wild  /  Otherworldly',
                  style='Hint.TLabel').grid(row=1,column=0,columnspan=2,sticky='w')
        self.status_label = ttk.Label(self.frame,textvariable=self.listening,style='CardAccent.TLabel')
        self.status_label.grid(row=1,column=2,columnspan=2,sticky='e')

    def request(self, value):
        value = float(value)
        if not math.isfinite(value) or not 0<=value<=100:
            raise ValueError('Get MESI needs a value from 0 to 100.')
        if self.base is None:
            self.base = self.current()
        self.amount.set(value)
        self.caption.set(stage(value/100))
        self.pending = value/100

    def reset(self):
        if self.applying:
            return
        self.base = self.result = self.pending = None
        self.amount.set(0.)
        self.caption.set('Hearth')

    def flush(self):
        """Coalesce dragging to one update per UI poll; save flushes it too."""
        if self.pending is None:
            return
        amount, self.pending = self.pending, None
        result = journey(self.base, amount)
        self.applying = True
        try:
            fx, gen, duet = result
            app = self.app
            if app.effects.current()!=fx:
                # The established live FX gesture path preserves notes/tails.
                app.apply_soundscape_frame(fx)
            if app.generative_panel.current()!=gen:
                app.generative_panel.apply(gen, notify=False)
                app.live.set_generative(gen)
            if app.live.duet_settings!=duet:
                app.live.set_duet(duet)
            app._mark_sound_edited()
            self.result = result
            app.status.set('Back home: your starting sound restored.' if amount==0 else
                           'Get MESI: '+stage(amount)+'. Back home restores this journey; Save my sound keeps this version.')
        finally:
            self.applying = False

    def refresh(self):
        # Direct settings paths (e.g. MIDI learn) can bypass ordinary callbacks.
        if self.result is not None and self.current()!=self.result:
            self.reset()
        duet = self.app.live.duet_settings
        runtime = self.app.live.runtime.duet
        if not duet.enabled:
            text = 'Solo / choose a Song Garden for the band'
        elif duet.behavior!='Grow a song':
            text = runtime.activity
        elif not runtime.snapshot[0]:
            text = 'Band: ready for your first note'
        else:
            text = runtime.backing.rhythm.performance.label
        if self.listening.get()!=text:
            self.listening.set(text)
