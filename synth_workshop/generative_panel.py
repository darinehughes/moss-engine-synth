"""Optional adaptive effects and held-note predictions; no audio/device access."""
from dataclasses import asdict
import math
import tkinter as tk
from .lore_ui import panel_heading
from tkinter import ttk

from .generative import GenerativeSettings


SLIDERS = (('fx_influence', 'FX influence'), ('arp_influence', 'Prediction influence'),
           ('surprise', 'Surprise'))
LOCKS = (('lock_reverb', 'Space / atmosphere'), ('lock_delay', 'Echo / pulse / stereo'),
         ('lock_tone', 'Tone / drive / compression'), ('lock_feedback', 'Feedback'))
TOGGLES = ('adaptive', 'predictive', 'predictive_fx', 'freeze_learning') + tuple(name for name, _ in LOCKS)


def _field(value, name, default=None):
    return value.get(name, default) if isinstance(value, dict) else getattr(value, name, default)


def _number(value, fallback=0.0):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return float(value)
    return fallback


class GenerativePanel:
    def __init__(self, root, on_change, on_status, *, on_awesome, on_undo, on_forget,
                 on_save_pipeline, on_load_pipeline, on_compare=None):
        self.root, self.on_change, self.on_status = root, on_change, on_status
        self.on_awesome, self.on_undo, self.on_forget = on_awesome, on_undo, on_forget
        self.on_save_pipeline, self.on_load_pipeline = on_save_pipeline, on_load_pipeline
        self.on_compare = on_compare or (lambda: None)
        defaults = GenerativeSettings()
        self.toggles = {name: tk.StringVar(root, 'On' if getattr(defaults, name) else 'Off') for name in TOGGLES}
        self.values = {name: tk.DoubleVar(root, getattr(defaults, name)) for name, _ in SLIDERS}
        self.seed = defaults.seed
        self.loading = False
        self.labels, self.buttons = {}, {}
        self.controls = {}
        self.undo_button = None
        self._undo_available = False
        self.awesome_status = tk.StringVar(root, 'Make Awesome explores atmosphere, drive, pulse and echoes. Compare, adjust the mix, then Keep that!')
        self.status = tk.StringVar(root, 'Ready to learn as you play. Adaptive FX and note prediction start off.')
        self.effective_status = tk.StringVar(root, 'Effective effects appear here while you play.')

    def _toggle(self, parent, name, label, *, row, column=0):
        cell = ttk.Frame(parent, style='Card.TFrame')
        cell.grid(row=row, column=column, sticky='w', padx=(0, 14), pady=3)
        ttk.Label(cell, text=label, style='Card.TLabel').pack(side='left', padx=(0, 7))
        combo = ttk.Combobox(cell, textvariable=self.toggles[name], values=('Off', 'On'),
                             state='readonly', width=5)
        combo.pack(side='left')
        combo.bind('<<ComboboxSelected>>', lambda event: self.changed())
        self.controls[name] = combo

    def _slider(self, parent, name, label, *, row):
        cell = ttk.Frame(parent, style='Card.TFrame')
        cell.grid(row=row, column=0, columnspan=2, sticky='ew', pady=5)
        cell.columnconfigure(1, weight=1)
        ttk.Label(cell, text=label, style='Card.TLabel', width=19).grid(row=0, column=0, sticky='w')
        ttk.Scale(cell, from_=0, to=1, variable=self.values[name],
                  command=lambda value: self.changed()).grid(row=0, column=1, sticky='ew', padx=8)
        label_widget = ttk.Label(cell, text='', style='CardAccent.TLabel', width=5, anchor='e')
        label_widget.grid(row=0, column=2, sticky='e')
        self.labels[name] = label_widget

    def build(self, parent, row=4, *, show_actions=True):
        self.loading = True
        try:
            frame = ttk.Frame(parent, padding=14, style='Card.TFrame')
            frame.grid(row=row, column=0, sticky='ew', pady=(12, 0))
            frame.columnconfigure(0, weight=1)
            frame.columnconfigure(1, weight=1)
            panel_heading(frame, 'Generative').grid(
                row=0, column=0, columnspan=2, sticky='w', pady=(0, 8))

            left = ttk.Frame(frame, style='Card.TFrame')
            left.grid(row=1, column=0, sticky='new', padx=(0, 18))
            right = ttk.Frame(frame, style='Card.TFrame')
            right.grid(row=1, column=1, sticky='new')
            for side in (left, right):
                side.columnconfigure(0, weight=1)
                side.columnconfigure(1, weight=1)
            self._toggle(left, 'adaptive', 'Adaptive FX', row=0)
            self._toggle(left, 'predictive_fx', 'Predictive FX', row=0, column=1)
            self._slider(left, 'fx_influence', 'FX influence', row=1)
            ttk.Label(left, text='Keep these effects fixed (On = locked)', style='Hint.TLabel').grid(
                row=2, column=0, columnspan=2, sticky='w', pady=(4, 2))
            for index, (name, label) in enumerate(LOCKS):
                self._toggle(left, name, label, row=3 + index // 2, column=index % 2)
            self._toggle(right, 'predictive', 'Note prediction', row=0)
            self._slider(right, 'arp_influence', 'Prediction influence', row=1)
            self._slider(right, 'surprise', 'Surprise', row=2)
            ttk.Label(right, text='Learns recurring interval/rhythm sequences. Arp varies notes you hold and their octaves; Duet follows its chosen key and scale.',
                      style='Hint.TLabel', wraplength=420).grid(row=3, column=0, columnspan=2, sticky='w', pady=(6, 0))

            learning = ttk.Frame(frame, style='Card.TFrame')
            learning.grid(row=2, column=0, columnspan=2, sticky='ew', pady=(10, 5))
            self._toggle(learning, 'freeze_learning', 'Freeze learning', row=0)
            ttk.Label(learning, text='Pause learning; keep playing.', style='Hint.TLabel').grid(
                row=0, column=1, sticky='w', padx=(0, 14))
            self.buttons['forget'] = ttk.Button(learning, text='Clear learning', command=self.on_forget)
            self.buttons['forget'].grid(row=0, column=2, sticky='w')

            if show_actions:
                actions = ttk.Frame(frame, style='Card.TFrame')
                actions.grid(row=3, column=0, columnspan=2, sticky='ew', pady=(5, 8))
                self.buttons['awesome'] = ttk.Button(actions, text='Make Awesome', style='Play.TButton', command=self.on_awesome)
                self.buttons['awesome'].pack(side='left', padx=(0, 8))
                self.buttons['compare'] = ttk.Button(actions, text='Hear original', command=self.on_compare, state='disabled')
                self.buttons['compare'].pack(side='left', padx=(0, 8))
                self.undo_button = ttk.Button(actions, text='Undo', command=self._undo)
                self.buttons['undo'] = self.undo_button
                self.undo_button.pack(side='left', padx=(0, 8))
                self.buttons['save'] = ttk.Button(actions, text='Save sound...', command=self.on_save_pipeline)
                self.buttons['save'].pack(side='right')
                self.buttons['load'] = ttk.Button(actions, text='Load sound...', command=self.on_load_pipeline)
                self.buttons['load'].pack(side='right', padx=(0, 8))

            ttk.Label(frame, textvariable=self.awesome_status, style='CardAccent.TLabel', wraplength=820).grid(
                row=4, column=0, columnspan=2, sticky='w', pady=(0, 6))
            ttk.Label(frame, textvariable=self.status, style='CardMuted.TLabel', wraplength=820).grid(
                row=5, column=0, columnspan=2, sticky='w', pady=(0, 4))
            ttk.Label(frame, textvariable=self.effective_status, style='CardMuted.TLabel', wraplength=820).grid(
                row=6, column=0, columnspan=2, sticky='w', pady=(0, 4))
            ttk.Label(frame, text='Your FX knobs stay at their base values. Adaptive FX shapes the sound around them; locks keep chosen effects fixed.',
                      style='Hint.TLabel', wraplength=820).grid(row=7, column=0, columnspan=2, sticky='w')
            self._update_labels()
            self.set_undo_available(self._undo_available)
        finally:
            self.loading = False

    def current(self):
        switches = {}
        for name, variable in self.toggles.items():
            value = variable.get()
            if value not in ('Off', 'On'):
                raise ValueError(f'{name} must be Off or On.')
            switches[name] = value == 'On'
        return GenerativeSettings(**switches, **{name: variable.get() for name, variable in self.values.items()},
                                  seed=self.seed)

    def _update_labels(self):
        for name, label in self.labels.items():
            label.configure(text=f'{self.values[name].get() * 100:.0f}%')

    def changed(self):
        if self.loading:
            return
        try:
            settings = self.current()
            self._update_labels()
        except (ValueError, TypeError, tk.TclError) as error:
            self.on_status(f'Generative controls need attention: {error}')
            return
        self.on_change(settings)

    def apply(self, settings, notify=True):
        if not isinstance(settings, GenerativeSettings):
            raise TypeError('Expected GenerativeSettings.')
        settings = GenerativeSettings(**asdict(settings))  # Validate before changing any displayed value.
        self.loading = True
        try:
            for name, variable in self.toggles.items():
                variable.set('On' if getattr(settings, name) else 'Off')
            for name, variable in self.values.items():
                variable.set(getattr(settings, name))
            self.seed = settings.seed
            self._update_labels()
        finally:
            self.loading = False
        if notify:
            self.on_change(settings)

    def _undo(self):
        if self._undo_available:
            self.on_undo()

    def set_undo_available(self, available):
        self._undo_available = bool(available)
        if self.undo_button is not None:
            self.undo_button.configure(state='normal' if self._undo_available else 'disabled')

    def set_awesome_state(self, text, *, available=False, original=False):
        self.awesome_status.set(text)
        if 'compare' in self.buttons:
            self.buttons['compare'].configure(state='normal' if available else 'disabled',
                                               text='Hear awesome' if original else 'Hear original')

    def update_status(self, snapshot):
        if snapshot is None:
            return
        notes = max(0, int(_number(_field(snapshot, 'notes_seen', 0))))
        transitions = max(0, int(_number(_field(snapshot, 'transitions', 0))))
        confidence = min(1, max(0, _number(_field(snapshot, 'confidence', 0))))
        activity = str(_field(snapshot, 'activity_label', 'Waiting for notes'))[:140]
        activity += ' | ' + str(_field(snapshot, 'forecast', 'Predictive FX off'))
        settings = _field(snapshot, 'settings')
        enabled = (_field(settings, 'adaptive', self.toggles['adaptive'].get() == 'On') or
                   _field(settings, 'predictive', self.toggles['predictive'].get() == 'On') or
                   _field(settings, 'predictive_fx', self.toggles['predictive_fx'].get() == 'On'))
        frozen = _field(settings, 'freeze_learning', self.toggles['freeze_learning'].get() == 'On')
        learning = 'Learning off' if not enabled else 'Learning paused' if frozen else 'Learning as you play'
        self.status.set(f'{learning} | Observed notes {notes} | Learned steps {transitions} | Learning depth {confidence:.0%} | {activity}')
        effects = _field(snapshot, 'effective_fx')
        if effects is None:
            self.effective_status.set('Effective effects appear here while you play.')
        elif not _field(effects, 'enabled', False):
            self.effective_status.set('Effective FX: bypassed. Your base settings are preserved.')
        else:
            reverb = _number(_field(effects, 'reverb'))
            delay = _number(_field(effects, 'delay'))
            delay_ms = _number(_field(effects, 'delay_ms'))
            tone = _number(_field(effects, 'tone_hz'))
            feedback = _number(_field(effects, 'feedback'))
            self.effective_status.set(f'Effective FX: reverb {reverb:.0%} | delay {delay:.0%} at {delay_ms:.0f} ms | tone {tone:.0f} Hz | feedback {feedback:.0%}')
