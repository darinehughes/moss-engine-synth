"""A compact soundscape chooser; detailed FX controls remain in the pedalboard."""
import tkinter as tk
from tkinter import ttk
from .soundscapes import SOUNDSCAPES, TIPS, choose_soundscape, soundscape_depth


class SoundscapePanel:
    def __init__(self, root, app):
        self.root, self.app = root, app
        self.choice = tk.StringVar(root, 'Choose a soundscape...')
        self.depth = tk.DoubleVar(root, 100.)
        self.depth_text = tk.StringVar(root, '100%')
        self.tip = tk.StringVar(root, 'Turn a few notes into a landscape. Choose one, play, then leave a little space.')
        self._before = self._target = self._applied = None

    def build(self, parent, row=6):
        self.frame = ttk.Frame(parent, style='Card.TFrame', padding=(0, 8))
        self.frame.grid(row=row, column=0, sticky='ew');self.frame.columnconfigure(0, weight=1)
        top = ttk.Frame(self.frame, style='Card.TFrame');top.grid(row=0, column=0, sticky='w')
        ttk.Label(top, text='SOUNDSCAPES', style='CardHeading.TLabel').pack(side='left', padx=(0, 10))
        self.combo = ttk.Combobox(top, textvariable=self.choice, values=tuple(SOUNDSCAPES), state='readonly', width=25)
        self.combo.pack(side='left');self.combo.bind('<<ComboboxSelected>>', self.choose)
        self.undo_button = ttk.Button(top, text='Undo soundscape', command=self.undo)
        self.undo_button.pack(side='left', padx=(8, 0))
        mix = ttk.Frame(self.frame, style='Card.TFrame');mix.grid(row=1, column=0, sticky='ew', pady=5)
        mix.columnconfigure(1, weight=1)
        ttk.Label(mix, text='Depth', style='Card.TLabel').grid(row=0, column=0, padx=(0, 10))
        self.slider = ttk.Scale(mix, from_=0, to=100, variable=self.depth, command=self.change_depth)
        self.slider.grid(row=0, column=1, sticky='ew')
        ttk.Label(mix, textvariable=self.depth_text, style='Card.TLabel', width=5).grid(row=0, column=2, padx=8)
        ttk.Label(self.frame, textvariable=self.tip, style='Hint.TLabel', wraplength=740).grid(row=2, column=0, sticky='w')
        self.refresh()

    def choose(self, event=None):
        try:
            current = self.app.effects.current()
            if self._applied is not None and current != self._applied:self._before = None
            target = choose_soundscape(current, self.choice.get())
            # One undo returns to the sound before this browsing session.
            if self._before is None:self._before = current
            self._target = target;self.depth.set(100.)
            self._apply(target)
            self.tip.set(TIPS[self.choice.get()]+' Depth blends the space. Other pedals stay as set.')
            self.app.status.set(self.choice.get()+': '+TIPS[self.choice.get()]+' Save my sound keeps these effects.')
        except (ValueError, tk.TclError) as error:self.app.status.set(str(error))

    def _apply(self, settings):
        self._applied = settings
        self.app.effects.apply(settings)
        self.depth_text.set(f'{self.depth.get():.0f}%')
        self.refresh()

    def change_depth(self, value):
        if self._target is None:return
        # Guard against an external load between the UI poll and this callback.
        if self.app.effects.current() != self._applied:self.refresh();return
        try:self._apply(soundscape_depth(self._target, float(value)/100))
        except (ValueError, tk.TclError) as error:self.app.status.set(str(error))

    def undo(self):
        if self._before is None:return
        if self.app.effects.current() != self._applied:self.refresh();return
        previous = self._before
        self._before = self._target = self._applied = None
        self.app.effects.apply(previous)
        self.choice.set('Choose a soundscape...')
        self.tip.set('Your previous effects are back. Your instrument and playing were kept throughout.')
        self.app.status.set('Soundscape undone. Previous effects restored.');self.refresh()

    def refresh(self):
        if self._applied is not None and self.app.effects.current() != self._applied:
            self._before = self._target = self._applied = None
            self.choice.set('Your current effects')
            self.tip.set('Your effects changed elsewhere. Choose a soundscape to explore again; Save my sound keeps your current setup.')
        if hasattr(self, 'slider'):
            self.slider.state(['!disabled'] if self._target is not None else ['disabled'])
            self.undo_button.state(['!disabled'] if self._before is not None else ['disabled'])
