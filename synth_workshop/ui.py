"""The MES desktop front panel. Windows and sound start only through main()."""
from pathlib import Path
import sys
import time
import traceback
from dataclasses import replace
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
from .audio import WindowsPlayer, write_wav, write_midi
from .controller import RenderController
from .engine import make_preview
from .presets import factory, INSTRUMENTS, PresetStore, load_preset
from .expanded_voices import VOICES, SUSTAINED
from .horizon_voice import HORIZONS
from .live_panel import LivePanel
from .performance import ArpPerformance, EffectPerformance, SequencePerformance, DuetPerformance, render_performance
from .sequencer import SequencePattern, DIVISIONS, checked_tempo
from .sequence_panel import SequencePanel
from .duet import DuetSettings
from .duet_panel import DuetPanel
from .effects_panel import EffectsPanel
from .effects import FXSettings
from .drums import DrumPattern
from .drum_panel import DrumPanel
from .performance import DrumPerformance
from .generative import GenerativeSettings, make_awesome
from .awesome_blend import scale_awesome
from .keep_that import TakeWriter
from .moments_panel import MomentsPanel
from .generative import _awesome_start
from .generative_panel import GenerativePanel
from .pipeline import Pipeline, load_pipeline, save_pipeline
from .sound_library import SoundLibrary
from .factory_sounds import factory_sounds, DEFAULT_SOUND_HINT
from .branding import set_app_user_model_id, apply_window_icon
from .paths import app_root, resolve_data_dir
from .lore_ui import panel_heading, SCENE_NAMES, awesome_caption
from .access_panel import AccessPanel
from .playroom import PlayRoom
from .getting_started import PATHS, starter_pipeline, performance_summary

APP_ROOT = app_root()
THEMES = {
    'High contrast': dict(bg='#000000',panel='#101010',inset='#000000',text='#ffffff',muted='#dedede',accent='#ffe66d',hover='#303030',border='#9b9b9b',art='pantheon-companions.png'),
    'Deep Sea': dict(bg='#071925', panel='#102e3b', inset='#04111e', text='#dfedf0', muted='#9abec6',
                    accent='#8ce1de', hover='#214554', border='#366070', art='deep-sea.jpg'),
    'Moss': dict(bg='#14231d', panel='#20372b', inset='#0e1914', text='#f2eedc', muted='#b7c7b3',
                 accent='#c2d98c', hover='#364e35', border='#455e43', art='moss.jpg'),
    'Pantheon': dict(bg='#060f1b', panel='#102333', inset='#081523', text='#f3ead7', muted='#adc0cb',
                    accent='#dfbd7b', hover='#234051', border='#65747d', art='hearth-to-depths.png'),
}
NOTE_NAMES = ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')
KEYBOARD_OCTAVES = {'C2-C3': 36, 'C3-C4': 48, 'C4-C5': 60, 'C5-C6': 72, 'C6-C7': 84}


def keyboard_base(label):
    # Accept the older typographic dash too; labels must never break Stop/Close.
    return KEYBOARD_OCTAVES.get(label.replace('\u2013', '-'), 60)


SHAPES = ('Single note', 'Major chord', 'Minor chord', 'Suspended chord', 'Little coastal phrase')
CONTROL_ROWS = (
    ('attack_ms', 'Attack', 'How gently the sound begins', 1, 120),
    ('decay', 'Decay / tail', 'Short and damped to long and rounded', .25, 2.5),
    ('brightness', 'Overtone brightness', 'Dark wood to brighter upper modes', 0, 2),
    ('mallet', 'Character', 'Mallet, tone or movement. Horizons blends from Acoustic to Dream.', 0, 2),
    ('room', 'Room amount', '100% recalls the original room taps', 0, 2),
    ('output_db', 'Output level', 'Conservative master level', -48, -6),
)


def note_name(note):
    return f'{NOTE_NAMES[note % 12]}{note // 12 - 1}'


class Workshop:
    def __init__(self, root, silent=False, data_dir=None):
        self.root, self.silent = root, silent
        self._closing = False
        self._last_callback_error = None
        self.store = PresetStore(resolve_data_dir(data_dir))
        self.sound_library = SoundLibrary(self.store.directory / 'sounds')
        self.sound_options = {}
        self.controller = RenderController(render_performance)
        self.player = WindowsPlayer()
        self.take_writer = TakeWriter()
        self.keep_status = tk.StringVar(root, 'Keeps up to 60 seconds - audio + MIDI + sound')
        self.listening_level=tk.DoubleVar(root,0.)
        self.root.bind('<Control-k>', lambda event: self.keep_that())
        self.root.bind('<Control-K>', lambda event: self.keep_that())
        self.base_preset = factory()
        self.loading = True
        self.last_audio = None
        self.finish_after = None
        self.art_images = {}
        self.art_error = ''
        self.preset_options = {}
        self.root.title('Moss Engine Synthetic Instrument - MESI')
        self.root.geometry('1100x900')
        self.root.minsize(880, 700)
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.report_callback_exception = self.report_callback_exception
        self.root.bind('<Escape>', lambda event: self.stop())
        self.style = ttk.Style(root)
        self.style.theme_use('clam')
        self.theme = tk.StringVar(root, 'Pantheon')
        self.text_size=tk.StringVar(root,'Standard')
        self.workspace_view='Workshop'
        # Always begin with the musical front panel and safe keys, even when
        # an older release saved Workshop as the last-used view.
        self.startup_view='Playroom'
        self.basic_mode=True
        self.performance_status=tk.StringVar(root,'Drums: stopped | Sequence: stopped | Arp: off | Duet: off')
        self._recovery_sound=None
        self.instrument = tk.StringVar(root, INSTRUMENTS['marimba'])
        self.preset_choice = tk.StringVar(root, 'Factory: ' + INSTRUMENTS['marimba'])
        self.preset_name = tk.StringVar(root, 'My wooden marimba')
        self.sound_choice = tk.StringVar(root, factory_sounds()[0].label)
        self.sound_hint = tk.StringVar(root, factory_sounds()[0].hint)
        self.shape = tk.StringVar(root, SHAPES[0])
        self.octave = tk.StringVar(root, 'C4-C5')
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
        # Both compact and detailed arp controls share these variables. Recall
        # assigns its final sound name after all programmatic variable updates.
        for variable in (self.bpm, self.preset_name, self.live.arp_enabled,
                         self.live.division, self.live.direction, self.live.octaves, self.live.latch):
            variable.trace_add('write', lambda *args: self._mark_sound_edited())
        self.effects = EffectsPanel(root, self.effects_changed, self.status.set, bpm=self.bpm)
        self._awesome_undo = None
        self._awesome_result = None
        self._awesome_full = None
        self._awesome_amount = 1.0
        self._syncing_awesome_amount = False
        self.awesome_amount = tk.DoubleVar(root, 100)
        self.awesome_amount_label = tk.StringVar(root, 'Awesome mix 100%')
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
        self.sequence_panel = SequencePanel(root,self.bpm,self.sequence_changed,self.status.set,
                                            self.play_sequence,self.fade_stop,self.export_sequence)
        self.drum_panel=DrumPanel(root,self.drums_changed,self.play_drums,self.hit_drum,self.fade_stop,self.export_drums,self.status.set)
        self.live.on_drums_state=self._manual_drum_state
        self._duet_example_undo=None
        self.duet_panel = DuetPanel(root,self.duet_changed,self.status.set,
            on_example=self.play_duet_example,on_restore=self.restore_duet_example,
            on_audition=self.duet_audition,on_prediction=self.duet_prediction,on_stop=self.fade_stop)
        self.live.on_duet_state = self.duet_panel.apply
        self.access_panel=AccessPanel(root,self)
        self.playroom=PlayRoom(root,self)
        self.moments=MomentsPanel(root,self)
        from .first_song import FirstSongGuide
        self.first_song=FirstSongGuide(root,self)
        self._build()
        self._install_scroll_guards()
        self.apply_theme()
        self._install_access_keys()
        self.set_workspace(self.startup_view,remember=False)
        self.refresh_presets()
        self.refresh_sounds()
        self.loading = False
        self.update_controls()
        from .song_garden_presets import DEFAULT_GARDEN
        self.playroom.performance.choice.set(DEFAULT_GARDEN)
        self.playroom.performance.load()
        if silent:
            self.status.set('Silent mode. Keys and Play render a waveform only; audio playback is disabled.')
        self.root.after(50, self.poll)
        # User preference: normal GUI launches reconnect automatically. The
        # silent/headless paths never enumerate or open native MIDI/audio devices.
        if not silent:
            self.live.schedule_auto_connect(resume=True)

    def _build(self):
        # One continuous pedalboard; navigation scrolls to sections. Transport stays fixed.
        from .pedal_ui import RotaryDial, PedalSwitch
        colors = THEMES[self.theme.get()]
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)
        navigation = ttk.Frame(self.root, padding=(16, 8))
        self.navigation = navigation
        navigation.grid(row=0, column=0, sticky='ew')
        header=ttk.Frame(navigation);header.pack(side='top',fill='x',pady=(0,5))
        modes=ttk.Frame(navigation);modes.pack(side='top',fill='x',pady=(0,5))
        self.workspace_buttons={}
        for key,label in (('Playroom','Basic'),('Workshop','Advanced')):
            button=ttk.Button(modes,text=label,command=lambda key=key:self.set_workspace(key))
            button.pack(side='left',padx=(0,8));self.workspace_buttons[key]=button
        ttk.Button(modes,text='Songs & moments',command=lambda:self.show_page('moments')).pack(side='left',padx=(0,8))
        ttk.Button(modes,text='Make my first song',command=self.first_song.start).pack(side='left')
        self.first_song.build(navigation)
        shortcuts=ttk.Frame(navigation);shortcuts.pack(side='top',fill='x')
        self.workshop_shortcuts=shortcuts
        ttk.Label(header, text='MESI  /  THE PANTHEON INSTRUMENT', style='Eyebrow.TLabel').pack(side='left')
        self.page_buttons = {}
        for label, key in (('Pedal', 'pedal'), ('Start', 'start'), ('Sound', 'edit'), ('FX', 'effects'), ('Drums', 'drums'), ('Sequence', 'sequence'), ('Duet', 'duet'), ('Generative', 'generative'), ('MIDI', 'midi')):
            button = ttk.Button(shortcuts, text=label, style='Nav.TButton', command=lambda page=key: self.show_page(page))
            button.pack(side='left', padx=(0 if key == 'pedal' else 4, 0))
            self.page_buttons[key] = button
        theme_choice = ttk.Combobox(header, textvariable=self.theme, values=tuple(THEMES), state='readonly', width=11)
        theme_choice.pack(side='right')
        theme_choice.bind('<<ComboboxSelected>>', lambda event: self.apply_theme())
        ttk.Label(header, text='Look', style='Muted.TLabel').pack(side='right', padx=8)
        text_choice=ttk.Combobox(header,textvariable=self.text_size,values=('Standard','Larger labels'),state='readonly',width=13)
        text_choice.pack(side='right',padx=(8,0));text_choice.bind('<<ComboboxSelected>>',lambda event:self.set_readability())
        ttk.Label(header,text='Text',style='Muted.TLabel').pack(side='right',padx=(8,0))

        self.pedal_page = ttk.Frame(self.root)
        self.pedal_page.grid(row=1, column=0, sticky='nsew', padx=12)
        self.pedal_page.columnconfigure(0, weight=1)
        self.pedal_page.rowconfigure(0, weight=1)
        self.editor_page=self.pedal_page
        self.editor_canvas=tk.Canvas(self.pedal_page,highlightthickness=0,yscrollincrement=24)
        self.editor_canvas.grid(row=0,column=0,sticky='nsew')
        self.board_scroll=ttk.Scrollbar(self.pedal_page,orient='vertical',command=self.editor_canvas.yview)
        self.board_scroll.grid(row=0,column=1,sticky='ns')
        self.editor_canvas.configure(yscrollcommand=self._board_scrolled)
        self.editor_host=ttk.Frame(self.editor_canvas)
        self.editor_host.columnconfigure(0,weight=1)
        self._board_window=self.editor_canvas.create_window(0,0,window=self.editor_host,anchor='nw')
        self.editor_canvas.bind('<Configure>',lambda event:self.editor_canvas.itemconfigure(self._board_window,width=event.width))
        self.editor_host.bind('<Configure>',lambda event:self.editor_canvas.configure(scrollregion=self.editor_canvas.bbox('all')))
        self.root.bind('<MouseWheel>',self._scroll_board,add='+')
        self.root.bind('<Button-4>',self._scroll_board,add='+')
        self.root.bind('<Button-5>',self._scroll_board,add='+')
        self.pedal_surface = tk.Canvas(self.editor_host, highlightthickness=0)
        self.pedal_surface.grid(row=0, column=0, sticky='ew')
        self.viewport = self.editor_canvas
        self.pedal_content = ttk.Frame(self.pedal_surface, style='Card.TFrame')
        self.pedal_content.columnconfigure(0, weight=1)
        self._pedal_window = self.pedal_surface.create_window(18, 15, window=self.pedal_content, anchor='nw')
        self.pedal_surface.bind('<Configure>', self._resize_pedal)
        self.pedal_content.bind('<Configure>',lambda event:self.pedal_surface.configure(height=event.height+30))
        selectors = ttk.Frame(self.pedal_content, style='Card.TFrame')
        selectors.grid(row=0, column=0, sticky='ew', padx=12, pady=(3, 6))
        selectors.columnconfigure(3, weight=1)
        ttk.Label(selectors, text='HEARTH VOICES', style='CardHeading.TLabel').grid(row=0, column=0, padx=(0, 8))
        voice = ttk.Combobox(selectors, textvariable=self.instrument, values=tuple(INSTRUMENTS.values()), state='readonly', width=19)
        voice.grid(row=0, column=1, sticky='w')
        voice.bind('<<ComboboxSelected>>', self.select_instrument)
        ttk.Label(selectors, text='PANTHEON SOUNDS', style='CardHeading.TLabel').grid(row=0, column=2, padx=(16, 8))
        self.sounds_combo = ttk.Combobox(selectors, textvariable=self.sound_choice, state='readonly', width=29)
        self.sounds_combo.grid(row=0, column=3, sticky='ew')
        self.sounds_combo.bind('<<ComboboxSelected>>', self.select_sound)
        self.art_label = ttk.Label(selectors, style='Card.TLabel')
        self.art_label.grid(row=0, column=4, padx=(12, 0))

        self.pedal_values = {'tone': self.values['brightness'], 'level': self.values['output_db'],
                             'space': tk.DoubleVar(self.root, self.effects.current().reverb),
                             'echo': tk.DoubleVar(self.root, self.effects.current().delay)}
        dial_row = ttk.Frame(self.pedal_content, style='Card.TFrame')
        dial_row.grid(row=1, column=0, sticky='ew', padx=10)
        self.pedal_dials = {}
        specs = (('tone', 'Tone', 'Brightness · new notes', 0, 2, 1, lambda value: f'{value*100:.0f}%'),
                 ('space', 'Space', 'Reverb mix', 0, .65, .35, lambda value: f'{value*100:.0f}%'),
                 ('echo', 'Motion', 'Echo amount', 0, .5, .2, lambda value: f'{value*100:.0f}%'),
                 ('level', 'Level', 'Output · dB', -48, -6, -18, lambda value: f'{value:.1f} dB'))
        for column, (key, label, detail, low, high, default, formatter) in enumerate(specs):
            dial_row.columnconfigure(column, weight=1)
            dial = RotaryDial(dial_row, label, detail, self.pedal_values[key], low, high, default,
                              lambda value, name=key: self.set_pedal_control(name, value), colors, formatter)
            dial.grid(row=0, column=column, sticky='ew', padx=4)
            self.pedal_dials[key] = dial

        self.pedal_status = tk.StringVar(self.root, 'Dry voice · choose a note or chord below')
        self.pedal_lcd = tk.Frame(self.pedal_content, bg=colors['inset'], borderwidth=2, relief='sunken')
        self.pedal_lcd.grid(row=2, column=0, sticky='ew', padx=34, pady=(3, 8))
        self.pedal_lcd.columnconfigure(0, weight=1)
        self.pedal_lcd_labels = [
            tk.Label(self.pedal_lcd, textvariable=self.awesome_take, bg=colors['inset'], fg=colors['accent'],
                     font=('Consolas', 16, 'bold'), anchor='center', height=2, wraplength=700),
            tk.Label(self.pedal_lcd, textvariable=self.pedal_status, bg=colors['inset'], fg=colors['muted'],
                     font=('Segoe UI', 9), anchor='center', wraplength=700)]
        for row, label in enumerate(self.pedal_lcd_labels):
            label.grid(row=row, column=0, sticky='ew', padx=8, pady=(4, 3))

        mix = ttk.Frame(self.pedal_content, style='Card.TFrame')
        mix.grid(row=3, column=0, sticky='ew', padx=34, pady=(0, 3))
        mix.columnconfigure(2, weight=1)
        ttk.Label(mix, textvariable=self.awesome_amount_label, style='CardAccent.TLabel', width=18).grid(row=0, column=0, sticky='w')
        ttk.Label(mix, text='Dry', style='Hint.TLabel').grid(row=0, column=1, padx=(6, 4))
        self.awesome_amount_scale = ttk.Scale(mix, from_=0, to=100, variable=self.awesome_amount,
            command=lambda value: self.set_awesome_amount(float(value)))
        self.awesome_amount_scale.grid(row=0, column=2, sticky='ew', padx=4)
        self.awesome_amount_scale.state(['disabled'])
        ttk.Label(mix, text='Full', style='Hint.TLabel').grid(row=0, column=3, padx=(4, 0))

        switches = ttk.Frame(self.pedal_content, style='Card.TFrame')
        switches.grid(row=4, column=0, sticky='ew', padx=26)
        for column in range(3):
            switches.columnconfigure(column, weight=1)
        self.awesome_compare_button = PedalSwitch(switches, 'Original FX', self.compare_awesome, colors, width=180)
        self.awesome_compare_button.grid(row=0, column=0, sticky='ew', padx=8)
        self.awesome_compare_button.configure(state='disabled')
        self.awesome_footswitch = PedalSwitch(switches, 'MAKE AWESOME', self.make_awesome, colors, primary=True, width=250)
        self.awesome_footswitch.grid(row=0, column=1, sticky='ew', padx=8)
        self.pedal_bypass_button = PedalSwitch(switches, 'FX bypass', self.toggle_pedal_bypass, colors, width=180)
        self.pedal_bypass_button.grid(row=0, column=2, sticky='ew', padx=8)
        recall = ttk.Frame(self.pedal_content, style='Card.TFrame')
        recall.grid(row=5, column=0, sticky='ew', padx=32, pady=(6, 4))
        self.awesome_undo_button = ttk.Button(recall, text='Undo awesome', command=self.undo_awesome, state='disabled')
        self.awesome_undo_button.pack(side='left')
        ttk.Button(recall, text='Approved original', command=self.restore_approved).pack(side='left', padx=6)
        ttk.Button(recall, text='Drowned skies...', command=self.show_atmosphere).pack(side='left')
        ttk.Button(recall, text='Load sound...', command=self.load_pipeline).pack(side='right')
        ttk.Button(recall, text='Save sound...', command=self.save_pipeline).pack(side='right', padx=6)
        self.sound_hint_label = ttk.Label(self.pedal_content, textvariable=self.sound_hint, wraplength=740,
                                          style='Hint.TLabel')
        self.sound_hint_label.grid(row=6, column=0, sticky='w', padx=32, pady=(4, 2))

        self.editor_section = tk.StringVar(self.root, 'Sound')
        self.editor_pages = {name: ttk.Frame(self.editor_host) for name in ('Start','Sound','Effects','Drums','Sequencer','Duet','Generative','MIDI','Moments')}
        for row,page in enumerate(self.editor_pages.values(),1):
            page.columnconfigure(0, weight=1)
            page.grid(row=row, column=0, sticky='ew',pady=(12,0))
        sound = ttk.Frame(self.editor_pages['Sound'], padding=14, style='Card.TFrame')
        sound.grid(row=0, column=0, sticky='ew')
        sound.columnconfigure(1, weight=1)
        panel_heading(sound, 'Sound').grid(row=0, column=0, columnspan=3, sticky='w', pady=(0, 8))
        ttk.Label(sound, textvariable=self.trim_label, style='Hint.TLabel').grid(row=1, column=0, columnspan=3, sticky='w', pady=(0, 8))
        for row, (field, title, hint, low, high) in enumerate(CONTROL_ROWS, 2):
            ttk.Label(sound, text=title, style='Card.TLabel').grid(row=row, column=0, sticky='w', pady=6)
            slider = ttk.Scale(sound, from_=low, to=high, variable=self.values[field], command=lambda value, name=field: self.control_changed(name))
            slider.grid(row=row, column=1, sticky='ew', padx=12)
            label = ttk.Label(sound, style='CardAccent.TLabel', width=10, anchor='e')
            label.grid(row=row, column=2, sticky='e')
            self.sliders[field], self.value_labels[field] = slider, label
        ttk.Label(sound, text='Preset / sound name', style='Card.TLabel').grid(row=8, column=0, sticky='w', pady=(10, 4))
        ttk.Entry(sound, textvariable=self.preset_name).grid(row=8, column=1, columnspan=2, sticky='ew')
        sound_actions = ttk.Frame(sound, style='Card.TFrame')
        sound_actions.grid(row=9, column=0, columnspan=3, sticky='ew', pady=8)
        ttk.Button(sound_actions, text='Save instrument preset', command=self.save_preset).pack(side='left', padx=(0, 6))
        ttk.Button(sound_actions, text='Load instrument...', command=self.load_json).pack(side='left')
        ttk.Button(sound_actions, text='Reset instrument', command=self.reset_current).pack(side='right')
        self.wave = tk.Canvas(sound, height=44, highlightthickness=0)
        self.wave.grid(row=10, column=0, columnspan=3, sticky='ew', pady=(4, 0))
        self.wave.bind('<Configure>', lambda event: self.draw_wave())
        voices = ttk.Frame(sound, style='Card.TFrame')
        voices.grid(row=11, column=0, columnspan=3, sticky='ew', pady=(10, 0))
        voices.columnconfigure(1, weight=1)
        ttk.Label(voices, text='Instrument preset', style='Card.TLabel').grid(row=0, column=0, padx=(0, 10))
        self.presets_combo = ttk.Combobox(voices, textvariable=self.preset_choice, state='readonly')
        self.presets_combo.grid(row=0, column=1, sticky='ew')
        self.presets_combo.bind('<<ComboboxSelected>>', self.select_preset)
        self.moments.build(self.editor_pages['Moments'])
        self.access_panel.build(self.editor_pages['Start'])
        self.drum_panel.build(self.editor_pages['Drums'])
        self.sequence_panel.build(self.editor_pages['Sequencer'])
        self.duet_panel.build(self.editor_pages['Duet'])
        self.effects.build(self.editor_pages['Effects'], row=0)
        self.generative_panel.build(self.editor_pages['Generative'], row=0, show_actions=False)
        self.live.build_midi(self.editor_pages['MIDI'], row=0)
        self.live.build_arp(self.editor_pages['Generative'], row=1)
        # One visible prediction switch; existing shortcuts share this control.
        self.prediction_combo=self.generative_panel.controls['predictive']

        # Transport and emergency Stop remain visible in both views.
        transport = ttk.Frame(self.root, padding=(16, 7), style='PedalTransport.TFrame')
        self.transport = transport
        transport.grid(row=2, column=0, sticky='ew', padx=12, pady=(0, 4))
        transport.columnconfigure(0, weight=1)
        strip = ttk.Frame(transport, style='Card.TFrame')
        strip.grid(row=0, column=0, sticky='ew')
        self.workshop_transport=strip
        self.simple_transport=ttk.Frame(transport,style='Card.TFrame')
        ttk.Label(self.simple_transport,text='Play a key.',style='Card.TLabel').pack(side='left',padx=(0,18))
        ttk.Label(self.simple_transport,text='Volume',style='Card.TLabel').pack(side='left',padx=(0,8))
        ttk.Scale(self.simple_transport,from_=-48,to=18,variable=self.listening_level,length=160,
                  command=lambda value:self.listening_changed()).pack(side='left')
        ttk.Label(self.simple_transport,textvariable=self.playroom.level_text,style='Card.TLabel',width=6).pack(side='left',padx=8)
        ttk.Button(self.simple_transport,text='STOP / fade',style='Stop.TButton',command=self.fade_stop).pack(side='right')
        ttk.Button(self.simple_transport,text='Play note',command=self.play).pack(side='right',padx=8)
        self.note_text.set('C4')
        octave = ttk.Combobox(strip, textvariable=self.octave, values=tuple(KEYBOARD_OCTAVES), state='readonly', width=7)
        octave.pack(side='left', padx=(0, 6))
        octave.bind('<<ComboboxSelected>>', self.change_octave)
        shape = ttk.Combobox(strip, textvariable=self.shape, values=SHAPES, state='readonly', width=19)
        shape.pack(side='left', padx=(0, 10))
        shape.bind('<<ComboboxSelected>>', lambda event: self.preview_changed())
        ttk.Label(strip, text='Arp', style='Card.TLabel').pack(side='left', padx=(0, 4))
        arp = ttk.Combobox(strip, textvariable=self.live.arp_enabled, values=('Off', 'On'), state='readonly', width=4)
        arp.pack(side='left')
        arp.bind('<<ComboboxSelected>>', lambda event: (self.live.update_arp(), self._sync_pedal()))
        ttk.Label(strip, text='BPM', style='Card.TLabel').pack(side='left', padx=(8, 4))
        tempo = ttk.Spinbox(strip, from_=60, to=160, textvariable=self.bpm, width=4, command=self.preview_changed)
        tempo.pack(side='left')
        tempo.bind('<KeyRelease>', lambda event: self.preview_changed())
        ttk.Button(strip, text='STOP / fade', style='Stop.TButton', command=self.fade_stop).pack(side='right')
        ttk.Button(strip, text='Play' if not self.silent else 'Render', style='Play.TButton', command=self.play).pack(side='right', padx=6)
        ttk.Button(strip, text='Export', command=self.show_exports).pack(side='right', padx=4)
        self.keyboard = tk.Canvas(transport, height=55, highlightthickness=0, takefocus=True)
        self.performance_label=tk.Label(transport,textvariable=self.performance_status,height=2,anchor='w',justify='left',wraplength=850)
        self.performance_label.grid(row=1,column=0,sticky='ew',pady=(5,0))
        self.performance_label.bind('<Configure>',lambda event:self.performance_label.configure(wraplength=max(1,event.width)))
        self.keyboard_guide_text=tk.StringVar(self.root,'')
        ttk.Label(transport,textvariable=self.keyboard_guide_text,style='CardAccent.TLabel').grid(row=2,column=0,sticky='w',pady=(3,0))
        self.keyboard.grid(row=3, column=0, sticky='ew', pady=(5, 0))
        keep_row=ttk.Frame(transport,style='Card.TFrame')
        keep_row.grid(row=4,column=0,sticky='ew',pady=(5,0));keep_row.columnconfigure(1,weight=1)
        keep_actions=ttk.Frame(keep_row,style='Card.TFrame');keep_actions.grid(row=0,column=0,sticky='w',padx=(0,10))
        ttk.Button(keep_actions,text='MAKE AWESOME',style='Play.TButton',command=self.make_awesome).pack(side='left',padx=(0,8))
        self.keep_button=ttk.Button(keep_actions,text='KEEP THAT! / Ctrl+K',style='Play.TButton',command=self.keep_that)
        self.keep_button.pack(side='left')
        self.keep_label=ttk.Label(keep_row,textvariable=self.keep_status,style='Hint.TLabel',wraplength=370)
        self.keep_label.grid(row=0,column=1,sticky='ew')
        self.keep_label.bind('<Configure>',lambda event:self.keep_label.configure(wraplength=max(1,event.width)))
        self.keyboard.bind('<Configure>', lambda event: self.draw_keyboard())
        self.keyboard.bind('<Button-1>', self.click_key)
        self.keyboard.bind('<Left>',lambda event:self.keyboard_select(-1))
        self.keyboard.bind('<Right>',lambda event:self.keyboard_select(1))
        self.keyboard.bind('<Return>',lambda event:self.keyboard_play())
        self.keyboard.bind('<space>',lambda event:self.keyboard_play())
        self.keyboard.configure(highlightthickness=2)
        # Fixed line count prevents long status details from shrinking the pedal.
        self.status_label = tk.Label(self.root, textvariable=self.status, height=2, width=1,
                                     anchor='w', justify='left', wraplength=850)
        self.status_label.grid(row=3, column=0, sticky='ew', padx=18, pady=(1, 7))
        self.status_label.bind('<Configure>', lambda event: self.status_label.configure(wraplength=max(1, event.width)))
        self.show_page('pedal')
        self._sync_pedal()
        self.playroom.build(colors)

    def set_workspace(self, view, remember=True, update_mode=True):
        if view not in ('Playroom','Workshop'):raise ValueError('Unknown workspace view.')
        previous=self.workspace_view
        self.workspace_view=view
        if update_mode:
            self.basic_mode=view=='Playroom'
            self.live.runtime.set_scale_guard(self.basic_mode)
            self.draw_keyboard()
        if view=='Playroom':
            self.pedal_page.grid_remove();self.playroom.frame.grid()
            self.workshop_shortcuts.pack_forget()
            self.workshop_transport.grid_remove();self.simple_transport.grid(row=0,column=0,sticky='ew')
            self.performance_label.grid_remove()
            if previous=='Workshop' and remember:self.playroom.use_current()
        else:
            self.playroom.frame.grid_remove();self.pedal_page.grid()
            self.workshop_shortcuts.pack(side='top',fill='x')
            self.simple_transport.grid_remove();self.workshop_transport.grid()
            self.performance_label.grid()
        for key,button in self.workspace_buttons.items():
            selected='Playroom' if self.basic_mode else 'Workshop'
            button.configure(style='Selected.Nav.TButton' if key==selected else 'Nav.TButton')
        self._fit_window()

    def _fit_window(self):
        """Keep the fixed pedal and transport usable at the current font scale."""
        self.root.update_idletasks()
        if getattr(self,'workspace_view','Workshop')=='Playroom':
            widgets=(self.navigation,self.playroom.content,self.transport)
            sizes=[(w.winfo_reqwidth(),w.winfo_reqheight()) for w in widgets]
            if not all(type(v) is int and v>0 for pair in sizes for v in pair):return
            width=max(880,max(pair[0] for pair in sizes)+48)
            available=max(520,self.root.winfo_screenheight()-80)
            self.root.minsize(width,min(620,available))
            journey=getattr(self,'mesi_journey',None)
            extra=journey.frame.winfo_reqheight()+6 if journey is not None and hasattr(journey,'frame') else 0
            if type(extra) is not int:extra=0
            self.root.geometry(f'{max(980,width)}x{min(850+extra,available)}')
            return
        requested = [(widget.winfo_reqwidth(), widget.winfo_reqheight()) for widget in
                     (self.navigation, self.pedal_content, self.transport, self.status_label)]
        # Test doubles do not report real pixel geometry.
        if not all(type(value) is int and value > 0 for pair in requested for value in pair):
            return
        navigation, pedal, transport, status = requested
        width = max(880, navigation[0], pedal[0] + 60, transport[0] + 24)
        section_widths=[page.winfo_reqwidth() for page in getattr(self,'editor_pages',{}).values()]
        if all(type(value) is int for value in section_widths):width=max(width,max(section_widths,default=0)+60)
        height = max(700, navigation[1] + pedal[1] + 30 + transport[1] + 4 + status[1] + 8)
        screen_height=self.root.winfo_screenheight()
        available=max(520,screen_height-80) if type(screen_height) is int else height
        self.root.minsize(width,min(620,available))
        self.root.geometry(f'{max(980, width)}x{min(max(760,height),available)}')

    def show_page(self, page):
        sections={'start':'Start','edit':'Sound','effects':'Effects','generative':'Generative','sequence':'Sequencer','duet':'Duet','midi':'MIDI','drums':'Drums','moments':'Moments'}
        if page!='pedal' and page not in sections:raise ValueError('Unknown MES page.')
        if hasattr(self,'playroom') and hasattr(self.playroom,'frame') and self.workspace_view!='Workshop':
            self.set_workspace('Workshop',remember=False,update_mode=False)
        self._visible_page=page
        if page=='moments':self.moments.refresh()
        if page=='pedal':self.editor_canvas.yview_moveto(0)
        else:
            self.editor_section.set(sections[page]);self.show_editor_section()
        self._sync_navigation()

    def _sync_navigation(self):
        # A shortcut must remain clickable after the user scrolls away from it.
        for key,button in self.page_buttons.items():
            button.configure(style='Selected.Nav.TButton' if key==self._visible_page else 'Nav.TButton')
            button.configure(state='normal')

    def show_generative(self):
        self.show_page('generative')

    def show_editor_section(self):
        frame=self.editor_pages[self.editor_section.get()]
        self.root.update_idletasks()
        y,height=frame.winfo_y(),self.editor_host.winfo_reqheight()
        if type(y) is int and type(height) is int and height>0:
            self.editor_canvas.yview_moveto(max(0,y-8)/height)
        self._sync_navigation()

    def _board_scrolled(self, first, last):
        self.board_scroll.set(first,last)
        if getattr(self,'workspace_view','Workshop')=='Playroom':return
        if not hasattr(self,'editor_pages'):
            return
        top=float(first)*self.editor_host.winfo_reqheight()+12
        current='pedal'
        keys={'Start':'start','Sound':'edit','Effects':'effects','Drums':'drums','Sequencer':'sequence','Duet':'duet','Generative':'generative','MIDI':'midi','Moments':'moments'}
        for name,frame in self.editor_pages.items():
            if frame.winfo_y()<=top:current=keys[name]
        if current!=getattr(self,'_visible_page',None):
            self._visible_page=current;self._sync_navigation()

    def _install_scroll_guards(self):
        # Tk's closed combobox/spinbox class bindings edit values before the
        # toplevel receives the wheel. Consume it at the widget instead.
        # Only main-window controls are guarded: an opened dropdown's list
        # keeps its native scrolling, and keyboard/click editing stays intact.
        def visit(parent):
            for widget in parent.winfo_children():
                if widget.winfo_class() in ('TCombobox','TSpinbox','Spinbox','TScale','Scale'):
                    for event in ('<MouseWheel>','<Button-4>','<Button-5>'):
                        widget.bind(event,self._scroll_board)
                visit(widget)
        visit(self.root)

    def _scroll_board(self,event):
        # Piano roll, timeline and moment lists retain their own view scrolling.
        canvas=self.playroom.canvas if getattr(self,'workspace_view','Workshop')=='Playroom' else self.editor_canvas
        number=getattr(event,'num',None)
        delta=120 if number==4 else -120 if number==5 else event.delta
        if delta:canvas.yview_scroll(-int(delta/120) or (-1 if delta>0 else 1),'units')
        return 'break'

    def show_atmosphere(self):
        from .atmosphere_presets import SCENES
        menu = getattr(self, '_atmosphere_menu', None)
        if menu is None:
            menu = self._atmosphere_menu = tk.Menu(self.root, tearoff=False, background=self.colors['panel'], foreground=self.colors['text'], activebackground=self.colors['accent'], activeforeground=self.colors['inset'])
            for name in SCENES:
                menu.add_command(label=SCENE_NAMES[name], command=lambda name=name: self.apply_atmosphere(name))
        try:
            menu.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())
        finally:
            menu.grab_release()

    def apply_atmosphere(self, name):
        from .atmosphere_presets import SCENES, DESCRIPTIONS
        self.effects.apply(SCENES[name])
        self.awesome_take.set(SCENE_NAMES[name])
        self.status.set(DESCRIPTIONS[name] + ' Fine-tune in the FX pedals below.')

    def show_exports(self):
        menu = getattr(self, '_export_menu', None)
        if menu is None:
            menu = self._export_menu = tk.Menu(self.root, tearoff=False, background=self.colors['panel'], foreground=self.colors['text'], activebackground=self.colors['accent'], activeforeground=self.colors['inset'])
            menu.add_command(label='Export WAV...', command=self.export_wav)
            menu.add_command(label='Export MIDI...', command=self.export_midi)
        try:
            menu.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())
        finally:
            menu.grab_release()

    def _resize_pedal(self, event):
        self.pedal_surface.itemconfigure(self._pedal_window, width=max(1, event.width-36))
        self._draw_enclosure()

    def _draw_enclosure(self):
        colors = getattr(self, 'colors', THEMES[self.theme.get()])
        canvas = self.pedal_surface
        width, height = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
        canvas.configure(bg=colors['bg'])
        canvas.delete('enclosure')
        canvas.create_rectangle(3, 3, width-3, height-3, fill=colors['panel'], outline=colors['border'], width=3, tags='enclosure')
        canvas.create_line(7,height-8,7,6,width-8,6,fill=colors['muted'],width=2,tags='enclosure')
        canvas.create_line(8,height-7,width-7,height-7,width-7,8,fill=colors['inset'],width=5,tags='enclosure')
        for x, y in ((11, 11), (width-11, 11), (11, height-11), (width-11, height-11)):
            canvas.create_oval(x-4, y-4, x+4, y+4, fill=colors['border'], outline=colors['muted'], tags='enclosure')
            canvas.create_line(x-2, y+2, x+2, y-2, fill=colors['inset'], tags='enclosure')
        canvas.tag_lower('enclosure')

    def set_pedal_control(self, name, value):
        import math
        fields = {'tone': ('brightness', 0, 2), 'space': ('reverb', 0, .65),
                  'echo': ('delay', 0, .5), 'level': ('output_db', -48, -6)}
        if name not in fields or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError('Choose a valid pedal control and finite value.')
        field, low, high = fields[name]
        if not low <= value <= high:
            raise ValueError(f'{name} must be between {low} and {high}.')
        if name in ('tone', 'level'):
            self.values[field].set(value)
            self.control_changed(field)
        else:
            self.effects.apply(replace(self.effects.current(), enabled=True, **{field: value}))
        self._sync_pedal()

    def toggle_pedal_bypass(self):
        self.effects.apply(replace(self.effects.current(), enabled=not self.effects.current().enabled))
        self._sync_pedal()

    def _sync_pedal(self):
        values = getattr(self, 'pedal_values', None)
        effects = self.effects.current()
        if values is not None:
            for name, value in (('tone', self.values['brightness'].get()), ('level', self.values['output_db'].get()),
                                ('space', effects.reverb), ('echo', effects.delay)):
                if values[name].get() != value:
                    values[name].set(value)
        bypass = getattr(self, 'pedal_bypass_button', None)
        if bypass is not None and getattr(self, '_pedal_last_fx_enabled', None) != effects.enabled:
            bypass.configure(text='FX enabled' if effects.enabled else 'FX bypassed', active=effects.enabled)
            self._pedal_last_fx_enabled = effects.enabled
        status = getattr(self, 'pedal_status', None)
        if status is not None:
            mode = 'FX on' if effects.enabled else 'Dry voice'
            motion = 'Arp on' if self.live.arp_on else 'Arp off'
            connection = 'MIDI connected' if self.live.input is not None else 'Play a note or chord'
            text = f'{mode}  ·  {motion}  ·  {connection}'
            if status.get() != text:
                status.set(text)

    def apply_theme(self):
        colors = self.colors = THEMES[self.theme.get()]
        if getattr(self,'moments',None) is not None:self.moments.timeline.set_theme(colors)
        self.sequence_panel.set_theme(colors)
        self.drum_panel.set_theme(colors)
        self.root.configure(background=colors['bg'])
        s = self.style
        s.configure('.', font=('Segoe UI', 10), background=colors['bg'], foreground=colors['text'])
        s.configure('Moment.Treeview',background=colors['inset'],fieldbackground=colors['inset'],foreground=colors['text'],rowheight=30)
        s.map('Moment.Treeview',background=[('selected',colors['accent'])],foreground=[('selected',colors['bg'])])
        s.configure('Moment.Treeview.Heading',background=colors['panel'],foreground=colors['accent'])
        s.configure('TFrame', background=colors['bg'])
        s.configure('TLabel', background=colors['bg'], foreground=colors['text'])
        s.configure('Title.TLabel', font=('Segoe UI Semibold', 23))
        s.configure('Subtitle.TLabel', font=('Segoe UI', 12), foreground=colors['muted'])
        s.configure('Eyebrow.TLabel', font=('Segoe UI Semibold', 9), foreground=colors['accent'])
        s.configure('Accent.TLabel', foreground=colors['accent'], font=('Segoe UI Semibold', 11))
        s.configure('Muted.TLabel', foreground=colors['muted'])
        s.configure('Card.TFrame', background=colors['panel'])
        s.configure('Rack.TFrame',background=colors['panel'],borderwidth=3,relief='raised',
                    lightcolor=colors['border'],darkcolor=colors['inset'],bordercolor=colors['inset'])
        s.configure('PedalTransport.TFrame', background=colors['panel'], borderwidth=3,
                    relief='solid', bordercolor=colors['border'])
        for name in ('Card.TLabel', 'CardHeading.TLabel', 'CardMuted.TLabel', 'CardAccent.TLabel', 'Hint.TLabel'):
            s.configure(name, background=colors['panel'], foreground=colors['text'])
        s.configure('CardHeading.TLabel', font=('Segoe UI Semibold', 10), foreground=colors['accent'])
        s.configure('CardMuted.TLabel', foreground=colors['muted'], font=('Segoe UI', 9))
        s.configure('CardAccent.TLabel', foreground=colors['accent'])
        s.configure('Hint.TLabel', foreground=colors['muted'], font=('Segoe UI', 8))
        s.configure('TButton', padding=(8, 6), background=colors['hover'], bordercolor=colors['border'], foreground=colors['text'])
        s.map('TButton', background=[('active', colors['border'])], foreground=[('disabled', colors['muted'])])
        s.configure('Nav.TButton',padding=(9,5),font=('Segoe UI Semibold',9))
        s.configure('Selected.Nav.TButton',background=colors['accent'],foreground=colors['inset'])
        s.map('Selected.Nav.TButton',background=[('active',colors['accent'])])
        s.configure('LoreTitle.TLabel',background=colors['panel'],foreground=colors['accent'],font=('Georgia',18,'bold'))
        s.configure('LoreRole.TLabel',background=colors['panel'],foreground=colors['muted'],font=('Segoe UI',9))
        s.configure('Rune.TLabel',background=colors['panel'],foreground=colors['accent'],font=('Consolas',23,'bold'))
        s.configure('TRadiobutton',background=colors['panel'],foreground=colors['text'])
        s.map('TRadiobutton',background=[('active',colors['hover'])],indicatorcolor=[('selected',colors['accent']),('!selected',colors['inset'])])
        s.configure('Vertical.TScrollbar',background=colors['hover'],troughcolor=colors['bg'],arrowcolor=colors['accent'])
        s.configure('Play.TButton', background=colors['accent'], foreground=colors['inset'], font=('Segoe UI Semibold', 10))
        s.map('Play.TButton', background=[('active', '#dde8b4')])
        s.configure('Stop.TButton', background='#713e39', foreground='#fff1e5', font=('Segoe UI Semibold', 10))
        s.map('Stop.TButton', background=[('active', '#8c4a43')])
        for style in ('TEntry', 'TCombobox', 'TSpinbox'):
            s.configure(style, fieldbackground=colors['inset'], foreground=colors['text'], arrowcolor=colors['accent'], padding=4)
            s.map(style, fieldbackground=[('readonly', colors['inset'])], foreground=[('readonly', colors['text'])])
        s.configure('Horizontal.TScale', background=colors['panel'], troughcolor=colors['inset'])
        factor=1.2 if getattr(self,'text_size',None) is not None and self.text_size.get()=='Larger labels' else 1.
        for style,family,size,weight in (('.', 'Segoe UI',10,'normal'),('Hint.TLabel','Segoe UI',9,'normal'),('CardMuted.TLabel','Segoe UI',9,'normal'),('CardHeading.TLabel','Segoe UI Semibold',10,'normal'),('Nav.TButton','Segoe UI Semibold',9,'normal'),('LoreTitle.TLabel','Georgia',18,'bold'),('LoreRole.TLabel','Segoe UI',9,'normal')):
            s.configure(style,font=(family,round(size*factor),weight))
        self.root.option_add('*TCombobox*Listbox.background', colors['inset'])
        self.root.option_add('*TCombobox*Listbox.foreground', colors['text'])
        self.root.option_add('*TCombobox*Listbox.selectBackground', colors['hover'])
        self.root.option_add('*TCombobox*Listbox.selectForeground', colors['text'])
        for name in ('_atmosphere_menu','_export_menu'):
            menu=getattr(self,name,None)
            if menu is not None:menu.configure(background=colors['panel'],foreground=colors['text'],activebackground=colors['accent'],activeforeground=colors['inset'])
        self._sync_navigation()
        # Decode bundled art only; thumbnails are in-memory UI display, no source edits.
        try:
            if self.theme.get() not in self.art_images:
                from PIL import Image, ImageTk
                with Image.open(APP_ROOT / 'art' / colors['art']) as source:
                    picture = source.copy()
                    picture.thumbnail((80, 36), Image.Resampling.LANCZOS)
                self.art_images[self.theme.get()] = ImageTk.PhotoImage(picture, master=self.root)
            self.art_label.configure(image=self.art_images[self.theme.get()], text='')
        except (ImportError, OSError, tk.TclError):
            self.art_error = 'Bundled art could not be displayed; the sound editor is available.'
            self.art_label.configure(image='', text='P A N T H E O N', style='Accent.TLabel')
        self.wave.configure(bg=colors['inset'])
        self.keyboard.configure(bg=colors['panel'],highlightbackground=colors['border'],highlightcolor=colors['accent'])
        if hasattr(self,'performance_label'):self.performance_label.configure(bg=colors['panel'],fg=colors['text'],font=('Segoe UI',round(9*factor)))
        if hasattr(self,'playroom') and hasattr(self.playroom,'frame'):self.playroom.set_theme(colors)
        self.effects.set_theme(colors)
        self.viewport.configure(bg=colors['bg'])
        self.editor_canvas.configure(bg=colors['bg'])
        self.pedal_lcd.configure(bg=colors['inset'])
        self.status_label.configure(bg=colors['bg'], fg=colors['muted'], font=('Segoe UI', 10))
        for index, label in enumerate(self.pedal_lcd_labels):
            label.configure(bg=colors['inset'], fg=colors['accent'] if index == 0 else colors['muted'])
        for dial in self.pedal_dials.values():
            dial.set_theme(colors)
        for switch in (self.awesome_footswitch, self.awesome_compare_button, self.pedal_bypass_button):
            switch.set_theme(colors)
        self._draw_enclosure()
        self.draw_wave()
        self.draw_keyboard()

    def set_readability(self):
        self.apply_theme();self._fit_window()
        self.status.set('Label size updated. Start / Edit without the knobs provides direct text values; the graphical grids keep their geometry.')

    def _install_access_keys(self):
        for number,page in enumerate(('pedal','start','edit','effects','drums','sequence','duet','generative','midi'),1):
            self.root.bind('<Control-Key-'+str(number)+'>',lambda event,page=page:self._jump_focus(page))
        self.root.bind('<Control-m>',lambda event:self._jump_focus('moments'))
        self.root.bind('<F1>',lambda event:self._jump_focus('start'))
        self.root.bind('<Control-Key-0>',lambda event:self._key_action(lambda:self.set_workspace('Playroom')))
        self.root.bind('<Control-Shift-S>',lambda event:self._key_action(self.save_pipeline))
        self.root.bind('<Control-o>',lambda event:self._key_action(self.load_pipeline))
        self.root.bind('<FocusIn>',self._reveal_focus,add='+')

    def _key_action(self,callback):callback();return 'break'

    def _jump_focus(self,page):
        self.show_page(page)
        container=self.pedal_content if page=='pedal' else self.editor_pages[self.editor_section.get()]
        def first(widget):
            for child in widget.winfo_children():
                if child.winfo_class() in ('TButton','Button','TCombobox','TEntry','TSpinbox'):
                    child.focus_set();return True
                if first(child):return True
            return False
        first(container)
        return 'break'

    def _reveal_focus(self,event):
        widget=event.widget;parent=widget
        playroom=getattr(self,'workspace_view','Workshop')=='Playroom'
        host=self.playroom.content if playroom else self.editor_host
        canvas=self.playroom.canvas if playroom else self.editor_canvas
        while parent is not None and parent is not host:parent=getattr(parent,'master',None)
        if parent is None:return
        self.root.update_idletasks()
        y=widget.winfo_rooty()-host.winfo_rooty();top=canvas.canvasy(0)
        height=canvas.winfo_height();total=host.winfo_reqheight()
        if y<top+8:canvas.yview_moveto(max(0,y-8)/total)
        elif y+widget.winfo_height()>top+height-8:canvas.yview_moveto(max(0,y+widget.winfo_height()-height+8)/total)

    def keyboard_select(self,delta):
        base=keyboard_base(self.octave.get())
        note=max(base,min(base+12,self.root_note+delta))
        while base <= note <= base+12 and not self._key_allowed(note):
            note += 1 if delta > 0 else -1
        if base <= note <= base+12:self.root_note=note
        self.note_text.set('Root: '+note_name(self.root_note));self.draw_keyboard()
        self.status.set(note_name(self.root_note)+' selected. Enter or Space plays; arrow keys only select.')
        return 'break'

    def keyboard_play(self):self.play();return 'break'

    def _capture_sound(self):
        try:return self.pipeline_snapshot()
        except (ValueError,tk.TclError):return None

    def _remember_sound(self,pipeline):
        self._recovery_sound=pipeline
        panel=getattr(self,'access_panel',None)
        if panel is not None:
            panel.recovery.set('Restore point: '+pipeline.name+'. Restoring stops playback and keeps a return point for the current sound.')
            if panel.restore_button is not None:panel.restore_button.configure(state='normal')

    def keep_restore_point(self,announce=True):
        previous=self._capture_sound()
        if previous is None:
            if announce:self.status.set('Complete the current numeric edit before keeping a restore point.')
            return
        self._remember_sound(previous)
        if announce:self.status.set('Kept a complete sound restore point. Use Start / Restore previous sound to return.')

    def restore_previous_sound(self):
        previous=getattr(self,'_recovery_sound',None)
        if previous is None:return
        try:
            self.apply_pipeline(previous)
            self.status.set('Previous complete sound restored; playback stopped. Restore again swaps back.')
        except (ValueError,OSError,RuntimeError,tk.TclError) as error:self.show_error(error)

    def prepare_path(self,path):
        try:
            pipeline=starter_pipeline(path);self.apply_pipeline(pipeline)
            self.access_panel.guide.set(PATHS[path][2]);self.status.set(PATHS[path][2])
            self._update_performance_status()
        except (ValueError,OSError,RuntimeError,tk.TclError) as error:self.show_error(error)

    def _update_performance_status(self):
        panel=getattr(self,'access_panel',None)
        if panel is None:return
        live=self.live;snapshot=live.generative.snapshot()
        routing,detail=performance_summary(sequence=live.sequencer.snapshot[0],drums=live.drums.snapshot[0] or live.garden_drums_active,
            arp_enabled=live.arp_on,arp_active=live.arp_on and live.runtime._arp_origin is not None,
            duet=live.duet_settings,partner_active=live.runtime.duet.snapshot[0],audition=self.duet_panel.audition.get(),
            settings=live.generative_settings,transitions=snapshot.transitions,fx_enabled=live.effective_effects.enabled,midi_connected=live.input is not None,continuing=live.runtime.duet.continuing)
        if live.held_space_status.held:
            routing += ' | Space: held'
            detail += ' Hearth Lantern holds captured atmosphere. Let it go fades the bed; STOP clears it.'
        if self.performance_status.get()!=routing:self.performance_status.set(routing)
        text=routing+'\n'+detail
        if panel.now.get()!=text:panel.now.set(text)

    def current(self):
        return self.base_preset.changed(**{key: round(var.get(), 4) for key, var in self.values.items()})

    def _mark_sound_edited(self):
        if hasattr(self,'mesi_journey'):self.mesi_journey.reset()
        choice = getattr(self, 'sound_choice', None)
        if choice is not None:
            choice.set('Unsaved sound')
        hint = getattr(self, 'sound_hint', None)
        if hint is not None:
            hint.set(DEFAULT_SOUND_HINT)

    def update_controls(self):
        instrument = self.base_preset.instrument
        self.sliders['attack_ms'].configure(to=5000 if instrument in SUSTAINED else 120)
        self.sliders['mallet'].state(['!disabled'] if instrument in ('marimba', 'pluck', 'bass', 'reed') or instrument in VOICES or instrument in HORIZONS else ['disabled'])
        for field, var in self.values.items():
            value = var.get()
            text = f'{value:.1f} ms' if field == 'attack_ms' else f'{value:.1f} dB' if field == 'output_db' else f'{value*100:.0f}%' if field == 'room' else f'{value:.2f}×'
            self.value_labels[field].configure(text=text)
        self.trim_label.set('Approved wooden tone · fixed −3 dB performance trim' if instrument == 'marimba' else 'Original coastal synthesis · 48 kHz')

        if instrument in HORIZONS:
            self.trim_label.set('Stereo recordings + synthesis / Character sets the live Dream blend')
            self.value_labels['mallet'].configure(text=f"{self.values['mallet'].get()*50:.0f}%")

    def control_changed(self, field):
        if self.loading:
            return
        self._mark_sound_edited()
        self._stop_preview()
        self.live.set_preset(self.current())
        self.update_controls()
        self.sound_label.set(f'{self.base_preset.name} · edited')
        self.status.set('Sound updated. Room and output are live; tone changes apply to new notes.')
        self._sync_pedal()

    def apply_preset(self, preset, *, seamless=False):
        self._mark_sound_edited()
        self._stop_preview()
        self.live.set_preset(preset, reset_notes=not seamless)
        self.loading = True
        self.base_preset = preset
        self.instrument.set(INSTRUMENTS[preset.instrument])
        for field, var in self.values.items():
            var.set(getattr(preset, field))
        self.preset_name.set(f'My {INSTRUMENTS[preset.instrument].lower()}' if preset == factory(preset.instrument) else preset.name)
        self.sound_label.set(preset.name + (' · factory' if preset == factory(preset.instrument) else ' · saved'))
        self.preset_choice.set('Factory: ' + INSTRUMENTS[preset.instrument] if preset == factory(preset.instrument) else 'Saved: ' + preset.name)
        self.loading = False
        self.update_controls()
        self.status.set(f'Loaded {preset.name}. Ready when you are.')
        self._sync_pedal()

    def select_instrument(self, event=None):
        self.keep_restore_point(announce=False)
        kind = next(k for k, v in INSTRUMENTS.items() if v == self.instrument.get())
        self.apply_preset(factory(kind))

    def reset_current(self):
        self.keep_restore_point(announce=False)
        self.apply_preset(factory(self.base_preset.instrument))

    def restore_approved(self):
        self.keep_restore_point(announce=False)
        self.live.set_duet(DuetSettings())
        self.live.sequencer.stop()
        self.sequence_panel.apply(SequencePattern(), notify=False)
        self.drum_panel.apply(DrumPattern(),notify=False)
        self.live.configure_drums(DrumPattern(),SequencePattern(),96.)
        self.listening_level.set(0.)
        self.live.set_output_gain(0.)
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

    def apply_soundscape_frame(self, settings):
        self._soundscape_gesture = True
        try:self.effects.apply(settings)
        finally:self._soundscape_gesture = False

    def effects_changed(self, settings):
        self._mark_sound_edited()
        gesture = getattr(self, '_soundscape_gesture', False)
        if not getattr(self, '_applying_awesome', False) and (not gesture or self._awesome_undo is not None):
            self._clear_awesome()
        if not gesture:self._stop_preview()
        if gesture:self.live.set_effects(settings, preserve_adaptive=True)
        else:self.live.set_effects(settings)
        if not gesture:self.status.set('Deep Sea effects enabled. Click Play or use connected MIDI.' if settings.enabled else 'Deep Sea effects bypassed; extra tails cleared.')
        self._sync_pedal()

    def generative_changed(self, settings):
        self._mark_sound_edited()
        if not getattr(self, '_applying_awesome', False):
            self._clear_awesome()
        previous = self.live.generative_settings
        if ((settings.adaptive and not previous.adaptive) or (settings.predictive_fx and not previous.predictive_fx)) and not self.effects.current().enabled:
            self.effects.apply(replace(self.effects.current(), enabled=True))
        self.live.set_generative(settings)
        if settings.predictive and not previous.predictive and not self.live.duet_settings.enabled:
            self.live.arp_enabled.set('On')
            self.live.update_arp()
        self.status.set('Generative controls updated. Play notes to teach the model; Freeze keeps what it learned.')
        self._sync_pedal()

    def make_awesome(self, direction=None):
        try:
            bpm = float(self.bpm.get())
            snapshot = self.live.generative.process_pending()
            original = self._awesome_undo or (self.effects.current(), self.generative_panel.current())
            variation = self._awesome_variant + 1 if self._awesome_undo else 0
            context = self._awesome_context if self._awesome_undo else snapshot
            if direction is not None:
                variation = (direction-_awesome_start(context)[0]) % 4
            enhanced, generated, explanation = make_awesome(*original, context, self.live.arp_on,
                                                           bpm=bpm, variation=variation)
            # Audition variations from one stable original, never cumulative boosts.
            full = (replace(enhanced, enabled=True), generated)
            amount = getattr(self, '_awesome_amount', 1.0) if self._awesome_undo else 1.0
            result = scale_awesome(full, amount)
            self._apply_awesome(result)
            self._awesome_undo, self._awesome_result = original, result
            self._awesome_full, self._awesome_amount = full, amount
            self._awesome_variant = variation
            self._awesome_context = context
            self._awesome_original_active = False
            explanation = awesome_caption(explanation)
            self._awesome_description = explanation
            self._show_awesome_state(explanation + ' Click Make Awesome again for another take.')
            self.status.set(self._awesome_description.split(':', 1)[0] +
                            '. Compare with Original FX, or click Awesome for another take. Details in Generative / Night Lens.')
        except (ValueError, tk.TclError) as error:
            self.show_error(error)

    def set_performance_control(self, name, value):
        from .performance_scenes import shape_sound
        try:
            before=(self.current(),self.effects.current(),self.live.duet_settings)
            voice,fx,duet=shape_sound(*before,name,value,float(self.bpm.get()))
            if voice!=before[0]:
                self.loading=True
                try:
                    self.base_preset=voice
                    for key,var in self.values.items():var.set(getattr(voice,key))
                finally:self.loading=False
                self.live.set_preset(voice);self.update_controls()
            if fx!=before[1]:self.effects.apply(fx)
            if duet!=before[2]:self.duet_changed(duet)
            self._mark_sound_edited();self._sync_pedal()
            self.status.set(name+' updated. Tone shapes new notes; Space and Motion animate effects; Companion keeps your lead intact.')
        except (ValueError,tk.TclError) as error:self.show_error(error)

    def set_awesome_amount(self, value):
        """Set wet strength without changing the treatment's rhythm or A/B state."""
        import math
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 100:
            raise ValueError('Awesome mix must be between 0 and 100 percent.')
        if getattr(self, '_syncing_awesome_amount', False) or getattr(self, '_awesome_full', None) is None:
            return
        result = scale_awesome(self._awesome_full, value / 100)
        self._awesome_amount, self._awesome_result = value / 100, result
        if not self._awesome_original_active:
            self._apply_awesome(result)
        self._show_awesome_state(self._awesome_description)
        self.status.set(f'Awesome mix {value:.0f}%. ' +
                        ('Original FX are still active; Awesome FX returns to your adjusted take.'
                         if self._awesome_original_active else
                         'Dry voice; raise the mix to bring back your treatment.' if value == 0 else
                         'Echo timing and pattern stay fixed. Save Sound keeps this mix.'))

    def _apply_awesome(self, pair):
        self._applying_awesome = True
        try:
            effects, settings = pair
            self.effects.apply(effects)
            self.generative_panel.apply(settings, notify=False)
            self.live.set_generative(settings)
            self.live.sync_generative()
            self._sync_pedal()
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
                              text='Awesome FX' if original else 'Original FX', active=available and not original)
        if undo is not None:
            undo.configure(state='normal' if available else 'disabled')
        take = getattr(self, 'awesome_take', None)
        if take is not None:
            take.set('Original settings' if available and original else
                     self._awesome_description.split(':', 1)[0] if available else 'Your current sound')
        self._syncing_awesome_amount = True
        try:
            percent = getattr(self, '_awesome_amount', 1.0) * 100
            variable = getattr(self, 'awesome_amount', None)
            if variable is not None and variable.get() != percent:
                variable.set(percent)
            label = getattr(self, 'awesome_amount_label', None)
            if label is not None:
                label.set(f'Awesome mix {percent:.0f}%')
            slider = getattr(self, 'awesome_amount_scale', None)
            if slider is not None:
                slider.state(['!disabled'] if available else ['disabled'])
        finally:
            self._syncing_awesome_amount = False
        self._sync_pedal()

    def _clear_awesome(self):
        self._awesome_undo = self._awesome_result = None
        self._awesome_full = None
        self._awesome_amount = 1.0
        self._awesome_variant = 0
        self._awesome_context = None
        self._awesome_original_active = False
        self._awesome_description = ''
        self._show_awesome_state('Make Awesome explores four full pedal treatments: atmosphere, drive, pulse and echoes. Compare, adjust the mix, then Keep that!')

    def compare_awesome(self):
        if self._awesome_undo is None or self._awesome_result is None:
            return
        self._awesome_original_active = not self._awesome_original_active
        self._apply_awesome(self._awesome_undo if self._awesome_original_active else self._awesome_result)
        text = ('Original FX. Awesome FX returns to your chosen take.' if self._awesome_original_active
                else self._awesome_description)
        self._show_awesome_state(text)
        self.status.set(text if self._awesome_original_active else
                        self._awesome_description.split(':', 1)[0] + '. Your chosen effects are active.')

    def undo_awesome(self):
        if self._awesome_undo is None:
            return
        self._apply_awesome(self._awesome_undo)
        self._clear_awesome()
        self.status.set('Make Awesome undone. Original effects and generative controls restored.')

    def forget_learning(self):
        self.live.forget_learning()
        self.status.set('Learned patterns cleared. Play a phrase to teach a new pattern.')

    def keep_that(self):
        if self.take_writer.future is not None:
            return False
        try:
            if self.take_writer.pending is not None:
                self.take_writer.submit(*self.take_writer.pending)
            else:
                capture=self.live.capture.snapshot()
                self.take_writer.submit(self.store.directory/'takes',capture,self.pipeline_snapshot())
            self.keep_button.state(['disabled'])
            self.keep_status.set('Saving your moment... you can keep playing.')
            if getattr(self,'first_song',None) is not None:self.first_song.keep_started()
            return True
        except (ValueError, OSError, RuntimeError) as error:
            self.keep_status.set(str(error))
            return False

    def _poll_keep(self):
        result=self.take_writer.poll()
        if result is None:return
        path,error=result
        self.keep_button.state(['!disabled'])
        if error is not None:
            self.keep_button.configure(text='Retry Keep that!')
            self.keep_status.set('Save failed; your frozen take is retained. Click Retry. '+str(error))
        else:
            self.keep_button.configure(text='KEEP THAT! / Ctrl+K')
            self.keep_status.set('Saved '+path.name+' - WAV + MIDI + sound')
            self.status.set('Moment saved to '+str(path)+'. Browse it in Songs & moments.')
            if getattr(self,'moments',None) is not None:self.moments.refresh(path.name)
        if getattr(self,'first_song',None) is not None:self.first_song.keep_finished(path,error)

    def pipeline_snapshot(self):
        if hasattr(self,'mesi_journey'):self.mesi_journey.flush()
        self.live.generative.process_pending()
        return Pipeline(self.preset_name.get().strip() or 'My MES pipeline', self.current(),
                        self.effects.current(), self.live.settings(), self.generative_panel.current(),
                        self.live.generative.export_model(), self.sequence_panel.current(), self.live.duet_settings,self.drum_panel.current(),self.listening_level.get(),self.live.band)

    def save_pipeline(self):
        treatment = self._awesome_description.split(':', 1)[0] if self._awesome_undo else ''
        path = filedialog.asksaveasfilename(parent=self.root, title='Save complete MES sound',
            defaultextension='.json', filetypes=[('MES pipeline', '*.json')],
            initialfile=treatment.replace(' ', '-')+'.json' if treatment else 'MES-pipeline.json')
        if path:
            try:
                pipeline = replace(self.pipeline_snapshot(), name=Path(path).stem[:64])
                save_pipeline(path, pipeline)
                self.preset_name.set(pipeline.name)
                try:
                    self.sound_library.save(pipeline)
                    self.refresh_sounds()
                    self.sound_choice.set('Saved: ' + pipeline.name)
                    self.status.set(f'Saved {pipeline.name} and added it to Saved Sounds. The complete sound and learned model are included.')
                except (OSError, ValueError) as error:
                    self.status.set(f'Saved {pipeline.name} to your chosen file. The quick-recall copy could not be kept: {error}')
            except (OSError, ValueError, tk.TclError) as error:
                self.show_error(error)

    def apply_pipeline(self, pipeline, *, seamless=False):
        if not isinstance(pipeline, Pipeline):
            raise ValueError('Expected a validated MES pipeline.')
        previous=self._capture_sound()
        reconnect = self.live.input is not None and self.live.auto_connect_enabled.get() == 'On'
        if not seamless:
            self.stop(announce=False, disconnect=True)
            self.live.changed_scene()
        if self.live._cleanup_failed:
            raise RuntimeError('Device cleanup must finish before loading a pipeline. Press Stop and try again.')
        self.live.set_generative(GenerativeSettings())
        self.live.memory.load_sound(pipeline.model)
        self.apply_preset(pipeline.instrument,seamless=seamless)
        if not seamless:self.live.set_band(pipeline.band)
        if hasattr(self,'band_panel'):self.band_panel.recall(clear=not seamless)
        self.listening_level.set(pipeline.output_gain_db)
        self.live.set_output_gain(pipeline.output_gain_db)
        self.preset_name.set(pipeline.name)
        self.effects.apply(pipeline.effects)
        self.sequence_panel.apply(pipeline.sequence, notify=False)
        self.drum_panel.apply(pipeline.drums,notify=False)
        self.live.configure_drums(pipeline.drums,pipeline.sequence,pipeline.arp.bpm)
        self.live.sequencer.configure(pipeline.sequence, pipeline.arp.bpm)
        self.bpm.set(str(pipeline.arp.bpm))
        self.live.arp_enabled.set('On' if pipeline.arp.enabled else 'Off')
        self.live.division.set(pipeline.arp.division)
        self.live.direction.set(pipeline.arp.direction)
        self.live.octaves.set(str(pipeline.arp.octaves))
        self.live.latch.set('On' if pipeline.arp.latch else 'Off')
        self.live.arp_gate = pipeline.arp.gate
        self.live._arp_was_enabled = pipeline.arp.enabled
        self.live.runtime.set_arp(pipeline.arp)
        self.live.set_duet(pipeline.duet)
        self.draw_keyboard()
        self.generative_panel.apply(pipeline.generative, notify=False)
        self.live.set_generative(pipeline.generative)
        self.live.sync_generative()
        self._awesome_undo = None
        self.generative_panel.set_undo_available(False)
        if reconnect and not seamless:
            self.live.schedule_auto_connect(resume=True)
        if previous is not None:self._remember_sound(previous)
        self.status.set(f'Loaded sound: {pipeline.name}. Held notes and old effect tails cleared.')
        choice = getattr(self, 'sound_choice', None)
        if choice is not None:
            choice.set(pipeline.name)
        take = getattr(self, 'awesome_take', None)
        if take is not None:
            take.set('Sound: ' + pipeline.name)
        self._sync_pedal()

    def refresh_sounds(self):
        sounds, warnings = self.sound_library.list()
        builtins = factory_sounds()
        self.sound_options = {entry.label: entry.pipeline for entry in builtins}
        self.sound_hints = {entry.label: entry.hint for entry in builtins}
        for path, pipeline in sounds:
            self.sound_options['Saved: ' + pipeline.name] = pipeline
        self.sounds_combo.configure(values=tuple(self.sound_options))
        if warnings:
            self.status.set(f'{len(warnings)} saved-sound file issue(s) skipped. Other saved sounds are ready.')

    def select_sound(self, event=None):
        label = self.sound_choice.get()
        pipeline = self.sound_options.get(label)
        if pipeline is None:
            return
        try:
            self.apply_pipeline(pipeline)
            self.sound_choice.set(label)
            self.awesome_take.set(label.split(': ',1)[-1])
            hint = self.sound_hints.get(label, 'Your saved complete sound. Play notes, or open Sequence to start its pattern.')
            self.sound_hint.set(hint)
            self.status.set(f'Loaded {label}. ' + hint)
        except (OSError, ValueError, RuntimeError, tk.TclError) as error:
            self.show_error(error)

    def load_pipeline(self):
        path = filedialog.askopenfilename(parent=self.root, title='Load complete MES sound',
                                         filetypes=[('MES pipeline', '*.json')])
        if path:
            try:
                self.apply_pipeline(load_pipeline(path))
            except (OSError, ValueError, RuntimeError, tk.TclError) as error:
                self.show_error(error)

    def refresh_presets(self):
        self.preset_options = {'Factory: ' + INSTRUMENTS[k]: factory(k) for k in INSTRUMENTS}
        saved, warnings = self.store.list()
        for path, preset in saved:
            self.preset_options['Saved: ' + preset.name] = preset
        self.presets_combo.configure(values=tuple(self.preset_options))
        if warnings:
            self.status.set(f'{len(warnings)} invalid preset file(s) skipped. Other presets are ready.')

    def select_preset(self, event=None):
        self.keep_restore_point(announce=False)
        self.apply_preset(self.preset_options[self.preset_choice.get()])

    def save_preset(self):
        try:
            preset = self.current().changed(name=self.preset_name.get().strip())
            path = self.store.save(preset)
            self.refresh_presets()
            self.base_preset = preset
            self.preset_choice.set('Saved: ' + preset.name)
            self.sound_label.set(preset.name + ' · saved')
            self.status.set(f'Saved {preset.name} in user_presets. Factory sounds are unchanged.')
        except (OSError, ValueError) as error:
            self.show_error(error)

    def load_json(self):
        self.stop(announce=False, disconnect=True)
        path = filedialog.askopenfilename(parent=self.root, title='Load a MES preset', filetypes=[('MES preset', '*.json')], initialdir=self.store.directory if self.store.directory.exists() else APP_ROOT)
        if path:
            try:
                self.apply_preset(load_preset(path))
            except (OSError, ValueError) as error:
                self.show_error(error)

    def drums_changed(self,pattern):
        try:
            self.live.configure_drums(pattern,self.sequence_panel.current(),float(self.bpm.get()))
            self._mark_sound_edited()
        except (ValueError,tk.TclError) as error:self.status.set(str(error))

    def _manual_drum_state(self,pattern):
        self.drum_panel.apply(pattern,notify=False,clear_history=False)
        self._mark_sound_edited()

    def drum_performance(self,together=False):
        bpm=checked_tempo(float(self.bpm.get()))
        melody=SequencePerformance(self.sequence_panel.current(),bpm,
            self.live.duet_settings if self.live.duet_settings.follow=='Sequencer' else None,self.live.prediction_plan) if together else None
        performance=DrumPerformance(self.drum_panel.current(),bpm,melody)
        return EffectPerformance(performance,self.live.effective_effects) if self.live.effective_effects.enabled else performance

    def play_drums(self,together=False):
        try:
            self.live.sync_generative();performance=self.drum_performance(together)
            if self.silent:self.start_render(('preview',None),(self.current(),performance,float(self.bpm.get())))
            else:self.live.start_drums(self.drum_panel.current(),self.sequence_panel.current() if together else None)
            self.status.set('Broken Choir + sequence start together.' if together else 'The Broken Choir is playing. MIDI remains available.')
        except (ValueError,RuntimeError,OSError,tk.TclError) as error:self.show_error(error)

    def hit_drum(self,lane):
        try:
            if self.silent:
                pattern=self.drum_panel.current();rows=[[0]*len(row) for row in pattern.tracks];rows[lane][0]=96
                performance=DrumPerformance(replace(pattern,tracks=tuple(tuple(row) for row in rows)),float(self.bpm.get()))
                self.start_render(('preview',None),(self.current(),EffectPerformance(performance,self.live.effective_effects),float(self.bpm.get())))
            else:self.live.hit_drum(lane)
        except (ValueError,RuntimeError,OSError,tk.TclError) as error:self.show_error(error)

    def export_drums(self,kind,together=False):
        try:
            self.live.sync_generative();performance=self.drum_performance(together);pattern=self.drum_panel.current();bpm=float(self.bpm.get())
            self.stop(announce=False,disconnect=True)
            path=filedialog.asksaveasfilename(parent=self.root,title='Export the Broken Choir',defaultextension='.'+kind,
                filetypes=[('Broken Choir '+kind.upper(),'*.'+kind)],initialfile='Broken-Choir'+('-Together' if together else '')+'.'+kind)
            if path:
                if kind=='wav':self.start_render(('wav',path),(self.current(),performance,bpm))
                else:
                    from .drum_midi import write_drum_midi
                    write_drum_midi(path,pattern,bpm);self.status.set('Drum MIDI saved on percussion channel 10, including meter and accents.')
        except (ValueError,RuntimeError,OSError,tk.TclError) as error:self.show_error(error)

    def sequence_changed(self, pattern):
        self.live.sequencer.configure(pattern,float(self.bpm.get()))
        self._mark_sound_edited()

    def duet_changed(self, settings):
        try:
            if settings.enabled and not self.live.duet_settings.enabled:
                self.generative_panel.apply(replace(self.generative_panel.current(),predictive=True))
            self.live.set_duet(settings)
            self.draw_keyboard()
            if not settings.enabled:self.duet_audition('Together')
            self._mark_sound_edited()
            self.status.set(('Duet follows the sequencer. Press Play Sequence; edits follow at the next loop.'
                             if settings.follow=='Sequencer' else 'Duet follows your MIDI / screen keys. Play a melody in the chosen key.')
                            if settings.enabled else 'Duet off. The partner is silent.')
        except (ValueError,tk.TclError) as error:self.show_error(error)

    def duet_audition(self,mode):
        self.duet_panel.audition.set(mode)
        self.live.set_duet_audition(mode)
        self.status.set('Listening: '+mode+'. Notes keep running; this comparison is not saved. Stop returns to Together.')

    def duet_prediction(self,enabled):
        self.generative_panel.apply(replace(self.generative_panel.current(),predictive=enabled))
        self.live.sync_generative()
        self.duet_panel.prediction.set('On' if enabled else 'Off')

    def play_duet_example(self,index):
        try:
            example=self.duet_panel.examples[index]
            if getattr(self,'_duet_example_undo',None) is None:self._duet_example_undo=self.pipeline_snapshot()
            self.apply_pipeline(example.pipeline)
            self.duet_panel.set_restore(True)
            self.duet_panel.prediction.set('On' if example.pipeline.generative.predictive else 'Off')
            self.play_sequence()
            self.status.set('Example: '+example.title+'. Compare Lead only / Partner only / Together; change controls while it loops.')
        except (ValueError,RuntimeError,OSError,tk.TclError) as error:self.show_error(error)

    def restore_duet_example(self):
        previous=getattr(self,'_duet_example_undo',None)
        if previous is None:return
        try:
            self.apply_pipeline(previous)
            self._duet_example_undo=None;self.duet_panel.set_restore(False)
            self.status.set('Your complete sound restored. Playback is stopped.')
        except (ValueError,RuntimeError,OSError,tk.TclError) as error:self.show_error(error)

    def play_sequence(self):
        try:
            self.live.sync_generative()
            pattern=self.sequence_panel.current()
            bpm=float(self.bpm.get())
            performance=SequencePerformance(pattern,bpm,
                self.live.duet_settings if self.live.duet_settings.follow=='Sequencer' else None,self.live.prediction_plan,drums=self.drum_panel.current())
            if self.live.effective_effects.enabled:
                performance=EffectPerformance(performance,self.live.effective_effects)
            if self.silent:
                self.start_render(('preview',None),(self.current(),performance,bpm))
            else:
                self.live.set_preset(self.current())
                self.live.start_sequence(pattern)
        except (ValueError,RuntimeError,OSError,tk.TclError) as error:
            self.show_error(error)

    def export_sequence(self, kind):
        try:
            pattern=self.sequence_panel.current()
            bpm=float(self.bpm.get())
            performance=SequencePerformance(pattern,bpm,
                self.live.duet_settings if self.live.duet_settings.follow=='Sequencer' else None,self.live.prediction_plan,drums=self.drum_panel.current())
            notes=performance.midi_events()
            if not notes:
                raise ValueError('Add at least one note before exporting a sequence.')
            preset=self.current()
            if self.live.effective_effects.enabled:
                performance=EffectPerformance(performance,self.live.effective_effects)
            self.stop(announce=False,disconnect=True)
            path=filedialog.asksaveasfilename(parent=self.root,title='Export one sequence cycle',
                defaultextension='.'+kind,filetypes=[('Sequence '+kind.upper(),'*.'+kind)],initialfile='MES-sequence.'+kind)
            if path:
                if kind=='wav':self.start_render(('wav',path),(preset,performance,bpm))
                else:
                    write_midi(path,notes,preset.instrument,bpm,end_beats=len(pattern.steps)*DIVISIONS[pattern.division],meter=pattern.meter)
                    self.status.set('Sequence MIDI saved: one cycle, including rests, velocity, gate and swing.')
                    if self.live.duet_settings.enabled and self.live.duet_settings.follow=='Sequencer':
                        self.status.set('Sequence MIDI saved: lead pattern only. Sequence WAV includes the Duet partner.')
        except (ValueError,RuntimeError,OSError,tk.TclError) as error:
            self.show_error(error)

    def preview_changed(self):
        self._stop_preview()
        self.live.clear_preview()
        self.live.update_arp()
        self.sequence_panel.changed()
        self.drums_changed(self.drum_panel.current())
        self.status.set('Preview updated. Click a key or Play when ready.')
        self._sync_pedal()

    def change_octave(self, event=None):
        self.root_note = keyboard_base(self.octave.get())
        self.note_text.set('Root: ' + note_name(self.root_note))
        self.preview_changed()
        self.draw_keyboard()

    def draw_keyboard(self):
        from .keyboard_guide import draw_keys,legend
        settings=self.live.duet_settings
        self._keyboard_harmony=(settings.key,settings.scale)
        feedback=getattr(self,'midi_key_feedback',None)
        active=feedback.notes(time.monotonic()) if feedback is not None else {note for channel,note in self.active_midi_notes}
        draw_keys(self.keyboard,keyboard_base(self.octave.get()),self.root_note,
                  active,settings,note_name,locked=getattr(self,'basic_mode',False))
        guide=getattr(self,'keyboard_guide_text',None)
        text=legend(settings,locked=getattr(self,'basic_mode',False))
        if guide is not None and guide.get()!=text:guide.set(text)

    def _key_allowed(self, note):
        from .keyboard_guide import scale_notes
        return not getattr(self,'basic_mode',False) or note%12 in scale_notes(self.live.duet_settings)

    def click_key(self, event):
        items = self.keyboard.find_overlapping(event.x, event.y, event.x, event.y)
        for item in reversed(items):
            for tag in self.keyboard.gettags(item):
                if tag.startswith('note:'):
                    note=int(tag.split(':')[1])
                    if not self._key_allowed(note):
                        self.status.set('Safe keys: play a bright key. Advanced opens every note.');return
                    self.root_note = note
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
        if self.live.duet_settings.behavior!='Together' and self.shape.get()=='Little coastal phrase':
            from .performance_scenes import fit_preview
            events=fit_preview(events,self.live.duet_settings)
        if getattr(self,'basic_mode',False):
            events=[event for event in events if self._key_allowed(event.note)]
            if not events:raise ValueError('Safe keys: choose a bright key to play.')
        if self.live.duet_settings.enabled:
            self.live.sync_generative()
            events = DuetPerformance(tuple(events),self.live.duet_settings,bpm,self.live.prediction_plan,self.drum_panel.current())
        elif self.live.arp_on:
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
            self.stop(announce=False, disconnect=True)
            from .performance import ListeningPerformance
            gain=self.listening_level.get()
            self.controller.submit(preset, ListeningPerformance(events,gain) if gain else events, action)
            self.status.set('Growing a sound… Stop cancels this preview.')
        except (ValueError, tk.TclError) as error:
            self.show_error(error)

    def listening_changed(self):
        try:
            self.live.set_output_gain(self.listening_level.get())
            self._mark_sound_edited()
        except (ValueError,tk.TclError) as error:self.status.set(str(error))

    def play(self):
        if getattr(self,'basic_mode',False) and not self._key_allowed(self.root_note):
            self.status.set('Safe keys: play a bright key. Advanced opens every note.');return
        if not self.silent and (self.live.arp_on or self.live.active or self.live.auto_connect_enabled.get() == 'On'):
            try:
                preset, events, bpm = self.snapshot()
                if isinstance(events, EffectPerformance):
                    events = events.source
                if isinstance(events, DuetPerformance):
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
            self.stop(announce=False, disconnect=True)
            path = filedialog.asksaveasfilename(parent=self.root, title='Export 48 kHz stereo WAV', defaultextension='.wav', filetypes=[('24-bit WAV', '*.wav')], initialfile='MES-preview.wav')
            if path:
                self.start_render(('wav', path), snapshot=snapshot)
        except (ValueError, tk.TclError) as error:
            self.show_error(error)

    def export_midi(self):
        try:
            preset, events, bpm = self.snapshot()
            self.stop(announce=False, disconnect=True)
            if isinstance(events, (ArpPerformance, EffectPerformance, DuetPerformance)):
                events = events.midi_events()
            path = filedialog.asksaveasfilename(parent=self.root, title='Export editable MIDI notes', defaultextension='.mid', filetypes=[('Standard MIDI', '*.mid')], initialfile='MES-phrase.mid')
            if path:
                write_midi(path, events, preset.instrument, bpm)
                self.status.set('MIDI exported. Notes and timing are included; the MES timbre stays in your JSON preset and WAV.')
                if self.live.duet_settings.enabled:
                    self.status.set('MIDI saved: melody guide only. Export WAV includes the melody and duet partner.')
        except (ValueError, OSError, tk.TclError) as error:
            self.show_error(error)

    def poll(self):
        if self._closing:
            return
        try:
            self._poll_once()
        except Exception:
            self.report_callback_exception(*sys.exc_info())
        finally:
            if not self._closing:
                self.root.after(50, self.poll)

    def _poll_once(self):
        if hasattr(self,'mesi_journey'):self.mesi_journey.flush()
        self._poll_keep()
        if hasattr(self,'band_panel'):
            self.band_panel.poll()
        self.moments.poll()
        self.first_song.refresh()
        changed=self.live.poll()
        feedback=getattr(self,'midi_key_feedback',None)
        expired=feedback.advance(time.monotonic()) if feedback is not None else False
        if changed or expired:
            self.draw_keyboard()
        if self.live.garden_drums_active:
            rhythm=self.live.runtime.duet.backing.rhythm
            self.drum_panel.update_status((True,rhythm.step,False),len(rhythm.pattern.tracks[0]))
        else:self.drum_panel.update_status(self.live.drums.snapshot,self.live.drums.clock.playing_steps,self.live._together)
        self.effects.update_meter(self.live._effects.gain_reduction_db)
        harmony=(self.live.duet_settings.key,self.live.duet_settings.scale)
        if getattr(self,'_keyboard_harmony',None)!=harmony:self.draw_keyboard()
        self.effects.animate(time.monotonic(), bool(self.active_midi_notes) or
            self.live.sequencer.snapshot[0] or self.live.drums.snapshot[0] or
            self.live.runtime.duet.snapshot[0] or self.live.moment_replay.snapshot[0])
        self.generative_panel.update_status(self.live.generative.snapshot())
        self.sequence_panel.update_status(self.live.sequencer.snapshot,self.live.sequencer.playing_steps)
        self.duet_panel.update_status(self.live.runtime.duet.snapshot,self.live.runtime.duet.backing.harmony_label,
                                      self.live.runtime.duet.feedback,self.live.sequencer.snapshot[0],self.live.runtime.duet.continuing,self.live.runtime.duet.activity)
        self.duet_panel.prediction.set('On' if self.live.generative_settings.predictive else 'Off')
        self._sync_pedal()
        self._update_performance_status()
        if hasattr(self,'playroom'):
            self.playroom.soundscapes.advance()
            self.playroom.refresh()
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
                    from types import SimpleNamespace
                    self.live.ensure_output()
                    self.live.moment_replay.start((SimpleNamespace(name='Sound preview',audio=result.audio),),self.live._input_serial)
                    self.status.set('Playing · ' + details + ' · Stop / Esc to silence')
                    self.finish_after = self.root.after(round(result.seconds*1000)+150, self.finished)
            except (OSError, ValueError, RuntimeError, ImportError) as error:
                self.show_error(error)

    def finished(self):
        self.finish_after = None
        self.player.stop()
        self.status.set('Preview finished. Make a change, or save this sound.')

    def _stop_preview(self, *, keep_replay=False):
        if getattr(self,'moments',None) is not None:self.moments.cancel_replay()
        if not keep_replay:self.live.moment_replay.stop()
        self.controller.stop()
        self.player.stop()
        if self.finish_after is not None:
            self.root.after_cancel(self.finish_after)
            self.finish_after = None

    def fade_stop(self):
        if getattr(self,'playroom',None) is not None:self.playroom.soundscapes.pause_travel()
        self._stop_preview(keep_replay=True)
        self.live.fade_out()
        self.status.set('Fading out. Play to continue; Esc silences immediately.')

    def stop(self, announce=True, *, disconnect=False):
        if getattr(self,'playroom',None) is not None:self.playroom.soundscapes.pause_travel()
        self._stop_preview()
        self.live.stop() if disconnect else self.live.silence()
        if getattr(self,'duet_panel',None) is not None:self.duet_panel.audition.set('Together')
        self.midi_note({'reset':True})
        self.draw_keyboard()
        self._sync_pedal()
        if announce:
            self.status.set('Stopped. Notes and latch cleared; MIDI is ready for your next keypress.'
                            if self.live.input is not None else 'Stopped. Click a key, Play, or Connect MIDI to resume.')

    def midi_parameter(self, parameter, value):
        if parameter not in self.values:
            return
        self._mark_sound_edited()
        self.loading = True
        self.values[parameter].set(value)
        self.loading = False
        self.update_controls()
        self.sound_label.set(self.base_preset.name + ' / MIDI edit')
        self._sync_pedal()

    def midi_note(self, event):
        from .midi_key_feedback import MidiKeyFeedback,follow_base
        if not hasattr(self,'midi_key_feedback'):
            self.midi_key_feedback=MidiKeyFeedback(self.active_midi_notes)
        self.midi_key_feedback.receive(event,time.monotonic())
        if event.get('on'):
            base=follow_base(event['note'],keyboard_base(self.octave.get()))
            self.octave.set(next(label for label,value in KEYBOARD_OCTAVES.items() if value==base))

    def show_error(self, error):
        self.status.set('Could not complete that action: ' + str(error))
        messagebox.showerror('MES · action needs attention', str(error), parent=self.root)

    def _log_error(self, exc_type, error, tb):
        try:
            folder = self.store.directory / 'diagnostics'
            folder.mkdir(parents=True, exist_ok=True)
            log = folder / 'mes-errors.log'
            # Bound diagnostics; do not serialize performances or audio.
            mode = 'w' if log.exists() and log.stat().st_size > 262144 else 'a'
            with log.open(mode, encoding='utf-8') as stream:
                stream.write(''.join(traceback.format_exception(exc_type, error, tb)))
        except Exception:
            pass  # An unwritable log must never block recovery or Close.

    def report_callback_exception(self, exc_type, error, tb):
        signature = (exc_type.__name__, str(error))
        if signature != self._last_callback_error:
            self._log_error(exc_type, error, tb)
            self._last_callback_error = signature
        for action in (self._stop_preview, self.live.stop):
            try:
                action()
            except Exception:
                self._log_error(*sys.exc_info())
        self.midi_note({'reset':True})
        self.status.set('A UI error stopped playback. Try Play to reconnect, or close MES. Details: user_presets/diagnostics/mes-errors.log')

    def close(self):
        if self._closing:
            return
        self._closing = True
        if getattr(self,'moments',None) is not None:self.moments.close()
        # No drawing or editable-value parsing belongs on the shutdown path.
        # Attempt every cleanup even if an earlier component raises an error.
        try:
            memory=getattr(self.live,'memory',None)
            if memory is not None and memory.index:
                try:memory.save()
                except Exception:self._log_error(*sys.exc_info())
            for action in (self._stop_preview, self.live.stop,
                           self.live.generative.close, self.controller.close):
                try:
                    action()
                except Exception:
                    self._log_error(*sys.exc_info())
        finally:
            self._finish_close()

    def _finish_close(self):
        # Leave Tk alive on its owning thread until an accepted save finishes.
        # Poll rather than blocking the UI on filesystem work. Joining the idle
        # worker before destroying Tk also prevents late worker garbage
        # collection from finalizing thread-affine Tk objects during shutdown.
        future=self.take_writer.future
        moment_future=self.moments.future if getattr(self,'moments',None) is not None else None
        if any(f is not None and not f.done() for f in (future,moment_future)):
            self.keep_status.set('Finishing your moment or song save before closing...')
            self.root.withdraw()
            self.root.after(50,self._finish_close)
            return
        self.take_writer.close(wait=True)
        if getattr(self,'moments',None) is not None:self.moments.close(wait=True)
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
