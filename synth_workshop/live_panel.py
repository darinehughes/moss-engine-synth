"""MIDI/audio sessions, remembered auto-connection, and their Tk controls.

Construction never accesses native devices. The GUI schedules auto_start when
enabled; silent mode and a prior Stop suppress it. Native callbacks never call Tk.
"""
from .jam_styles import GROWING_BEHAVIORS
from collections import Counter
from dataclasses import replace
from .duet import DuetSettings
import numpy as np
from .sequencer import Sequencer,SequencePattern,checked_tempo
from .engine import PEAK_CEILING
import json
from pathlib import Path
from queue import Empty, Queue
import tkinter as tk
import threading
import math
import time
from .lore_ui import panel_heading
from tkinter import ttk, filedialog
from .midi_runtime import MidiRuntime, ArpSettings
from .presets import atomic_write
from . import windows_io, wasapi_io
from .effects import FXSettings, StereoEffects
from .drums import DrumMachine,DrumPattern
from .generative import GenerativeController, GenerativeSettings
from .listening_output import ListeningOutput,checked_gain
from .stop_fade import StopFade

PARAMETERS = {'Attack': 'attack_ms', 'Decay': 'decay', 'Brightness': 'brightness',
              'Mallet body': 'mallet', 'Room': 'room', 'Output': 'output_db'}
BUFFER_PROFILES = {'Stable (85 ms)': (1024, 4), 'Responsive (32 ms)': (512, 3),
                   'Extra buffer (171 ms)': (2048, 4)}
WASAPI_BACKEND = 'WASAPI (shared)'
WINMM_BACKEND = 'WinMM (compatibility)'
AUDIO_BACKENDS = (WASAPI_BACKEND, WINMM_BACKEND)


class LivePanel:
    def __init__(self, root, preset, bpm_variable, mapping_path, *, silent=False,
                 on_parameter=None, on_note=None, on_status=None, before_start=None):
        self.root, self.silent = root, silent
        self.bpm = bpm_variable
        self.mapping_path = Path(mapping_path)
        self.device_path = self.mapping_path.with_name('devices.json')
        self.generative = GenerativeController()
        self.generative_settings = GenerativeSettings()
        self._prediction_plan = None
        from .moment_replay import MomentReplay
        self.moment_replay = MomentReplay()
        self._input_serial = 0
        self._midi_hold_blocked = False
        self.runtime = MidiRuntime(preset, on_note=self._observe_input, on_advance=self.generative.advance,
                                   on_control=self._midi_hold_control)
        self.sequencer = Sequencer(preset)
        self.drums=DrumMachine();self._rhythm_start=None;self._together=False;self._rhythm_bpm=96.
        from .keep_that import RollingCapture, CapturedVoice
        self.capture = RollingCapture()
        owners = ((self.runtime, 'synth'), (self.sequencer, 'synth'),
                  (self.runtime.duet, 'synth'), (self.runtime.duet.backing, 'bass'))
        self._captured_voices = []
        for group, (owner, attribute) in enumerate(owners):
            voice = CapturedVoice(getattr(owner, attribute), self.capture, group)
            setattr(owner, attribute, voice)
            self._captured_voices.append(voice)
        self.runtime.duet.backing.synth = self.runtime.duet.synth
        self.drums.bank.capture = self.capture
        self.runtime.duet.backing.rhythm.bank.capture = self.capture
        self.on_drums_state = lambda pattern: None
        self.duet_settings = DuetSettings()
        self.on_duet_state = lambda settings: None
        self.preset = preset
        from .band_mix import BandMix, BandSettings
        from .player_memory import PlayerMemory
        self.band = BandSettings()
        self.mix = self.capture.mix = BandMix()
        self.drums.bank.band_mix=self.runtime.duet.backing.rhythm.bank.band_mix=self.mix
        self.memory = PlayerMemory(self)
        self._queued_scene = self._applied_scene = None
        self._effects = StereoEffects()
        self._effects.band_mix = self.mix
        self._effects_settings = FXSettings()
        self._effective_fx = self._effects_settings
        self._effects_pending = None
        self._effects_reset = False
        self._listening_output=ListeningOutput()
        self._stop_fade=StopFade();self._stop_fade_request=None
        self._output_gain_pending=None
        self._hold_pending = None
        self._hold_level_pending = None
        self.held_space_level = .5
        self._effects_lock = threading.Lock()
        self.on_parameter = on_parameter or (lambda parameter, value: None)
        self.on_note = on_note or (lambda event: None)
        self.on_status = on_status or (lambda text: None)
        self.before_start = before_start or (lambda: None)
        self.input = None
        self.output = None
        self.errors = Queue(maxsize=8)
        self.generation = 0
        self.preview_timers = []
        self.preview_counts = Counter()
        self.inputs = {}
        self.outputs = {'Windows default output': None}
        self._input_names, self._output_names = {}, {'Windows default output': 'Windows default output'}
        self._preferred_input, self._preferred_output = None, 'Windows default output'
        self._auto_suppressed = False
        self._auto_timer = None
        self._auto_epoch = 0
        self._cleanup_failed = False
        self._outputs_loaded = False
        self._session_info = {}
        self._last_diagnostics = {}
        self._next_diagnostics = 0.0
        self.input_name = tk.StringVar(root, 'Click Refresh to find MIDI inputs')
        self.output_name = tk.StringVar(root, 'Windows default output')
        self.audio_backend = tk.StringVar(root, WASAPI_BACKEND)
        self.buffer_profile = tk.StringVar(root, 'Stable (85 ms)')
        self.auto_connect_enabled = tk.StringVar(root, 'On')
        self.stream_status = tk.StringVar(root, 'WASAPI shared uses the Windows audio engine buffer. Device latency is additional.')
        self.channel = tk.StringVar(root, 'All')
        self.midi_status = tk.StringVar(root, 'Preparing MIDI. Auto connect uses your remembered device or the first available input.')
        self.learn_parameter = tk.StringVar(root, 'Brightness')
        self.learn_status = tk.StringVar(root, 'Choose a control, click Learn, then move a MIDI knob.')
        self.hold_pedal_status = tk.StringVar(root, 'No Lantern pedal assigned. Use an assignable button or pedal; ordinary sustain stays sustain.')
        self._hold_learn_feedback = 'Press and release an assignable button or pedal. This first press only learns; sustain stays sustain.'
        self.arp_enabled = tk.StringVar(root, 'Off')
        self._arp_was_enabled = False
        self.division = tk.StringVar(root, '1/8')
        self.direction = tk.StringVar(root, 'Up')
        self.octaves = tk.StringVar(root, '1')
        self.latch = tk.StringVar(root, 'Off')
        self.arp_gate = .65
        self.connect_button = None
        self.buffer_combo = None
        self._load_mappings()
        self._load_device_preferences()
        self.outputs = {'Windows default output': self._default_output_id()}

    @property
    def active(self):
        return self.output is not None

    @property
    def arp_on(self):
        return self.arp_enabled.get() == 'On'

    def build_midi(self, parent, row=2):
        frame = ttk.Frame(parent, padding=14, style='Card.TFrame')
        frame.grid(row=row, column=0, sticky='ew', pady=(12, 0))
        frame.columnconfigure(1, weight=1)
        frame.columnconfigure(3, weight=1)
        panel_heading(frame, 'MIDI').grid(row=0, column=0, columnspan=5, sticky='w', pady=(0, 8))
        ttk.Label(frame, text='MIDI in', style='Card.TLabel').grid(row=1, column=0, sticky='w', padx=(0, 8))
        self.input_combo = ttk.Combobox(frame, textvariable=self.input_name, state='readonly', width=25)
        self.input_combo.grid(row=1, column=1, sticky='ew', padx=(0, 10))
        ttk.Label(frame, text='Sound out', style='Card.TLabel').grid(row=1, column=2, padx=(0, 8))
        self.output_combo = ttk.Combobox(frame, textvariable=self.output_name, values=tuple(self.outputs), state='readonly', width=25)
        self.output_combo.grid(row=1, column=3, sticky='ew', padx=(0, 10))
        self.input_combo.bind('<<ComboboxSelected>>', lambda e: self.device_changed())
        self.output_combo.bind('<<ComboboxSelected>>', lambda e: self.device_changed())
        ttk.Button(frame, text='Refresh', command=self.refresh_devices).grid(row=1, column=4)
        actions = ttk.Frame(frame, style='Card.TFrame')
        actions.grid(row=2, column=0, columnspan=5, sticky='ew', pady=(8, 6))
        self.connect_button = ttk.Button(actions, text='Connect MIDI', command=self.toggle_midi)
        self.connect_button.pack(side='left', padx=(0, 10))
        ttk.Label(actions, text='Channel', style='Card.TLabel').pack(side='left', padx=(0, 6))
        channel = ttk.Combobox(actions, textvariable=self.channel, values=('All',)+tuple(str(i) for i in range(1, 17)), state='readonly', width=5)
        channel.pack(side='left', padx=(0, 12))
        channel.bind('<<ComboboxSelected>>', lambda e: self.change_channel())
        ttk.Label(actions, textvariable=self.midi_status, style='CardMuted.TLabel', wraplength=640).pack(side='left')
        stream = ttk.Frame(frame, style='Card.TFrame')
        stream.grid(row=3, column=0, columnspan=5, sticky='ew', pady=(0, 6))
        ttk.Label(stream, text='Audio engine', style='Card.TLabel').pack(side='left', padx=(0, 6))
        backend = ttk.Combobox(stream, textvariable=self.audio_backend, values=AUDIO_BACKENDS, state='readonly', width=23)
        backend.pack(side='left', padx=(0, 12))
        backend.bind('<<ComboboxSelected>>', lambda e: self.backend_changed())
        ttk.Label(stream, text='Audio buffer', style='Card.TLabel').pack(side='left', padx=(0, 6))
        self.buffer_combo = ttk.Combobox(stream, textvariable=self.buffer_profile, values=tuple(BUFFER_PROFILES), state='readonly', width=20)
        self.buffer_combo.pack(side='left', padx=(0, 12))
        self.buffer_combo.bind('<<ComboboxSelected>>', lambda e: self.buffer_changed())
        ttk.Label(stream, text='Auto connect', style='Card.TLabel').pack(side='left', padx=(0, 6))
        auto = ttk.Combobox(stream, textvariable=self.auto_connect_enabled, values=('On', 'Off'), state='readonly', width=5)
        auto.pack(side='left', padx=(0, 12))
        auto.bind('<<ComboboxSelected>>', lambda e: self.auto_connect_changed())
        ttk.Button(frame, text='Save audio report...', command=self.save_audio_report).grid(row=7,column=0,columnspan=5,sticky='w',pady=(8,0))
        ttk.Label(frame, textvariable=self.stream_status, style='Hint.TLabel', wraplength=820).grid(row=4, column=0, columnspan=5, sticky='w', pady=(0, 8))
        learn = ttk.Frame(frame, style='Card.TFrame')
        learn.grid(row=5, column=0, columnspan=5, sticky='ew')
        ttk.Label(learn, text='MIDI LEARN', style='CardHeading.TLabel').pack(side='left', padx=(0, 10))
        ttk.Combobox(learn, textvariable=self.learn_parameter, values=tuple(PARAMETERS), state='readonly', width=12).pack(side='left', padx=(0, 8))
        ttk.Button(learn, text='Learn', command=self.begin_learn).pack(side='left', padx=(0, 6))
        ttk.Button(learn, text='Cancel learn', command=self.cancel_learn).pack(side='left', padx=(0, 6))
        ttk.Button(learn, text='Clear mapping', command=self.clear_mapping).pack(side='left')
        ttk.Label(frame, textvariable=self.learn_status, style='Hint.TLabel', wraplength=820).grid(row=6, column=0, columnspan=5, sticky='w', pady=(6, 0))
        self._update_backend_controls()

    def build_arp(self, parent, row=1):
        frame = ttk.Frame(parent, padding=14, style='Card.TFrame')
        frame.grid(row=row, column=0, sticky='ew', pady=(12, 0));frame.columnconfigure(0,weight=1)
        panel_heading(frame,'Arp').grid(row=0,column=0,sticky='ew')
        strip=ttk.Frame(frame,style='Card.TFrame');strip.grid(row=1,column=0,sticky='w')
        specs = (('', self.arp_enabled, ('Off', 'On'), 5),
                 ('Step', self.division, ('1/4', '1/8', '1/16'), 5),
                 ('Direction', self.direction, ('Up', 'Down', 'Up & down', 'As played'), 11),
                 ('Octaves', self.octaves, ('1', '2', '3'), 3),
                 ('Latch', self.latch, ('Off', 'On'), 5))
        for label, variable, values, width in specs:
            if label:
                ttk.Label(strip, text=label, style='Card.TLabel').pack(side='left', padx=(8, 4))
            combo = ttk.Combobox(strip, textvariable=variable, values=values, state='readonly', width=width)
            combo.pack(side='left')
            combo.bind('<<ComboboxSelected>>', lambda e: self.update_arp())

    def settings(self):
        return ArpSettings(enabled=self.arp_on, bpm=float(self.bpm.get()), division=self.division.get(),
                           direction=self.direction.get(), octaves=int(self.octaves.get()),
                           gate=self.arp_gate, latch=self.latch.get() == 'On')

    def update_arp(self):
        try:
            settings = self.settings()
            if settings.enabled and self.duet_settings.enabled:
                self.set_duet(replace(self.duet_settings, enabled=False))
            self.runtime.set_arp(settings)
            self._configure_generative()
            rearm = settings.enabled and not self._arp_was_enabled
            self._arp_was_enabled = settings.enabled
            if settings.enabled:
                self.schedule_auto_connect(resume=rearm)
            text = 'Arp uses held MIDI notes or Play selection; BPM above sets tempo.' if self.arp_on else 'Arpeggiator off. Held MIDI notes play together.'
            self.on_status(text)
        except (ValueError, tk.TclError) as error:
            self.on_status(str(error))

    def change_channel(self):
        self.runtime.set_channel(None if self.channel.get() == 'All' else int(self.channel.get())-1)
        self.midi_status.set('Channel filter updated. Press your notes again.')

    def device_changed(self):
        if self.active or self.input is not None:
            if not self.stop(suppress_auto=False):
                return
        self._save_device_preferences()
        self.midi_status.set('Device selected. Auto connect will resume; with Auto Off, click Connect MIDI.')
        self.schedule_auto_connect()

    def _default_output_id(self):
        return None if self.audio_backend.get() == WASAPI_BACKEND else -1

    def _update_backend_controls(self):
        shared = self.audio_backend.get() == WASAPI_BACKEND
        if self.buffer_combo is not None:
            self.buffer_combo.configure(state='disabled' if shared else 'readonly')
        if shared:
            self.stream_status.set('WASAPI shared chooses its native buffer when opened; device latency is additional.')
        else:
            frames, buffers = BUFFER_PROFILES[self.buffer_profile.get()]
            self.stream_status.set(f'WinMM queues {frames*buffers/48:g} ms of audio; device latency is additional.')

    def backend_changed(self):
        self._preferred_output = self._output_names.get(self.output_name.get(), self._preferred_output)
        if not self.stop(suppress_auto=False):
            self.audio_backend.set(self._session_info.get('audio_backend', WASAPI_BACKEND))
            self._update_backend_controls()
            return
        self._outputs_loaded = False
        self.outputs = {'Windows default output': self._default_output_id()}
        self._output_names = {'Windows default output': 'Windows default output'}
        self.output_name.set('Windows default output')
        self._update_backend_controls()
        if not self.silent:
            self.refresh_devices()
        self._save_device_preferences(preserve_output=True)
        self.schedule_auto_connect()
        self.on_status('Audio engine changed. Auto connect will resume; with Auto Off, click Connect MIDI.')

    def buffer_changed(self):
        if self.audio_backend.get() == WASAPI_BACKEND:
            self._update_backend_controls()
            return
        if not self.stop(suppress_auto=False):
            return
        self._save_device_preferences()
        frames, buffers = BUFFER_PROFILES[self.buffer_profile.get()]
        self.stream_status.set(f'{frames*buffers/48:g} ms audio queue plus device latency. Auto connect resumes when enabled.')
        self.schedule_auto_connect()

    def _cancel_auto_connect(self):
        self._auto_epoch += 1
        if self._auto_timer is not None:
            self.root.after_cancel(self._auto_timer)
            self._auto_timer = None

    def schedule_auto_connect(self, delay_ms=300, *, resume=False):
        if resume:
            self._auto_suppressed = False
        self._cancel_auto_connect()
        if self.silent or self._cleanup_failed or self._auto_suppressed or self.auto_connect_enabled.get() != 'On' or self.input is not None:
            return
        epoch = self._auto_epoch
        def attempt():
            if epoch != self._auto_epoch:
                return
            self._auto_timer = None
            self.auto_start()
        self._auto_timer = self.root.after(delay_ms, attempt)

    def auto_connect_changed(self):
        self._save_device_preferences()
        self._cancel_auto_connect()
        if self.auto_connect_enabled.get() == 'On':
            self._auto_suppressed = False
            self.auto_start()

    def auto_start(self):
        self._cancel_auto_connect()
        if self.silent or self._cleanup_failed or self._auto_suppressed or self.auto_connect_enabled.get() != 'On' or self.input is not None:
            return
        # A preview can already own the audio stream. Attach MIDI to that stream
        # instead of mistaking audio activity for a complete MIDI connection.
        refreshed = self.refresh_devices(midi_only=self.active)
        if refreshed and self.input_name.get() in self.inputs:
            self.toggle_midi(automatic=True)
        else:
            if refreshed:
                self.midi_status.set('Waiting for a MIDI input. Auto connect checks again every 3 seconds.')
            self.schedule_auto_connect(3000)

    def refresh_devices(self, *, midi_only=False):
        if self.silent:
            self.on_status('Silent mode does not enumerate or open MIDI/audio devices.')
            return
        if self.active and not midi_only:
            self.on_status('Stop before refreshing device choices.')
            return
        try:
            midi = windows_io.list_midi_inputs()
            self.inputs = {f'{device.id + 1}: {device.name}': device.id for device in midi}
            self._input_names = {f'{device.id + 1}: {device.name}': device.name for device in midi}
            self.input_combo.configure(values=tuple(self.inputs))
            if self.input_name.get() not in self.inputs:
                preferred = next((label for label, name in self._input_names.items() if name == self._preferred_input), None)
                self.input_name.set(preferred or next(iter(self.inputs), 'No MIDI input found'))
            if midi_only:
                return True
            shared = self.audio_backend.get() == WASAPI_BACKEND
            audio = (wasapi_io if shared else windows_io).list_audio_outputs()
            self.outputs = {'Windows default output': self._default_output_id()}
            self._output_names = {'Windows default output': 'Windows default output'}
            endpoints = [device for device in audio if device.id is not None] if shared else [device for device in audio if device.id >= 0]
            for index, device in enumerate(endpoints, 1):
                label = f'{index if shared else device.id+1}: {device.name}'
                self.outputs[label] = device.id
                self._output_names[label] = device.name
            self.output_combo.configure(values=tuple(self.outputs))
            if self.output_name.get() not in self.outputs:
                self.output_name.set('Windows default output')
            if self.output_name.get() == 'Windows default output' and self._preferred_output != 'Windows default output':
                preferred = next((label for label, name in self._output_names.items() if name == self._preferred_output), None)
                if preferred:
                    self.output_name.set(preferred)
            self.midi_status.set(f'{len(self.inputs)} MIDI input(s). Nothing is connected yet.')
            self._outputs_loaded = True
            return True
        except (OSError, RuntimeError, ValueError) as error:
            hint = ' Select WinMM (compatibility) and Stable (85 ms) if WASAPI is unavailable.' if self.audio_backend.get() == WASAPI_BACKEND else ''
            self.on_status(f'Device refresh failed: {error}.{hint}')
            return False

    def _native_error(self, generation, message):
        try:
            self.errors.put_nowait((generation, str(message)))
        except Exception:
            pass

    def ensure_output(self):
        if self.silent:
            raise RuntimeError('Silent mode cannot open MIDI/audio devices. Use offline arp previews and exports.')
        if self._cleanup_failed:
            raise RuntimeError('The previous device session is still closing. Press Stop again before reconnecting.')
        with self._effects_lock:self._stop_fade_request='resume'
        if self.output is not None:
            return
        # An early mouse preview must resolve the remembered sound output before
        # opening anything; otherwise it would silently use and save the default.
        if not self._outputs_loaded and not self.refresh_devices():
            raise RuntimeError('Device choices could not be refreshed. Check the selected audio engine and try again.')
        self.before_start()
        self.runtime.set_preset(self.preset)
        self.runtime.set_arp(self.settings())
        self._arp_was_enabled = self.arp_on
        self.generation += 1
        generation = self.generation
        shared = self.audio_backend.get() == WASAPI_BACKEND
        self._session_info = {'input': self.input_name.get(), 'output': self.output_name.get(),
                              'audio_backend': self.audio_backend.get(), 'sample_rate': 48000, 'channels': 2}
        self._last_diagnostics = {}
        options = {'device_id': self.outputs.get(self.output_name.get(), self._default_output_id()),
                   'on_error': lambda message: self._native_error(generation, message)}
        if not shared:
            block_frames, buffers = BUFFER_PROFILES[self.buffer_profile.get()]
            options.update(block_frames=block_frames, buffers=buffers)
            self._session_info.update(buffer_profile=self.buffer_profile.get(), block_frames=block_frames,
                                      buffers=buffers, pcm_bits=16, sample_format='int16')
        output = None
        try:
            output = (wasapi_io if shared else windows_io).StreamingOutput(self._render_audio, **options)
            output.start()
        except Exception as error:
            if output is not None:
                output.close()
            if shared:
                raise RuntimeError(f'WASAPI shared audio is unavailable: {error}. Select WinMM (compatibility) with Stable (85 ms) to use the compatibility output.') from error
            raise
        self.output = output
        self._capture_diagnostics()
        self._next_diagnostics = 0
        self._update_diagnostics()

    def toggle_midi(self, *, automatic=False):
        if self.input is not None:
            self.stop()
            return
        if self.input_name.get() not in self.inputs:
            self.on_status('Click Refresh and choose a MIDI input first.')
            return
        self._cancel_auto_connect()
        had_output = self.active
        try:
            self.ensure_output()
            self.change_channel()
            generation = self.generation
            midi = windows_io.MidiInput(self.inputs[self.input_name.get()], self.runtime.submit_message,
                                        on_error=lambda message: self._native_error(generation, message))
            self.input = midi
            midi.start()
            self._auto_suppressed = False
            self._session_info['input'] = self.input_name.get()
            self._save_device_preferences()
            self.connect_button.configure(text='Disconnect MIDI')
            self.midi_status.set('Connected. Stop clears notes and latch; your next keypress still plays.')
            self.on_status('MIDI ready. Notes, pitch wheel (+/-2 semitones), sustain (CC64), and learned controls are active.')
        except (OSError, RuntimeError, ValueError) as error:
            if had_output and self.input is not None:
                try:
                    self.input.close()
                    self.input = None
                except (OSError, RuntimeError) as cleanup_error:
                    self.stop()
                    self.on_status(f'MIDI cleanup needs attention: {cleanup_error}')
                    return
            elif not had_output:
                self.stop(suppress_auto=not automatic)
            self.on_status(f'Could not connect MIDI: {error}')
            if automatic:
                self.schedule_auto_connect(3000)

    def start_sequence(self, pattern):
        if self._together:
            drums = self._rhythm_start[1] if self._rhythm_start is not None else self.drums.pattern
            self.start_drums(drums, pattern)
            self.on_status('Sequence and Broken Choir restarted together on the downbeat.')
            return
        self.before_start()
        self.clear_preview()
        self.ensure_output()
        self.sequencer.play(pattern, float(self.bpm.get()))
        self.schedule_auto_connect(resume=True)
        if self.duet_settings.enabled:
            self.on_status('Sequence + Duet playing. Open Duet to compare the lead and partner.' if self.duet_settings.follow=='Sequencer'
                           else 'Sequence playing. Duet follows MIDI / screen keys; select Follow: Sequencer to accompany this pattern.')
        else:self.on_status('Sequence playing. MIDI and the arpeggiator can play alongside it; Stop clears all notes.')

    def start_drums(self,pattern,melody=None):
        if not isinstance(pattern,DrumPattern) or (melody is not None and not isinstance(melody,SequencePattern)):raise ValueError('Invalid rhythm start.')
        bpm=checked_tempo(float(self.bpm.get()))
        if pattern.grow:
            pattern=replace(pattern,grow=False)
            self.on_drums_state(pattern)
        self.runtime.set_garden_pattern(pattern)
        self.before_start()
        self.clear_preview();self.ensure_output()
        with self._effects_lock:
            self._together=melody is not None;self._rhythm_bpm=bpm
            self._rhythm_start=(melody,pattern,bpm)
        self.schedule_auto_connect(resume=True)

    def configure_drums(self,pattern,melody,bpm):
        self.drums.configure(pattern,bpm)
        self.runtime.set_garden_pattern(pattern)
        with self._effects_lock:
            if pattern.grow:
                # Growing and manually looped versions never run together.
                # Leave any melody playing when handing rhythm back to growth.
                self._rhythm_start=None;self._together=False;self.drums.stop()
            if self._rhythm_start is not None:
                self._rhythm_start=(melody if self._together else None,pattern,bpm);self._rhythm_bpm=bpm
            elif self._together and bpm!=self._rhythm_bpm:
                self._rhythm_start=(melody,pattern,bpm);self._rhythm_bpm=bpm

    @property
    def garden_drums_active(self):
        duet=self.runtime.duet
        return (duet.settings.enabled and duet.settings.mode=='Chords & bass'
                and duet.settings.behavior in GROWING_BEHAVIORS and duet.backing.rhythm.pattern.grow
                and duet.snapshot[0])

    def hit_drum(self,lane):
        self.ensure_output();self.drums.hit(lane);self.schedule_auto_connect(resume=True)

    def _stop_rhythm(self):
        with self._effects_lock:
            self._rhythm_start=None;self._together=False
            self.sequencer.stop();self.drums.stop()

    def start_arp(self, notes):
        self.clear_preview()
        self.ensure_output()
        self.runtime.set_arp(self.settings())
        self.runtime.set_preview_notes(list(notes))
        self.schedule_auto_connect(resume=True)
        self.on_status('Arpeggiator playing. Stop / Esc clears notes and latch.')

    def play_preview(self, events):
        self.clear_preview()
        self.ensure_output()
        self.schedule_auto_connect(resume=True)
        generation = self.generation
        def update(note, delta, velocity):
            if generation != self.generation:
                return
            self.preview_counts[note] = max(0, self.preview_counts[note]+delta)
            self.runtime.set_preview_notes([pitch for pitch, count in self.preview_counts.items() if count], velocity)
        for event in events:
            self.preview_timers.append(self.root.after(round(event.start*1000), lambda e=event: update(e.note, 1, e.velocity)))
            self.preview_timers.append(self.root.after(round((event.start+event.duration)*1000), lambda e=event: update(e.note, -1, e.velocity)))
        self.on_status('Playing through the live engine. MIDI remains connected; Stop / Esc silences everything.')

    def clear_preview(self):
        for timer in self.preview_timers:
            self.root.after_cancel(timer)
        self.preview_timers.clear()
        self.preview_counts.clear()
        self.runtime.clear_preview_notes()

    def set_preset(self, preset, reset_notes=False):
        self.preset = preset
        if reset_notes:
            self.clear_preview()
            self.runtime.panic()
            self._stop_rhythm()
            with self._effects_lock:
                self._effects_reset = True
        self.runtime.set_preset(preset)

    def set_effects(self, settings, *, preserve_adaptive=False):
        target = settings
        if preserve_adaptive:
            # Continuous performance gestures must publish the learned response
            # with their new base, not erase it on every UI tick. Configure on
            # Tk's thread before publishing one final audio-thread target.
            self._configure_generative(base_fx=settings)
            snapshot = self.generative.snapshot()
            if (snapshot.settings == self.generative_settings and snapshot.base_fx == settings
                    and (self.generative_settings.adaptive or self.generative_settings.predictive_fx)):
                target = snapshot.effective_fx
        with self._effects_lock:
            self._effects_settings = settings
            self._effective_fx = target
            self._effects_pending = target
            if not settings.enabled:
                self._effects_reset = True
        if not preserve_adaptive:self._configure_generative()

    def _configure_generative(self, *, base_fx=None):
        # The editable tempo box may be temporarily blank while typing. FX
        # controls and recovery must still work; use the last accepted tempo.
        try:
            bpm = float(self.bpm.get())
            if not math.isfinite(bpm) or not 60 <= bpm <= 160:
                raise ValueError('Tempo is outside the supported range.')
        except (ValueError, tk.TclError):
            bpm = self.runtime.arp.bpm
        self.generative.configure(self.generative_settings, base_fx=self._effects_settings if base_fx is None else base_fx,
                                  bpm=bpm, division=self.division.get())

    @property
    def held_space_status(self):
        # Immutable snapshot only; Tk never reads or copies audio buffers.
        return self._effects.held_space_status

    def capture_space(self):
        """Queue a live gesture without opening devices or starting playback."""
        with self._effects_lock:
            if (self.output is None or self._effects_reset or not self._effects_settings.enabled
                    or not self.held_space_status.ready):
                return False
            self._hold_pending = 'capture'
        return True

    def release_space(self):
        with self._effects_lock:self._hold_pending = 'release'

    def set_held_space_level(self, value):
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError('Held space level must be between 0 and 100 percent.')
        with self._effects_lock:
            self.held_space_level = float(value)
            self._hold_level_pending = float(value)

    def _midi_hold_control(self, target, action):
        """Runtime render-owner hook: no UI, file, device or model operations."""
        if target != 'hold_space':return
        if action == 'reset':self._effects.reset_space()
        elif action == 'release':self._effects.release_space()
        elif (action == 'capture' and not self._midi_hold_blocked and self.output is not None
              and self._effects.settings.enabled):
            self._effects.capture_space()

    def set_duet(self, settings):
        if not isinstance(settings, DuetSettings):
            raise ValueError('Expected duet settings.')
        if settings.enabled:
            self.arp_enabled.set('Off')
            self._arp_was_enabled = False
            self.runtime.set_arp(self.settings())
        self.duet_settings = settings
        self.runtime.set_duet(settings)
        self.on_duet_state(settings)

    def set_duet_audition(self,mode):
        self.runtime.set_audition(mode)
        # Remove the previous mix's effect tails when isolating a part.
        with self._effects_lock:self._effects_reset=True

    def set_generative(self, settings):
        if not isinstance(settings, GenerativeSettings):
            raise ValueError('Expected validated generative settings.')
        self.generative_settings = settings
        if not settings.predictive:
            self.runtime.set_prediction(None)
            self._prediction_plan = None
        if not (settings.adaptive or settings.predictive_fx):
            with self._effects_lock:
                self._effective_fx = self._effects_settings
                self._effects_pending = self._effects_settings
        self._configure_generative()

    def sync_generative(self):
        """Consume a worker snapshot on Tk's thread; never train on audio's thread."""
        snapshot = (self.generative.snapshot() if self.generative_settings.adaptive or self.generative_settings.predictive or self.generative_settings.predictive_fx
                    else self.generative.process_pending())
        if snapshot.settings != self.generative_settings or snapshot.base_fx != self._effects_settings:
            return snapshot
        plan = snapshot.plan if self.generative_settings.predictive else None
        if plan != self._prediction_plan:
            self.runtime.set_prediction(plan)
            self._prediction_plan = plan
        target = snapshot.effective_fx if (self.generative_settings.adaptive or self.generative_settings.predictive_fx) else self._effects_settings
        if self.duet_settings.behavior in GROWING_BEHAVIORS and self.runtime.duet.snapshot[0]:
            from .band_exploration import explore
            target=explore(target,self._effects_settings,self.generative_settings,self.runtime.duet.backing.rhythm.motion)
        if target != self._effective_fx:
            with self._effects_lock:
                self._effective_fx = target
                self._effects_pending = target
        return snapshot

    def forget_learning(self):
        if self.memory.index:self.memory.reset()
        else:self.generative.forget()
        self.runtime.set_prediction(None)
        self._prediction_plan = None
        self.sync_generative()

    @property
    def effective_effects(self):
        return self._effective_fx

    @property
    def prediction_plan(self):
        return self._prediction_plan

    def _observe_input(self, note, velocity, frame):
        self._stop_fade.resume()
        self._input_serial += 1
        self.memory.observe(note,velocity,frame)
        self.generative.observe(note, velocity, frame)

    def set_band(self, band):
        from .band_mix import BandSettings
        if not isinstance(band,BandSettings):raise ValueError('Expected band settings.')
        if self.band.follow_tempo != band.follow_tempo:
            if not self.runtime.follow_tempo(band.follow_tempo):raise RuntimeError('MIDI is busy. Try the tempo switch again.')
        self.band=band
        self.mix.target=band.levels

    def queue_scene(self,scene):
        def eligible(d):
            return (d.enabled and d.follow=='My playing' and d.mode=='Chords & bass'
                    and d.behavior in GROWING_BEHAVIORS and d.density>0)
        if (not self.output or not self.runtime.duet.snapshot[0] or not eligible(self.duet_settings)
                or self.sequencer.snapshot[0] or self.drums.snapshot[0] or self._stop_fade.stopping):
            return False
        with self._effects_lock:self._queued_scene=scene
        return True

    def cancel_scene(self):
        with self._effects_lock:self._queued_scene=None

    def changed_scene(self):
        with self._effects_lock:
            scene,self._applied_scene=self._applied_scene,None
        return scene

    def _enter_scene(self,scene):
        # Audio owner only. Keep held lead voices, bend, sustain and the delay network.
        # Duet.configure releases the old chord and starts the next phrase.
        p=scene.pipeline
        r=self.runtime
        r.preset=p.instrument
        r.synth.set_preset(p.instrument)
        if p.arp.enabled:
            r.synth.all_notes_off()
            r._reset_arp()
        r.arp=p.arp
        if not r.pulse.enabled or not r.pulse.locked:r.pulse.reset(p.arp.bpm)
        b=r.duet.backing
        tails=list(b.rhythm.bank.voices)
        r.duet.configure(p.duet)
        r._prune_scale_input(legato=True)
        if p.duet.enabled and p.duet.mode=='Chords & bass':b.rhythm.bank.voices=tails
        b.rhythm.configure(p.drums)
        if b._next is not None and p.duet.behavior in GROWING_BEHAVIORS:
            b._next=b._started=r.duet._clock
            b._index=0
        self._effects.set_settings(p.effects)
        self._listening_output.set_gain(p.output_gain_db)

    def _render_audio(self,frames):
        scene=self._queued_scene
        if scene is not None:
            backing=self.runtime.duet.backing
            target=backing.next_bar_frame()
            offset=None if target is None else max(0,target-self.runtime.duet._clock)
            if offset is None:
                self.cancel_scene()
            elif offset<frames:
                first=self._render_block(offset) if offset else None
                with self._effects_lock:
                    if scene is self._queued_scene and backing._next is not None:
                        self._queued_scene=None
                        self._effects_pending=None
                        self._enter_scene(scene)
                        self._applied_scene=scene
                second=self._render_block(frames-offset)
                return np.concatenate((first,second)) if offset else second
        return self._render_block(frames)

    def _render_block(self, frames):
        self.mix.begin(frames)
        self.runtime.pulse_allowed=not (self.sequencer.snapshot[0] or self.drums.snapshot[0] or self._rhythm_start)
        origin=self.runtime.duet._clock
        for voice in self._captured_voices:
            voice.frame = self.capture.clock
        self.drums.bank.capture_frame = self.capture.clock
        self.runtime.duet.backing.rhythm.bank.capture_frame = self.capture.clock
        with self._effects_lock:
            if self._rhythm_start is not None:
                melody,pattern,bpm=self._rhythm_start;self._rhythm_start=None
                if melody is not None:self.sequencer.play(melody,bpm)
                self.drums.play(pattern,bpm)
            settings, reset = self._effects_pending, self._effects_reset
            gain=self._output_gain_pending;self._output_gain_pending=None
            self._effects_pending, self._effects_reset = None, False
            hold, level = self._hold_pending, self._hold_level_pending
            self._hold_pending, self._hold_level_pending = None, None
            fade,self._stop_fade_request=self._stop_fade_request,None
        if fade=='begin':self._stop_fade.begin()
        elif fade=='resume':self._stop_fade.resume()
        if reset:
            self._stop_fade.reset()
            self._effects.reset()
        if settings is not None:
            self._effects.set_settings(settings)
        if gain is not None:self._listening_output.set_gain(gain)
        if level is not None:self._effects.set_held_space_level(level)
        # A Stop/load/bypass always wins over a gesture from the same block.
        if not reset and self._effects.settings.enabled:
            if hold == 'capture':self._effects.capture_space()
            elif hold == 'release':self._effects.release_space()
        self._midi_hold_blocked = reset
        try:audio = self.runtime.render(frames,sequencer=self.sequencer)
        finally:self._midi_hold_blocked = False
        audio+=self.drums.render(frames)
        audio = self._effects.process(audio)
        replay = self.moment_replay.render(frames, self._input_serial)
        # Replay is already post-FX; the stop envelope covers both paths.
        audio,finished=self._stop_fade.process(replay if replay is not None else self._listening_output.process(audio))
        self.mix.finish()
        if replay is None:
            mark=self.runtime.duet.backing.last_bar_frame
            self.capture.bar=None if mark is None else self.capture.clock+mark-origin
            self.capture.finish(audio)
        if finished:
            # Render-owner reset: preserve any incoming MIDI still in the queue.
            # A fresh note processed during the fade resumes instead of being lost.
            with self._effects_lock:
                if self._stop_fade_request=='resume':
                    self._stop_fade_request=None;self._stop_fade.resume()
                else:
                    self.runtime._panic_now()
                    self._rhythm_start=None;self._together=False
                    self.sequencer.stop();self.drums.stop()
                    self.moment_replay.stop();self._effects.reset()
                    self.generative.reset_activity()
        return audio

    def set_output_gain(self,db):
        db=checked_gain(db)
        with self._effects_lock:self._output_gain_pending=db

    def begin_learn(self):
        if self.input is None:
            self.on_status('Connect MIDI before using MIDI Learn.')
            return
        parameter = PARAMETERS[self.learn_parameter.get()]
        self.runtime.begin_learn(parameter)
        self.learn_status.set(f'Move a knob for {self.learn_parameter.get()}. Sustain and channel-mode messages are reserved.')

    def learn_hold_pedal(self):
        if self.input is None:
            self.on_status('Connect your MIDI controller first, then press Learn pedal. No audio was started.')
            return False
        if not self.runtime.begin_learn('hold_space'):return False
        self._hold_learn_feedback = 'Press and release an assignable button or pedal. This first press only learns; sustain stays sustain.'
        self.hold_pedal_status.set(self._hold_learn_feedback)
        return True

    def cancel_hold_learn(self):
        # Cancel also covers a Learn command still waiting for the audio owner.
        self.runtime.cancel_learn()

    def clear_hold_pedal(self):
        self.runtime.clear_mapping('hold_space')
        if not self.active:self.runtime.render(1)
        self.hold_pedal_status.set('Lantern pedal cleared. Existing instrument knob mappings stay as set.')

    def _update_hold_pedal_status(self):
        if self.runtime.learning_target == 'hold_space':
            # The audio owner may accept Learn after the preceding UI poll.
            # Restore its prompt instead of leaving the earlier idle label.
            text = self._hold_learn_feedback
        else:
            mapping = self.runtime.mapping_for('hold_space')
            text = (f'Lantern pedal: channel {mapping[0]+1}, CC {mapping[1]}. Press to hold; release to let it go.'
                    if mapping is not None else 'No Lantern pedal assigned. Use an assignable button or pedal; ordinary sustain stays sustain.')
        if self.hold_pedal_status.get() != text:self.hold_pedal_status.set(text)

    def cancel_learn(self):
        self.runtime.cancel_learn()
        self.learn_status.set('MIDI Learn cancelled.')

    def clear_mapping(self):
        self.runtime.clear_mapping(PARAMETERS[self.learn_parameter.get()])
        # Commands may be queued; a stopped engine is safe to advance silently.
        if not self.active:
            self.runtime.render(1)
        self.learn_status.set(f'Cleared {self.learn_parameter.get()} mapping.')

    def _save_mappings(self):
        try:
            payload = (json.dumps(self.runtime.export_mappings(), indent=2)+'\n').encode('utf-8')
            atomic_write(self.mapping_path, payload)
        except (OSError, ValueError) as error:
            self.on_status(f'MIDI mapping could not be saved: {error}')

    def _load_mappings(self):
        if not self.mapping_path.exists():
            return
        try:
            if self.mapping_path.stat().st_size > 16384:
                raise ValueError('MIDI mapping file is too large.')
            self.runtime.load_mappings(json.loads(self.mapping_path.read_text(encoding='utf-8')))
            self.runtime.render(1)
            self.learn_status.set('Saved MIDI mappings loaded. Device connections remain off.')
            self._update_hold_pedal_status()
        except (OSError, ValueError) as error:
            self.learn_status.set(f'MIDI mappings were not loaded: {error}')

    def _load_device_preferences(self):
        if not self.device_path.exists():
            return
        try:
            if self.device_path.stat().st_size > 8192:
                raise ValueError('Device preferences are too large.')
            data = json.loads(self.device_path.read_text(encoding='utf-8'))
            if not isinstance(data, dict) or type(data.get('schema_version')) is not int or data['schema_version'] != 1:
                raise ValueError('Unsupported device preferences.')
            if type(data.get('auto_connect')) is not bool or not isinstance(data.get('buffer_profile'), str) or data['buffer_profile'] not in BUFFER_PROFILES:
                raise ValueError('Invalid connection preferences.')
            for field in ('midi_input', 'audio_output'):
                if data.get(field) is not None and (not isinstance(data[field], str) or len(data[field]) > 256):
                    raise ValueError('Invalid saved device name.')
            self._preferred_input = data.get('midi_input')
            self._preferred_output = data.get('audio_output') or 'Windows default output'
            self.buffer_profile.set(data['buffer_profile'])
            self.auto_connect_enabled.set('On' if data['auto_connect'] else 'Off')
            backend = data.get('audio_backend', WASAPI_BACKEND)
            self.audio_backend.set(backend if isinstance(backend, str) and backend in AUDIO_BACKENDS else WASAPI_BACKEND)
        except (OSError, ValueError):
            self.midi_status.set('Saved device preferences could not be read; using default connection settings.')

    def _save_device_preferences(self, *, preserve_output=False):
        self._preferred_input = self._input_names.get(self.input_name.get(), self._preferred_input)
        if not preserve_output or self.output_name.get() != 'Windows default output':
            self._preferred_output = self._output_names.get(self.output_name.get(), self._preferred_output)
        data = {'schema_version': 1, 'auto_connect': self.auto_connect_enabled.get() == 'On',
                'midi_input': self._preferred_input, 'audio_output': self._preferred_output,
                'buffer_profile': self.buffer_profile.get(), 'audio_backend': self.audio_backend.get()}
        try:
            atomic_write(self.device_path, (json.dumps(data, indent=2)+'\n').encode('utf-8'))
        except OSError as error:
            self.on_status(f'Could not remember MIDI devices: {error}')

    def _capture_diagnostics(self):
        if self.output is not None:
            self._last_diagnostics = dict(getattr(self.output, 'diagnostics', {}))
        for key in ('sample_rate', 'channels', 'pcm_bits', 'sample_format', 'buffer_frames', 'buffer_latency_ms', 'stream_latency_ms'):
            if key in self._last_diagnostics:
                self._session_info[key] = self._last_diagnostics[key]

    def audio_report(self):
        from . import __version__
        self._capture_diagnostics()
        return {'application': 'Moss Engine Synth', 'version': __version__,
                'session': dict(self._session_info), 'stream': dict(self._last_diagnostics),
                'instrument': self.preset.to_dict(), 'effects_enabled': self._effects_settings.enabled,
                'scope': 'Stream counters and settings only. No audio recording or MIDI performance captured.'}

    def save_audio_report(self):
        path = filedialog.asksaveasfilename(parent=self.root, title='Save MES audio diagnostics',
                                          defaultextension='.json', filetypes=[('Audio report', '*.json')],
                                          initialfile='MES-audio-report.json')
        if path:
            try:
                atomic_write(Path(path), (json.dumps(self.audio_report(), indent=2, allow_nan=False)+'\n').encode('utf-8'))
                self.on_status('Saved stream settings and counters. No sound was recorded.')
            except (OSError, ValueError) as error:
                self.on_status(f'Could not save audio report: {error}')

    def _update_diagnostics(self):
        if self.output is None or time.monotonic() < self._next_diagnostics:
            return
        self._next_diagnostics = time.monotonic()+.5
        stats = self.audio_report()['stream']
        peak = stats.get('input_peak_dbfs')
        peak_text = f'{peak:.1f} dBFS' if isinstance(peak, (int, float)) and math.isfinite(peak) else 'silence'
        if self._session_info.get('audio_backend') == WASAPI_BACKEND:
            frames = stats.get('buffer_frames')
            milliseconds = stats.get('buffer_latency_ms')
            native = f'{frames} frames / {milliseconds:.1f} ms' if isinstance(frames, int) and isinstance(milliseconds, (int, float)) and math.isfinite(milliseconds) else 'driver-selected'
            buffer_text = f'WASAPI shared buffer {native}; device latency additional'
        else:
            queue_ms = self._session_info.get('block_frames', 1024)*self._session_info.get('buffers', 4)/48
            buffer_text = f'WinMM queue {queue_ms:g} ms; device latency additional'
        self.stream_status.set(f"{buffer_text} | Peak {peak_text} | empty queue {stats.get('queue_starvations', 0)} | late {stats.get('render_overruns', 0)}")

    def poll(self):
        self.sync_generative()
        self._update_diagnostics()
        changed = False
        while True:
            try:
                generation, error = self.errors.get_nowait()
            except Empty:
                break
            if generation == self.generation:
                self.stop()
                hint = ' Select WinMM (compatibility) with Stable (85 ms) if WASAPI is unavailable.' if self._session_info.get('audio_backend') == WASAPI_BACKEND else ''
                self.on_status(f'Live devices stopped: {error}.{hint}')
        for event in self.runtime.poll_notifications():
            kind = event.get('type')
            if kind == 'parameter':
                if event.get('revision') == self.runtime.preset_revision:
                    self.preset = self.preset.changed(**{event['parameter']: event['value']})
                    self.on_parameter(event['parameter'], event['value'])
            elif kind == 'learned':
                label = 'Hearth Lantern pedal' if event['parameter']=='hold_space' else event['parameter']
                self.learn_status.set(f"{label} learned: channel {event['channel']+1}, CC {event['cc']}. Mapping saved locally.")
                self._save_mappings()
            elif kind == 'hold_learning_conflict':
                if self.runtime.learning_target != event['parameter']:continue
                label = ('Hearth Lantern' if event['existing_parameter']=='hold_space' else
                         next((name for name,target in PARAMETERS.items() if target==event['existing_parameter']), 'an instrument control'))
                text = f'That button already controls {label}. Try another button or Cancel learn; your existing mapping was kept.'
                self._hold_learn_feedback = text
                self.hold_pedal_status.set(text);self.learn_status.set(text)
            elif kind == 'hold_learning_reserved':
                if self.runtime.learning_target != 'hold_space':continue
                control = 'sustain pedal' if event['cc']==64 else 'controller reset or mode button'
                text = f'That is a {control}; its usual job is preserved. Try an assignable button or pedal, or Cancel learn.'
                self._hold_learn_feedback = text
                self.hold_pedal_status.set(text);self.learn_status.set(text)
            elif kind == 'mapping_cleared':
                self._save_mappings()
            elif kind == 'panic':
                self.on_note({'reset': True})
                changed = True
            elif kind == 'notes_cleared':
                self.on_note({'reset_channel':event['channel']})
                changed=True
            elif kind == 'note':
                if self.active:
                    self.on_note(event)
                    changed = True
                    if event['on']:
                        self.midi_status.set(f"MIDI note {event['note']} / velocity {event['velocity']} / channel {event['channel']+1}")
            elif kind == 'overflow':
                self.stop()
                self.on_status('MIDI traffic exceeded the queue limit. Notes were cleared; reconnect to resume.')
        self._update_hold_pedal_status()
        return changed

    def fade_out(self):
        """UI request only; the worker fades the entire mix without disconnecting."""
        if self.output is None or self._cleanup_failed:return self.silence()
        self._cancel_auto_connect();self._auto_suppressed=True
        for timer in self.preview_timers:self.root.after_cancel(timer)
        self.preview_timers.clear();self.preview_counts.clear()
        self.runtime.cancel_learn()
        self.cancel_scene()
        with self._effects_lock:self._stop_fade_request='begin'
        self.midi_status.set('Fading out. Play a new note to continue; Esc silences immediately.')
        return True

    def silence(self):
        """Stop this performance while keeping connected MIDI ready for fresh notes.

        With a running output, only its worker touches DSP. The panic command
        clears physical/sustained/latched/preview notes at the next block; the
        effect reset clears tails on that same worker. Device callbacks retain
        their session generation and keep accepting later human note-ons.
        """
        self.cancel_scene()
        self.moment_replay.stop()
        if self._cleanup_failed:
            return self.stop()
        self._cancel_auto_connect()
        self._auto_suppressed = True
        self.clear_preview()
        self.runtime.cancel_learn()
        self.runtime.panic()
        self.runtime.set_audition('Together')
        self._stop_rhythm()
        self.generative.reset_activity()
        with self._effects_lock:
            self._effective_fx = self._effects_settings
            self._effects_pending = self._effects_settings
            self._effects_reset = True
        if self.output is None:
            self._render_audio(1)
        self.midi_status.set('Stopped notes and latch. MIDI remains connected for new notes.'
                             if self.input is not None else 'Stopped. Play or Connect MIDI to resume.')
        return True

    def stop(self, *, suppress_auto=True):
        self.cancel_scene()
        self.moment_replay.stop()
        with self._effects_lock:
            self._hold_pending = None
            self._effects_reset = True
        self._cancel_auto_connect()
        if suppress_auto:
            self._auto_suppressed = True
        self.generation += 1
        errors = []
        # Stop incoming events before draining the output and clearing synth state.
        for attr in ('input', 'output'):
            device = getattr(self, attr)
            if device is not None:
                if attr == 'output':
                    self._last_diagnostics = dict(getattr(device, 'diagnostics', {}))
                try:
                    device.close()
                except (OSError, RuntimeError) as error:
                    errors.append(str(error))
                else:
                    if attr == 'output':
                        self._last_diagnostics = dict(getattr(device, 'diagnostics', self._last_diagnostics))
                    setattr(self, attr, None)
        self.clear_preview()
        self.runtime.cancel_learn()
        self.runtime.panic()
        self.runtime.set_audition('Together')
        self._stop_rhythm()
        if self.output is None:
            self.runtime.render(1)
            self.sequencer.render(1)
            self.drums.render(1)
            self.generative.reset_activity()
            with self._effects_lock:
                self._effective_fx = self._effects_settings
                self._effects_pending = None
                self._effects_reset = False
                self._effects.set_settings(self._effects_settings)
                self._effects.reset()
        if self.connect_button is not None:
            self.connect_button.configure(text='Connect MIDI' if self.input is None else 'Disconnect MIDI')
        self._cleanup_failed = bool(errors)
        if errors:
            self._auto_suppressed = True
        self.midi_status.set('Stopped. Device connections and held/latching notes are cleared.' if not errors else 'Device cleanup needs attention: ' + '; '.join(errors))
        return not errors
