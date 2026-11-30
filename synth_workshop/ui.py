"""The MES desktop front panel. Windows and sound start only through main()."""
from pathlib import Path
from dataclasses import replace
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
from .audio import WindowsPlayer, write_wav, write_midi
from .controller import RenderController
from .engine import make_preview
from .presets import factory, INSTRUMENTS, PresetStore, load_preset
from .live_panel import LivePanel
from .performance import ArpPerformance, EffectPerformance, render_performance
from .effects_panel import EffectsPanel
from .effects import FXSettings
from .generative import GenerativeSettings, make_awesome
from .generative_panel import GenerativePanel
from .pipeline import Pipeline, load_pipeline, save_pipeline
from .branding import set_app_user_model_id, apply_window_icon
from .paths import app_root, resolve_data_dir

APP_ROOT = app_root()
THEMES = {
    'Deep Sea': dict(bg='#071925', panel='#102e3b', inset='#04111e', text='#dfedf0', muted='#9abec6',
                    accent='#8ce1de', hover='#214554', border='#366070', art='deep-sea.jpg'),
    'Moss': dict(bg='#14231d', panel='#20372b', inset='#0e1914', text='#f2eedc', muted='#b7c7b3',
                 accent='#c2d98c', hover='#364e35', border='#455e43', art='moss.jpg'),
    'Pantheon': dict(bg='#101e28', panel='#1b303c', inset='#0c151e', text='#f3ecd9', muted='#b1c4c9',
                    accent='#e5bd72', hover='#344953', border='#455c67', art='pantheon-title.png'),
}
NOTE_NAMES = ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')
SHAPES = ('Single note', 'Major chord', 'Minor chord', 'Suspended chord', 'Little coastal phrase')
CONTROL_ROWS = (
    ('attack_ms', 'Attack', 'How gently the sound begins', 1, 120),
    ('decay', 'Decay / tail', 'Short and damped to long and rounded', .25, 2.5),
    ('brightness', 'Overtone brightness', 'Dark wood to brighter upper modes', 0, 2),
    ('mallet', 'Mallet body', 'The soft wooden knock · marimba only', 0, 2),
    ('room', 'Room amount', '100% recalls the original room taps', 0, 2),
    ('output_db', 'Output level', 'Conservative master level', -48, -6),
)


def note_name(note):
    return f'{NOTE_NAMES[note % 12]}{note // 12 - 1}'


class Workshop:
    def __init__(self, root, silent=False, data_dir=None):
        self.root, self.silent = root, silent
        self.store = PresetStore(resolve_data_dir(data_dir))
        self.controller = RenderController(render_performance)
        self.player = WindowsPlayer()
        self.base_preset = factory()
        self.loading = True
        self.last_audio = None
        self.finish_after = None
        self.art_images = {}
        self.art_error = ''
        self.preset_options = {}
        self.root.title('Moss Engine Synth · MES')
        self.root.geometry('1120x850')
        self.root.minsize(980, 740)
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.bind('<Escape>', lambda event: self.stop())
        self.style = ttk.Style(root)
        self.style.theme_use('clam')
        self.theme = tk.StringVar(root, 'Moss')
        self.instrument = tk.StringVar(root, INSTRUMENTS['marimba'])
        self.preset_choice = tk.StringVar(root, 'Factory · Approved wooden marimba')
        self.preset_name = tk.StringVar(root, 'My wooden marimba')
        self.shape = tk.StringVar(root, SHAPES[0])
        self.octave = tk.StringVar(root, 'C4–C5')
        self.bpm = tk.StringVar(root, '96')
        self.root_note = 60
        self.note_text = tk.StringVar(root, 'Root: C4')
        self.status = tk.StringVar(root, 'Ready. Click a key or Play when you are ready to listen.')
        self.sound_label = tk.StringVar(root, 'Approved wooden marimba · factory')
        self.trim_label = tk.StringVar(root, 'Approved wooden tone · fixed −3 dB performance trim')
        self.values = {field: tk.DoubleVar(root, getattr(self.base_preset, field))
                       for field, *_ in CONTROL_ROWS}
        self.value_labels, self.sliders = {}, {}
        self.active_midi_notes = set()
        self.live = LivePanel(root, self.base_preset, self.bpm, self.store.directory / 'midi' / 'controls.json',
                              silent=silent, on_parameter=self.midi_parameter, on_note=self.midi_note,
                              on_status=self.status.set, before_start=self._stop_preview)
        self.effects = EffectsPanel(root, self.effects_changed, self.status.set)
        self._awesome_undo = None
        self._awesome_result = None
        self._awesome_variant = 0
        self._awesome_context = None
        self._awesome_original_active = False
        self._awesome_description = ''
        self._applying_awesome = False
        self.awesome_compare_button = self.awesome_undo_button = None
        self.awesome_take = tk.StringVar(root, 'Your current sound')
        self.generative_panel = GenerativePanel(root, self.generative_changed, self.status.set,
            on_awesome=self.make_awesome, on_undo=self.undo_awesome, on_forget=self.forget_learning,
            on_save_pipeline=self.save_pipeline, on_load_pipeline=self.load_pipeline,
            on_compare=self.compare_awesome)
        self._build()
        self.apply_theme()
        self.refresh_presets()
        self.loading = False
        self.update_controls()
        if silent:
            self.status.set('Silent mode. Keys and Play render a waveform only; audio playback is disabled.')
        self.root.after(50, self.poll)
        # User preference: normal GUI launches reconnect automatically. The
        # silent/headless paths never enumerate or open native MIDI/audio devices.
        if not silent:
            self.live.schedule_auto_connect()

    def _build(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        upper = ttk.Frame(self.root)
        upper.grid(row=0, column=0, sticky='nsew')
        upper.columnconfigure(0, weight=1)
        upper.rowconfigure(0, weight=1)
        self.viewport = tk.Canvas(upper, highlightthickness=0)
        self.viewport.grid(row=0, column=0, sticky='nsew')
        scrollbar = ttk.Scrollbar(upper, orient='vertical', command=self.viewport.yview)
        scrollbar.grid(row=0, column=1, sticky='ns')
        self.viewport.configure(yscrollcommand=scrollbar.set)
        outer = ttk.Frame(self.viewport, padding=(20, 16, 8, 8))
        window = self.viewport.create_window(0, 0, window=outer, anchor='nw')
        self.viewport.bind('<Configure>', lambda e: self.viewport.itemconfigure(window, width=e.width))
        outer.bind('<Configure>', lambda e: self.viewport.configure(scrollregion=self.viewport.bbox('all')))
        outer.columnconfigure(0, weight=1)
        header = ttk.Frame(outer)
        header.grid(row=0, column=0, sticky='ew', pady=(0, 14))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text='MOSS ENGINE', style='Eyebrow.TLabel').grid(row=0, column=0, sticky='w')
        ttk.Label(header, text='Make a little musical mess.', style='Title.TLabel').grid(row=1, column=0, sticky='w', pady=(3, 5))
        ttk.Label(header, text='MES  /  Synth Workshop', style='Subtitle.TLabel').grid(row=2, column=0, sticky='w')
        ttk.Label(header, text='Powered by MOSS!', style='Accent.TLabel').grid(row=3, column=0, sticky='w', pady=(8, 0))
        self.art_label = ttk.Label(header)
        self.art_label.grid(row=0, column=1, rowspan=4, padx=(14, 16))
        theme_box = ttk.Frame(header)
        theme_box.grid(row=0, column=2, rowspan=4, sticky='ne')
        ttk.Label(theme_box, text='FRONT PANEL', style='Eyebrow.TLabel').pack(anchor='w', pady=(0, 6))
        themes = ttk.Combobox(theme_box, textvariable=self.theme, values=tuple(THEMES), state='readonly', width=12)
        themes.pack(anchor='w')
        themes.bind('<<ComboboxSelected>>', lambda e: self.apply_theme())
        ttk.Label(theme_box, text='48 kHz · stereo\nLocal & original', style='Muted.TLabel', justify='left').pack(anchor='w', pady=(10, 0))

        body = ttk.Frame(outer)
        body.grid(row=1, column=0, sticky='nsew')
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(0, weight=1)
        sound = ttk.Frame(body, padding=16, style='Card.TFrame')
        sound.grid(row=0, column=0, sticky='nsew', padx=(0, 12))
        sound.columnconfigure(0, weight=1)
        sound.columnconfigure(1, weight=1)
        ttk.Label(sound, text='01   SHAPE YOUR SOUND', style='CardHeading.TLabel').grid(row=0, column=0, columnspan=3, sticky='w', pady=(0, 10))
        instruments = ttk.Combobox(sound, textvariable=self.instrument, values=tuple(INSTRUMENTS.values()), state='readonly')
        instruments.grid(row=1, column=0, columnspan=3, sticky='ew', pady=(0, 7))
        instruments.bind('<<ComboboxSelected>>', self.select_instrument)
        ttk.Label(sound, textvariable=self.trim_label, style='CardMuted.TLabel').grid(row=2, column=0, columnspan=3, sticky='w', pady=(0, 8))
        for row, (field, title, hint, low, high) in enumerate(CONTROL_ROWS):
            line = row*2 + 3
            ttk.Label(sound, text=title, style='Card.TLabel').grid(row=line, column=0, sticky='w')
            value_label = ttk.Label(sound, text='', style='CardAccent.TLabel', width=11, anchor='e')
            value_label.grid(row=line, column=2, sticky='e')
            slider = ttk.Scale(sound, from_=low, to=high, variable=self.values[field],
                               command=lambda v, f=field: self.control_changed(f))
            slider.grid(row=line, column=1, sticky='ew', padx=(10, 8))
            ttk.Label(sound, text=hint, style='Hint.TLabel').grid(row=line+1, column=0, columnspan=3, sticky='w', pady=(0, 8))
            self.value_labels[field], self.sliders[field] = value_label, slider

        shelf = ttk.Frame(body, padding=16, style='Card.TFrame')
        shelf.grid(row=0, column=1, sticky='nsew')
        shelf.columnconfigure(0, weight=1)
        ttk.Label(shelf, text='02   YOUR PRESET SHELF', style='CardHeading.TLabel').grid(row=0, column=0, sticky='w', pady=(0, 10))
        self.presets_combo = ttk.Combobox(shelf, textvariable=self.preset_choice, state='readonly')
        self.presets_combo.grid(row=1, column=0, sticky='ew')
        self.presets_combo.bind('<<ComboboxSelected>>', self.select_preset)
        ttk.Label(shelf, textvariable=self.sound_label, style='CardMuted.TLabel', wraplength=365).grid(row=2, column=0, sticky='w', pady=(8, 12))
        ttk.Label(shelf, text='Name your experiment', style='Card.TLabel').grid(row=3, column=0, sticky='w', pady=(0, 5))
        ttk.Entry(shelf, textvariable=self.preset_name).grid(row=4, column=0, sticky='ew')
        buttons = ttk.Frame(shelf, style='Card.TFrame')
        buttons.grid(row=5, column=0, sticky='ew', pady=(8, 8))
        ttk.Button(buttons, text='Save named preset', command=self.save_preset).pack(side='left', padx=(0, 8))
        ttk.Button(buttons, text='Load JSON…', command=self.load_json).pack(side='left')
        ttk.Button(shelf, text='Reset this instrument', command=self.reset_current).grid(row=6, column=0, sticky='ew', pady=(0, 6))
        ttk.Button(shelf, text='Restore approved wooden marimba', command=self.restore_approved).grid(row=7, column=0, sticky='ew')
        ttk.Label(shelf, text='Factory sounds stay safe. Save a name again to update it.', style='Hint.TLabel', wraplength=365).grid(row=8, column=0, sticky='w', pady=(8, 12))
        self.wave = tk.Canvas(shelf, height=64, highlightthickness=0)
        self.wave.grid(row=9, column=0, sticky='ew')
        self.wave.bind('<Configure>', lambda event: self.draw_wave())
        ttk.Label(shelf, text='Last rendered preview · no sound on startup', style='Hint.TLabel').grid(row=10, column=0, sticky='w', pady=(5, 0))

        self.live.build_midi(outer)
        self.effects.build(outer)
        self.generative_panel.build(outer, row=4)

        # Keyboard, arpeggiator, and Stop remain visible while the editor scrolls.
        play = ttk.Frame(self.root, padding=(16, 12), style='Card.TFrame')
        play.grid(row=1, column=0, sticky='ew', padx=20, pady=(8, 10))
        play.columnconfigure(0, weight=1)
        controls = ttk.Frame(play, style='Card.TFrame')
        controls.grid(row=0, column=0, sticky='ew')
        ttk.Label(controls, text='03   PLAY A LITTLE', style='CardHeading.TLabel').pack(side='left', padx=(0, 16))
        octave = ttk.Combobox(controls, textvariable=self.octave, values=('C3–C4', 'C4–C5', 'C5–C6'), state='readonly', width=7)
        octave.pack(side='left', padx=(0, 10))
        octave.bind('<<ComboboxSelected>>', self.change_octave)
        shape = ttk.Combobox(controls, textvariable=self.shape, values=SHAPES, state='readonly', width=21)
        shape.pack(side='left', padx=(0, 10))
        shape.bind('<<ComboboxSelected>>', lambda e: self.preview_changed())
        ttk.Label(controls, text='BPM', style='Card.TLabel').pack(side='left', padx=(0, 5))
        tempo = ttk.Spinbox(controls, from_=60, to=160, textvariable=self.bpm, width=5, command=self.preview_changed)
        tempo.pack(side='left')
        tempo.bind('<KeyRelease>', lambda e: self.preview_changed())
        ttk.Label(controls, textvariable=self.note_text, style='CardAccent.TLabel').pack(side='right')
        self.live.build_arp(play, row=1)
        self.keyboard = tk.Canvas(play, height=100, highlightthickness=0, takefocus=True)
        self.keyboard.grid(row=2, column=0, sticky='ew', pady=(10, 5))
        self.keyboard.bind('<Configure>', lambda event: self.draw_keyboard())
        self.keyboard.bind('<Button-1>', self.click_key)
        ttk.Label(play, text='Click a key or Play. Arp uses the selected notes; exports capture two bars. Stop clears MIDI and latch.', style='Hint.TLabel').grid(row=3, column=0, sticky='w', pady=(0, 8))
        transport = ttk.Frame(play, style='Card.TFrame')
        transport.grid(row=4, column=0, sticky='ew')
        ttk.Button(transport, text='▶  Play selection' if not self.silent else 'Render selection', style='Play.TButton', command=self.play).pack(side='left', padx=(0, 8))
        ttk.Button(transport, text='■  STOP  ·  Esc', style='Stop.TButton', command=self.stop).pack(side='left')
        ttk.Button(transport, text='Export MIDI…', command=self.export_midi).pack(side='right')
        ttk.Button(transport, text='Export WAV…', command=self.export_wav).pack(side='right', padx=(8, 8))
        ttk.Button(transport, text='Make Awesome', style='Play.TButton', command=self.make_awesome).pack(side='left', padx=(12, 6))
        self.awesome_compare_button = ttk.Button(transport, text='Hear original', command=self.compare_awesome, state='disabled')
        self.awesome_compare_button.pack(side='left', padx=(0, 6))
        self.awesome_undo_button = ttk.Button(transport, text='Undo', command=self.undo_awesome, state='disabled')
        self.awesome_undo_button.pack(side='left')
        patch_bar = ttk.Frame(play, style='Card.TFrame')
        patch_bar.grid(row=5, column=0, sticky='ew', pady=(8, 0))
        ttk.Label(patch_bar, textvariable=self.awesome_take, style='CardAccent.TLabel').pack(side='left')
        ttk.Button(patch_bar, text='Load Pipeline...', command=self.load_pipeline).pack(side='right')
        ttk.Button(patch_bar, text='Save Pipeline...', command=self.save_pipeline).pack(side='right', padx=(8, 8))
        ttk.Label(self.root, textvariable=self.status, style='Muted.TLabel', wraplength=940).grid(row=2, column=0, sticky='w', padx=20, pady=(0, 12))

    def apply_theme(self):
        colors = self.colors = THEMES[self.theme.get()]
        self.root.configure(background=colors['bg'])
        s = self.style
        s.configure('.', font=('Segoe UI', 10), background=colors['bg'], foreground=colors['text'])
        s.configure('TFrame', background=colors['bg'])
        s.configure('TLabel', background=colors['bg'], foreground=colors['text'])
        s.configure('Title.TLabel', font=('Segoe UI Semibold', 23))
        s.configure('Subtitle.TLabel', font=('Segoe UI', 12), foreground=colors['muted'])
        s.configure('Eyebrow.TLabel', font=('Segoe UI Semibold', 9), foreground=colors['accent'])
        s.configure('Accent.TLabel', foreground=colors['accent'], font=('Segoe UI Semibold', 11))
        s.configure('Muted.TLabel', foreground=colors['muted'])
        s.configure('Card.TFrame', background=colors['panel'])
        for name in ('Card.TLabel', 'CardHeading.TLabel', 'CardMuted.TLabel', 'CardAccent.TLabel', 'Hint.TLabel'):
            s.configure(name, background=colors['panel'], foreground=colors['text'])
        s.configure('CardHeading.TLabel', font=('Segoe UI Semibold', 10), foreground=colors['accent'])
        s.configure('CardMuted.TLabel', foreground=colors['muted'], font=('Segoe UI', 9))
        s.configure('CardAccent.TLabel', foreground=colors['accent'])
        s.configure('Hint.TLabel', foreground=colors['muted'], font=('Segoe UI', 8))
        s.configure('TButton', padding=(10, 7), background=colors['hover'], bordercolor=colors['border'], foreground=colors['text'])
        s.map('TButton', background=[('active', colors['border'])])
        s.configure('Play.TButton', background=colors['accent'], foreground=colors['inset'], font=('Segoe UI Semibold', 10))
        s.map('Play.TButton', background=[('active', '#dde8b4')])
        s.configure('Stop.TButton', background='#713e39', foreground='#fff1e5', font=('Segoe UI Semibold', 10))
        s.map('Stop.TButton', background=[('active', '#8c4a43')])
        for style in ('TEntry', 'TCombobox', 'TSpinbox'):
            s.configure(style, fieldbackground=colors['inset'], foreground=colors['text'], arrowcolor=colors['accent'], padding=4)
            s.map(style, fieldbackground=[('readonly', colors['inset'])], foreground=[('readonly', colors['text'])])
        s.configure('Horizontal.TScale', background=colors['panel'], troughcolor=colors['inset'])
        self.root.option_add('*TCombobox*Listbox.background', colors['inset'])
        self.root.option_add('*TCombobox*Listbox.foreground', colors['text'])
        self.root.option_add('*TCombobox*Listbox.selectBackground', colors['hover'])
        # Decode bundled art only; thumbnails are in-memory UI display, no source edits.
        try:
            if self.theme.get() not in self.art_images:
                from PIL import Image, ImageTk
                with Image.open(APP_ROOT / 'art' / colors['art']) as source:
                    picture = source.copy()
                picture.thumbnail((224, 126), Image.Resampling.LANCZOS)
                self.art_images[self.theme.get()] = ImageTk.PhotoImage(picture, master=self.root)
            self.art_label.configure(image=self.art_images[self.theme.get()], text='')
        except (ImportError, OSError, tk.TclError):
            self.art_error = 'Bundled art could not be displayed; the sound editor is available.'
            self.art_label.configure(image='', text='P A N T H E O N', style='Accent.TLabel')
        self.wave.configure(bg=colors['inset'])
        self.keyboard.configure(bg=colors['panel'])
        self.viewport.configure(bg=colors['bg'])
        self.draw_wave()
        self.draw_keyboard()

    def current(self):
        return self.base_preset.changed(**{key: round(var.get(), 4) for key, var in self.values.items()})

    def update_controls(self):
        instrument = self.base_preset.instrument
        self.sliders['attack_ms'].configure(to=5000 if instrument == 'pad' else 120)
        self.sliders['mallet'].state(['!disabled'] if instrument == 'marimba' else ['disabled'])
        for field, var in self.values.items():
            value = var.get()
            text = f'{value:.1f} ms' if field == 'attack_ms' else f'{value:.1f} dB' if field == 'output_db' else f'{value*100:.0f}%' if field == 'room' else f'{value:.2f}×'
            self.value_labels[field].configure(text=text)
        self.trim_label.set('Approved wooden tone · fixed −3 dB performance trim' if instrument == 'marimba' else 'Original coastal synthesis · 48 kHz')

    def control_changed(self, field):
        if self.loading:
            return
        self._stop_preview()
        self.live.set_preset(self.current())
        self.update_controls()
        self.sound_label.set(f'{self.base_preset.name} · edited')
        self.status.set('Sound updated. Room and output are live; tone changes apply to new notes.')

    def apply_preset(self, preset):
        self._stop_preview()
        self.live.set_preset(preset, reset_notes=True)
        self.loading = True
        self.base_preset = preset
        self.instrument.set(INSTRUMENTS[preset.instrument])
        for field, var in self.values.items():
            var.set(getattr(preset, field))
        self.preset_name.set(f'My {INSTRUMENTS[preset.instrument].lower()}' if preset == factory(preset.instrument) else preset.name)
        self.sound_label.set(preset.name + (' · factory' if preset == factory(preset.instrument) else ' · saved'))
        self.preset_choice.set(('Factory · ' if preset == factory(preset.instrument) else 'Saved · ') + preset.name)
        self.loading = False
        self.update_controls()
        self.status.set(f'Loaded {preset.name}. Ready when you are.')

    def select_instrument(self, event=None):
        kind = next(k for k, v in INSTRUMENTS.items() if v == self.instrument.get())
        self.apply_preset(factory(kind))

    def reset_current(self):
        self.apply_preset(factory(self.base_preset.instrument))

    def restore_approved(self):
        self.bpm.set('96')
        self.generative_panel.apply(GenerativeSettings(), notify=False)
        self.live.set_generative(GenerativeSettings())
        self.live.forget_learning()
        self._awesome_undo = None
        self.generative_panel.set_undo_available(False)
        self.live.arp_enabled.set('Off')
        self.live.latch.set('Off')
        self.live.division.set('1/8')
        self.live.direction.set('Up')
        self.live.octaves.set('1')
        self.live.arp_gate = .65
        self.live.update_arp()
        self.effects.apply(FXSettings())
        self.apply_preset(factory())

    def effects_changed(self, settings):
        if not getattr(self, '_applying_awesome', False):
            self._clear_awesome()
        self._stop_preview()
        self.live.set_effects(settings)
        self.status.set('Deep Sea effects enabled. Click Play or use connected MIDI.' if settings.enabled else 'Deep Sea effects bypassed; extra tails cleared.')

    def generative_changed(self, settings):
        if not getattr(self, '_applying_awesome', False):
            self._clear_awesome()
        previous = self.live.generative_settings
        if settings.adaptive and not previous.adaptive and not self.effects.current().enabled:
            self.effects.apply(replace(self.effects.current(), enabled=True))
        self.live.set_generative(settings)
        if settings.predictive and not previous.predictive:
            self.live.arp_enabled.set('On')
            self.live.update_arp()
        self.status.set('Generative controls updated. Play notes to teach the model; Freeze keeps what it learned.')

    def make_awesome(self):
        try:
            bpm = float(self.bpm.get())
            snapshot = self.live.generative.process_pending()
            original = self._awesome_undo or (self.effects.current(), self.generative_panel.current())
            variation = self._awesome_variant + 1 if self._awesome_undo else 0
            context = self._awesome_context if self._awesome_undo else snapshot
            enhanced, generated, explanation = make_awesome(*original, context, self.live.arp_on,
                                                           bpm=bpm, variation=variation)
            # Audition variations from one stable original, never cumulative boosts.
            result = (replace(enhanced, enabled=True), generated)
            self._apply_awesome(result)
            self._awesome_undo, self._awesome_result = original, result
            self._awesome_variant = variation
            self._awesome_context = context
            self._awesome_original_active = False
            self._awesome_description = explanation
            self._show_awesome_state(explanation + ' Click Make Awesome again for another take.')
            self.status.set(explanation + ' Compare with Hear original; Undo restores your starting settings.')
        except (ValueError, tk.TclError) as error:
            self.show_error(error)

    def _apply_awesome(self, pair):
        self._applying_awesome = True
        try:
            effects, settings = pair
            self.effects.apply(effects)
            self.generative_panel.apply(settings, notify=False)
            self.live.set_generative(settings)
            self.live.sync_generative()
        finally:
            self._applying_awesome = False

    def _show_awesome_state(self, text):
        available = self._awesome_undo is not None
        original = self._awesome_original_active
        self.generative_panel.set_undo_available(available)
        self.generative_panel.set_awesome_state(text, available=available, original=original)
        compare = getattr(self, 'awesome_compare_button', None)
        undo = getattr(self, 'awesome_undo_button', None)
        if compare is not None:
            compare.configure(state='normal' if available else 'disabled',
                              text='Hear awesome' if original else 'Hear original')
        if undo is not None:
            undo.configure(state='normal' if available else 'disabled')
        take = getattr(self, 'awesome_take', None)
        if take is not None:
            take.set('Original settings' if available and original else
                     self._awesome_description.split(':', 1)[0] if available else 'Your current sound')

    def _clear_awesome(self):
        self._awesome_undo = self._awesome_result = None
        self._awesome_variant = 0
        self._awesome_context = None
        self._awesome_original_active = False
        self._awesome_description = ''
        self._show_awesome_state('Make Awesome explores four distinct spaces and tempo-linked echoes. Click again for another take.')

    def compare_awesome(self):
        if self._awesome_undo is None or self._awesome_result is None:
            return
        self._awesome_original_active = not self._awesome_original_active
        self._apply_awesome(self._awesome_undo if self._awesome_original_active else self._awesome_result)
        text = ('Original settings. Hear awesome returns to your chosen take.' if self._awesome_original_active
                else self._awesome_description)
        self._show_awesome_state(text)
        self.status.set(text)

    def undo_awesome(self):
        if self._awesome_undo is None:
            return
        self._apply_awesome(self._awesome_undo)
        self._clear_awesome()
        self.status.set('Make Awesome undone. Original effects and generative controls restored.')

    def forget_learning(self):
        self.live.forget_learning()
        self.status.set('Learned patterns cleared. Play a phrase to teach a new pattern.')

    def pipeline_snapshot(self):
        self.live.generative.process_pending()
        return Pipeline(self.preset_name.get().strip() or 'My MES pipeline', self.current(),
                        self.effects.current(), self.live.settings(), self.generative_panel.current(),
                        self.live.generative.export_model())

    def save_pipeline(self):
        treatment = self._awesome_description.split(':', 1)[0] if self._awesome_undo else ''
        path = filedialog.asksaveasfilename(parent=self.root, title='Save entire MES pipeline',
            defaultextension='.json', filetypes=[('MES pipeline', '*.json')],
            initialfile=treatment.replace(' ', '-')+'.json' if treatment else 'MES-pipeline.json')
        if path:
            try:
                pipeline = replace(self.pipeline_snapshot(), name=Path(path).stem[:64])
                save_pipeline(path, pipeline)
                self.preset_name.set(pipeline.name)
                self.status.set(f'Saved {pipeline.name}: instrument, room, effects, arp, generative controls and learned model.')
            except (OSError, ValueError, tk.TclError) as error:
                self.show_error(error)

    def apply_pipeline(self, pipeline):
        if not isinstance(pipeline, Pipeline):
            raise ValueError('Expected a validated MES pipeline.')
        reconnect = self.live.input is not None and self.live.auto_connect_enabled.get() == 'On'
        self.stop(announce=False)
        if self.live._cleanup_failed:
            raise RuntimeError('Device cleanup must finish before loading a pipeline. Press Stop and try again.')
        self.live.set_generative(GenerativeSettings())
        self.live.generative.import_model(pipeline.model)
        self.apply_preset(pipeline.instrument)
        self.preset_name.set(pipeline.name)
        self.effects.apply(pipeline.effects)
        self.bpm.set(str(pipeline.arp.bpm))
        self.live.arp_enabled.set('On' if pipeline.arp.enabled else 'Off')
        self.live.division.set(pipeline.arp.division)
        self.live.direction.set(pipeline.arp.direction)
        self.live.octaves.set(str(pipeline.arp.octaves))
        self.live.latch.set('On' if pipeline.arp.latch else 'Off')
        self.live.arp_gate = pipeline.arp.gate
        self.live._arp_was_enabled = pipeline.arp.enabled
        self.live.runtime.set_arp(pipeline.arp)
        self.generative_panel.apply(pipeline.generative, notify=False)
        self.live.set_generative(pipeline.generative)
        self.live.sync_generative()
        self._awesome_undo = None
        self.generative_panel.set_undo_available(False)
        if reconnect:
            self.live.schedule_auto_connect(resume=True)
        self.status.set(f'Loaded pipeline: {pipeline.name}. Held notes and old effect tails cleared.')
        take = getattr(self, 'awesome_take', None)
        if take is not None:
            take.set('Pipeline: ' + pipeline.name)

    def load_pipeline(self):
        path = filedialog.askopenfilename(parent=self.root, title='Load entire MES pipeline',
                                         filetypes=[('MES pipeline', '*.json')])
        if path:
            try:
                self.apply_pipeline(load_pipeline(path))
            except (OSError, ValueError, RuntimeError, tk.TclError) as error:
                self.show_error(error)

    def refresh_presets(self):
        self.preset_options = {'Factory · ' + factory(k).name: factory(k) for k in INSTRUMENTS}
        saved, warnings = self.store.list()
        for path, preset in saved:
            self.preset_options['Saved · ' + preset.name] = preset
        self.presets_combo.configure(values=tuple(self.preset_options))
        if warnings:
            self.status.set(f'{len(warnings)} invalid preset file(s) skipped. Other presets are ready.')

    def select_preset(self, event=None):
        self.apply_preset(self.preset_options[self.preset_choice.get()])

    def save_preset(self):
        try:
            preset = self.current().changed(name=self.preset_name.get().strip())
            path = self.store.save(preset)
            self.refresh_presets()
            self.base_preset = preset
            self.preset_choice.set('Saved · ' + preset.name)
            self.sound_label.set(preset.name + ' · saved')
            self.status.set(f'Saved {preset.name} in user_presets. Factory sounds are unchanged.')
        except (OSError, ValueError) as error:
            self.show_error(error)

    def load_json(self):
        self.stop(announce=False)
        path = filedialog.askopenfilename(parent=self.root, title='Load a MES preset', filetypes=[('MES preset', '*.json')], initialdir=self.store.directory if self.store.directory.exists() else APP_ROOT)
        if path:
            try:
                self.apply_preset(load_preset(path))
            except (OSError, ValueError) as error:
                self.show_error(error)

    def preview_changed(self):
        self._stop_preview()
        self.live.clear_preview()
        self.live.update_arp()
        self.status.set('Preview updated. Click a key or Play when ready.')

    def change_octave(self, event=None):
        self.root_note = {'C3–C4': 48, 'C4–C5': 60, 'C5–C6': 72}[self.octave.get()]
        self.note_text.set('Root: ' + note_name(self.root_note))
        self.preview_changed()
        self.draw_keyboard()

    def draw_keyboard(self):
        c = self.keyboard
        c.delete('all')
        width = max(c.winfo_width(), 400)
        base = {'C3–C4': 48, 'C4–C5': 60, 'C5–C6': 72}[self.octave.get()]
        unit = width/8
        white = (0, 2, 4, 5, 7, 9, 11, 12)
        for index, semitone in enumerate(white):
            note = base + semitone
            color = self.colors['accent'] if note == self.root_note or any(n == note for ch, n in self.active_midi_notes) else '#efeada'
            c.create_rectangle(index*unit+1, 0, (index+1)*unit-1, 98, fill=color, outline='#afaf9d', tags=(f'note:{note}',))
            c.create_text((index+.5)*unit, 81, text=note_name(note), fill='#273429', font=('Segoe UI', 10), tags=(f'note:{note}',))
        for boundary, semitone in ((1, 1), (2, 3), (4, 6), (5, 8), (6, 10)):
            note = base+semitone
            color = '#778e51' if note == self.root_note or any(n == note for ch, n in self.active_midi_notes) else '#1b2723'
            c.create_rectangle((boundary-.30)*unit, 0, (boundary+.30)*unit, 59, fill=color, outline='#506053', tags=(f'note:{note}',))
            c.create_text(boundary*unit, 44, text=note_name(note), fill='#e8e8d3', font=('Segoe UI', 8), tags=(f'note:{note}',))

    def click_key(self, event):
        items = self.keyboard.find_overlapping(event.x, event.y, event.x, event.y)
        for item in reversed(items):
            for tag in self.keyboard.gettags(item):
                if tag.startswith('note:'):
                    self.root_note = int(tag.split(':')[1])
                    self.note_text.set('Root: ' + note_name(self.root_note))
                    self.draw_keyboard()
                    self.play()
                    return

    def draw_wave(self):
        c = self.wave
        c.delete('all')
        width, height = max(c.winfo_width(), 200), max(c.winfo_height(), 64)
        c.create_line(0, height/2, width, height/2, fill=self.colors['border'])
        if self.last_audio is None:
            c.create_text(width/2, height/2, text='Your next sound starts here.', fill=self.colors['muted'], font=('Segoe UI', 10))
            return
        # Peak buckets display true amplitude, magnified 4x for quiet previews.
        step = max(1, len(self.last_audio)//int(width))
        for x, start in enumerate(range(0, len(self.last_audio), step)):
            peak = min(1, float(np.max(np.abs(self.last_audio[start:start+step])))*4)
            c.create_line(x, height/2-peak*(height/2-4), x, height/2+peak*(height/2-4), fill=self.colors['accent'])

    def snapshot(self):
        preset = self.current()
        bpm = float(self.bpm.get())
        events = make_preview(preset, self.root_note, self.shape.get(), bpm)
        if self.live.arp_on:
            self.live.sync_generative()
            events = ArpPerformance(tuple(dict.fromkeys(e.note for e in events)), self.live.settings(),
                                    prediction=self.live.prediction_plan)
        effects = self.live.effective_effects
        if effects.enabled:
            events = EffectPerformance(events, effects)
        return preset, events, bpm

    def start_render(self, action, snapshot=None):
        try:
            preset, events, bpm = snapshot if snapshot is not None else self.snapshot()
            self.stop(announce=False)
            self.controller.submit(preset, events, action)
            self.status.set('Growing a sound… Stop cancels this preview.')
        except (ValueError, tk.TclError) as error:
            self.show_error(error)

    def play(self):
        if not self.silent and (self.live.arp_on or self.live.active or self.live.auto_connect_enabled.get() == 'On'):
            try:
                preset, events, bpm = self.snapshot()
                if isinstance(events, EffectPerformance):
                    events = events.source
                self._stop_preview()
                self.live.set_preset(preset)
                if isinstance(events, ArpPerformance):
                    self.live.start_arp(events.notes)
                else:
                    self.live.play_preview(events)
            except (OSError, ValueError, RuntimeError, tk.TclError) as error:
                self.live.stop()
                self.show_error(error)
        else:
            self.start_render(('preview', None))

    def export_wav(self):
        try:
            snapshot = self.snapshot()
            self.stop(announce=False)
            path = filedialog.asksaveasfilename(parent=self.root, title='Export 48 kHz stereo WAV', defaultextension='.wav', filetypes=[('24-bit WAV', '*.wav')], initialfile='MES-preview.wav')
            if path:
                self.start_render(('wav', path), snapshot=snapshot)
        except (ValueError, tk.TclError) as error:
            self.show_error(error)

    def export_midi(self):
        try:
            preset, events, bpm = self.snapshot()
            self.stop(announce=False)
            if isinstance(events, (ArpPerformance, EffectPerformance)):
                events = events.midi_events()
            path = filedialog.asksaveasfilename(parent=self.root, title='Export editable MIDI notes', defaultextension='.mid', filetypes=[('Standard MIDI', '*.mid')], initialfile='MES-phrase.mid')
            if path:
                write_midi(path, events, preset.instrument, bpm)
                self.status.set('MIDI exported. Notes and timing are included; the MES timbre stays in your JSON preset and WAV.')
        except (ValueError, OSError, tk.TclError) as error:
            self.show_error(error)

    def poll(self):
        if self.live.poll():
            self.draw_keyboard()
        self.generative_panel.update_status(self.live.generative.snapshot())
        for action, result, error in self.controller.drain():
            if error is not None:
                self.show_error(error)
                continue
            self.last_audio = result.audio
            self.draw_wave()
            try:
                details = f'{result.seconds:.2f} s · peak {result.peak_dbfs:.1f} dBFS'
                if result.attenuation_db < 0:
                    details += f' · peak guard {result.attenuation_db:.1f} dB'
                if action[0] == 'wav':
                    write_wav(action[1], result.audio)
                    self.status.set('WAV saved · 48 kHz / 24-bit stereo · ' + details)
                elif self.silent:
                    self.status.set('Silent render complete · ' + details)
                else:
                    self.player.play(result.audio)
                    self.status.set('Playing · ' + details + ' · Stop / Esc to silence')
                    self.finish_after = self.root.after(round(result.seconds*1000)+150, self.finished)
            except (OSError, ValueError, RuntimeError, ImportError) as error:
                self.show_error(error)
        self.root.after(50, self.poll)

    def finished(self):
        self.finish_after = None
        self.player.stop()
        self.status.set('Preview finished. Make a change, or save this sound.')

    def _stop_preview(self):
        self.controller.stop()
        self.player.stop()
        if self.finish_after is not None:
            self.root.after_cancel(self.finish_after)
            self.finish_after = None

    def stop(self, announce=True):
        self._stop_preview()
        self.live.stop()
        self.active_midi_notes.clear()
        self.draw_keyboard()
        if announce:
            self.status.set('Stopped. MIDI and latch are cleared. Connect MIDI or Play to resume.')

    def midi_parameter(self, parameter, value):
        if parameter not in self.values:
            return
        self.loading = True
        self.values[parameter].set(value)
        self.loading = False
        self.update_controls()
        self.sound_label.set(self.base_preset.name + ' / MIDI edit')

    def midi_note(self, event):
        if event.get('reset'):
            self.active_midi_notes.clear()
            return
        key = (event['channel'], event['note'])
        if event['on']:
            self.active_midi_notes.add(key)
        else:
            self.active_midi_notes.discard(key)

    def show_error(self, error):
        self.status.set('Could not complete that action: ' + str(error))
        messagebox.showerror('MES · action needs attention', str(error), parent=self.root)

    def close(self):
        self.stop(announce=False)
        self.live.generative.close()
        self.controller.close()
        self.root.destroy()


def main(silent=False, data_dir=None):
    set_app_user_model_id()
    root = tk.Tk()
    apply_window_icon(root)
    try:
        Workshop(root, silent=silent, data_dir=data_dir)
    except (OSError, ValueError) as error:
        messagebox.showerror('MES could not start', str(error), parent=root)
        root.destroy()
        return 1
    root.mainloop()
    return 0
