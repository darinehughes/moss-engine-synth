"""A compact soundscape chooser; detailed FX controls remain in the pedalboard."""
import time
import tkinter as tk
from tkinter import ttk
from .soundscapes import SOUNDSCAPES, TIPS, choose_soundscape, soundscape_depth
from .space_journey import SpaceJourney, TRAVEL_SECONDS


class SoundscapePanel:
    def __init__(self, root, app):
        self.root, self.app = root, app
        self.choice = tk.StringVar(root, 'Choose a soundscape...')
        self.depth = tk.DoubleVar(root, 100.)
        self.depth_text = tk.StringVar(root, '100%')
        self.tip = tk.StringVar(root, 'Turn a few notes into a landscape. Choose one, play, then leave a little space.')
        self._before = self._target = self._applied = None
        self.destination = tk.StringVar(root, 'Night Lens Prism')
        self.pace = tk.StringVar(root, '16 seconds')
        self.travel = tk.DoubleVar(root, 0.)
        self.travel_text = tk.StringVar(root, 'Here')
        self.journey_hint = tk.StringVar(root, 'Choose a starting soundscape above, then a destination texture. Echo rhythm stays steady.')
        self._journey = None;self._position = 0.;self._travelling = False
        self._travel_started = self._travel_from = 0.
        self.held_level = tk.DoubleVar(root, 50.)
        self.held_level_text = tk.StringVar(root, '50%')
        self.hold_hint = tk.StringVar(root, 'Play a chord, let it bloom, then hold its atmosphere while you play above it.')

    def build(self, parent, row=6):
        self.frame = ttk.Frame(parent, style='Card.TFrame', padding=(0, 8))
        self.frame.grid(row=row, column=0, sticky='ew');self.frame.columnconfigure(0, weight=1)
        top = ttk.Frame(self.frame, style='Card.TFrame');top.grid(row=0, column=0, sticky='w')
        ttk.Label(top, text='SOUNDSCAPES', style='CardHeading.TLabel').pack(side='left', padx=(0, 10))
        self.combo = ttk.Combobox(top, textvariable=self.choice, values=tuple(SOUNDSCAPES), state='readonly', width=25)
        self.combo.pack(side='left');self.combo.bind('<<ComboboxSelected>>', self.choose)
        self.undo_button = ttk.Button(top, text='Undo soundscape', command=self.undo)
        self.undo_button.pack(side='left', padx=(8, 0))
        self.journey_button = ttk.Button(top, text='Journey / Hold...', command=self.toggle_journey)
        self.journey_button.pack(side='left', padx=(8, 0))
        mix = ttk.Frame(self.frame, style='Card.TFrame');mix.grid(row=1, column=0, sticky='ew', pady=5)
        mix.columnconfigure(1, weight=1)
        ttk.Label(mix, text='Depth', style='Card.TLabel').grid(row=0, column=0, padx=(0, 10))
        self.slider = ttk.Scale(mix, from_=0, to=100, variable=self.depth, command=self.change_depth)
        self.slider.grid(row=0, column=1, sticky='ew')
        ttk.Label(mix, textvariable=self.depth_text, style='Card.TLabel', width=5).grid(row=0, column=2, padx=8)
        ttk.Label(self.frame, textvariable=self.tip, style='Hint.TLabel', wraplength=740).grid(row=2, column=0, sticky='w')
        self.build_journey()
        self.refresh()

    def choose(self, event=None):
        self.pause_travel(reset=True)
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

    def _apply(self, settings, *, gesture=False):
        self._applied = settings
        if gesture:self.app.apply_soundscape_frame(settings)
        else:self.app.effects.apply(settings)
        self.depth_text.set(f'{self.depth.get():.0f}%')
        self.refresh()

    def change_depth(self, value):
        if self._target is None:return
        # Guard against an external load between the UI poll and this callback.
        if self.app.effects.current() != self._applied:self.refresh();return
        self.pause_travel(reset=True)
        try:self._apply(soundscape_depth(self._target, float(value)/100))
        except (ValueError, tk.TclError) as error:self.app.status.set(str(error))

    def undo(self):
        self.pause_travel(reset=True)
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
            self.pause_travel(reset=True)
            self._before = self._target = self._applied = None
            self.choice.set('Your current effects')
            self.tip.set('Your effects changed elsewhere. Choose a soundscape to explore again; Save my sound keeps your current setup.')
        if hasattr(self, 'slider'):
            self.slider.state(['!disabled'] if self._target is not None and not self._travelling else ['disabled'])
            self.undo_button.state(['!disabled'] if self._before is not None else ['disabled'])

        if hasattr(self, 'travel_slider'):
            ready = self._target is not None and self.app.effects.current().enabled
            self.travel_slider.state(['!disabled'] if ready else ['disabled'])
            self.travel_button.state(['!disabled'] if ready and not self._travelling and self._position < 1 else ['disabled'])
            self.pause_button.state(['!disabled'] if self._travelling else ['disabled'])
            self.home_button.state(['!disabled'] if ready and self._journey is not None else ['disabled'])
        if hasattr(self, 'hold_button'):
            status = self.app.live.held_space_status
            ready = self.app.live.active and self.app.effects.current().enabled and status.ready
            self.hold_button.state(['!disabled'] if ready else ['disabled'])
            self.release_button.state(['!disabled'] if status.held else ['disabled'])
            text = {
                'holding': 'Space held. Play fresh notes above it; Let it go fades the bed away. STOP clears everything.',
                'releasing': 'Letting the held space fade away...',
                'ready': 'Ready to hold. Play a chord, let it bloom, then Hold this space.',
                'empty': 'Play a chord first and let it bloom. Hold this space keeps a soft bed under fresh notes.',
            }[status.state]
            if not self.app.effects.current().enabled:text = 'Choose a soundscape above to use the Hearth Lantern.'
            if self.hold_hint.get() != text:self.hold_hint.set(text)
            label = 'Journey / Held...' if status.held else 'Journey / Hold...'
            if str(self.journey_button.cget('text')) != label:self.journey_button.configure(text=label)

    def build_journey(self):
        self.journey_frame = ttk.Frame(self.frame, style='Card.TFrame', padding=(0, 8))
        self.journey_frame.columnconfigure(0, weight=1)
        heading = ttk.Frame(self.journey_frame, style='Card.TFrame');heading.grid(row=0, column=0, sticky='w')
        ttk.Label(heading, text='Head toward', style='Card.TLabel').pack(side='left', padx=(0, 8))
        self.destination_combo = ttk.Combobox(heading, textvariable=self.destination, values=tuple(SOUNDSCAPES), state='readonly', width=25)
        self.destination_combo.pack(side='left');self.destination_combo.bind('<<ComboboxSelected>>', self.new_destination)
        pace = ttk.Combobox(heading, textvariable=self.pace, values=tuple(TRAVEL_SECONDS), state='readonly', width=12)
        pace.pack(side='left', padx=8);pace.bind('<<ComboboxSelected>>', lambda event:self.pause_travel())
        lane = ttk.Frame(self.journey_frame, style='Card.TFrame');lane.grid(row=1, column=0, sticky='ew', pady=5);lane.columnconfigure(1, weight=1)
        ttk.Label(lane, text='Here', style='Card.TLabel').grid(row=0, column=0, padx=(0, 8))
        self.travel_slider = ttk.Scale(lane, from_=0, to=100, variable=self.travel, command=self.seek)
        self.travel_slider.grid(row=0, column=1, sticky='ew')
        ttk.Label(lane, text='There', style='Card.TLabel').grid(row=0, column=2, padx=8)
        ttk.Label(lane, textvariable=self.travel_text, style='Card.TLabel', width=5).grid(row=0, column=3)
        actions = ttk.Frame(self.journey_frame, style='Card.TFrame');actions.grid(row=2, column=0, sticky='w')
        self.travel_button = ttk.Button(actions, text='Drift there', command=self.start_travel);self.travel_button.pack(side='left', padx=(0, 6))
        self.pause_button = ttk.Button(actions, text='Pause here', command=self.pause_travel);self.pause_button.pack(side='left', padx=(0, 6))
        self.home_button = ttk.Button(actions, text='Back to start', command=self.return_home);self.home_button.pack(side='left', padx=(0, 6))
        ttk.Label(self.journey_frame, textvariable=self.journey_hint, style='Hint.TLabel', wraplength=740).grid(row=3, column=0, sticky='w', pady=(4, 0))
        self.build_hold()

    def build_hold(self):
        frame = self.hold_frame = ttk.Frame(self.journey_frame, style='Card.TFrame', padding=(0, 10))
        frame.grid(row=4, column=0, sticky='ew');frame.columnconfigure(0, weight=1)
        ttk.Label(frame, text='HEARTH LANTERN / HELD SPACE', style='CardHeading.TLabel').grid(row=0, column=0, sticky='w')
        controls = ttk.Frame(frame, style='Card.TFrame');controls.grid(row=1, column=0, sticky='ew', pady=5)
        controls.columnconfigure(3, weight=1)
        self.hold_button = ttk.Button(controls, text='Hold this space', command=self.hold)
        self.hold_button.grid(row=0, column=0, padx=(0, 6))
        self.release_button = ttk.Button(controls, text='Let it go', command=self.release_hold)
        self.release_button.grid(row=0, column=1, padx=(0, 12))
        ttk.Label(controls, text='Bed level', style='Card.TLabel').grid(row=0, column=2, padx=(0, 8))
        self.held_slider = ttk.Scale(controls, from_=0, to=100, variable=self.held_level, command=self.change_held_level)
        self.held_slider.grid(row=0, column=3, sticky='ew')
        ttk.Label(controls, textvariable=self.held_level_text, width=5, style='Card.TLabel').grid(row=0, column=4, padx=8)
        ttk.Label(frame, textvariable=self.hold_hint, style='Hint.TLabel', wraplength=740).grid(row=2, column=0, sticky='w')
        ttk.Label(frame, text='Keep That! records the held bed. Save my sound stores settings, without frozen audio.',
                  style='Hint.TLabel', wraplength=740).grid(row=3, column=0, sticky='w', pady=(4, 0))
        pedals = ttk.Frame(frame, style='Card.TFrame');pedals.grid(row=4, column=0, sticky='w', pady=(8, 4))
        ttk.Label(pedals, text='Use a MIDI pedal', style='Card.TLabel').pack(side='left', padx=(0, 8))
        self.learn_pedal_button = ttk.Button(pedals, text='Learn pedal', command=self.app.live.learn_hold_pedal)
        self.learn_pedal_button.pack(side='left', padx=(0, 6))
        ttk.Button(pedals, text='Cancel learn', command=self.app.live.cancel_hold_learn).pack(side='left', padx=(0, 6))
        self.clear_pedal_button = ttk.Button(pedals, text='Clear pedal', command=self.app.live.clear_hold_pedal)
        self.clear_pedal_button.pack(side='left')
        ttk.Label(frame, textvariable=self.app.live.hold_pedal_status, style='Hint.TLabel', wraplength=740).grid(row=5, column=0, sticky='w')

    def hold(self):
        if self.app.live.capture_space():
            self.app.status.set('Holding the recent atmosphere. Let it go fades the bed; STOP clears it.')
        else:self.app.status.set('Play a live chord with a soundscape first, then hold its atmosphere. No sound was started.')
        self.refresh()

    def release_hold(self):
        self.app.live.release_space()
        self.app.status.set('Letting the held space fade away. Your live notes keep playing.')
        self.refresh()

    def change_held_level(self, value):
        try:
            amount = float(value)/100
            self.app.live.set_held_space_level(amount)
            self.held_level_text.set(f'{amount*100:.0f}%')
        except (ValueError, tk.TclError) as error:self.app.status.set(str(error))

    def toggle_journey(self):
        if self.journey_frame.winfo_manager():self.journey_frame.grid_remove()
        else:self.journey_frame.grid(row=3, column=0, sticky='ew')
        self.refresh()

    def new_destination(self, event=None):
        self.pause_travel(reset=True)
        self.journey_hint.set('Ready for '+self.destination.get()+'. Move Here / There, or press Drift there. Echo rhythm stays steady.')
        self.refresh()

    def _ready(self):
        if self._target is None or self.app.effects.current() != self._applied:
            self.refresh();return False
        if not self._target.enabled:return False
        if self._journey is None:
            self._journey = SpaceJourney(self.app.effects.current(), self.destination.get())
            self._position = 0.;self.travel.set(0.)
        return True

    def _arrive(self, position):
        settings = self._journey.at(position)
        self._position = position
        self.travel.set(position*100);self.travel_text.set(f'{position*100:.0f}%')
        self._target = settings;self.depth.set(100.)
        self.choice.set('Your travelling mix')
        self._apply(settings, gesture=True)
        self.tip.set('Travelling toward '+self._journey.destination+'. Your echo rhythm and other pedals stay steady.')

    def seek(self, value):
        try:
            self.pause_travel()
            if self._ready():self._arrive(float(value)/100)
            self.refresh()
        except (ValueError, tk.TclError) as error:self.app.status.set(str(error))

    def start_travel(self):
        try:
            if not self._ready():return
            self._duration = TRAVEL_SECONDS[self.pace.get()]
            self._travel_from = self._position;self._travel_started = time.monotonic()
            self._travelling = self._position < 1
            self.journey_hint.set('Drifting toward '+self._journey.destination+'. Pause here holds this texture; STOP also ends the journey.')
            self.refresh()
        except (ValueError, KeyError, tk.TclError) as error:self.app.status.set(str(error))

    def advance(self, now=None):
        if not self._travelling:return
        if getattr(self.app, '_closing', False) or self.app.effects.current() != self._applied:
            self.pause_travel(reset=True);self.refresh();return
        position = SpaceJourney.progress(self._travel_from, (time.monotonic() if now is None else now)-self._travel_started, self._duration)
        if position >= 1:self._travelling = False
        self._arrive(position)
        if not self._travelling:
            self.journey_hint.set('Arrived at '+self._journey.destination+' texture, with your echo rhythm preserved. Save my sound keeps this point.')
        self.refresh()

    def pause_travel(self, reset=False):
        self._travelling = False
        if reset:
            self._journey = None;self._position = 0.;self.travel.set(0.);self.travel_text.set('Here')
        elif self._journey is not None:
            self.journey_hint.set('Paused here. Drift there continues; Back to start returns to the first texture.')

    def return_home(self):
        if self._journey is None:return
        if self.app.effects.current() != self._applied:self.refresh();return
        self.pause_travel();self._arrive(0.);self.refresh()
