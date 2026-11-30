"""MIDI/audio sessions, remembered auto-connection, and their Tk controls.

Construction never accesses native devices. The GUI schedules auto_start when
enabled; silent mode and a prior Stop suppress it. Native callbacks never call Tk.
"""
from collections import Counter
import json
from pathlib import Path
from queue import Empty, Queue
import tkinter as tk
import threading
import math
import time
from tkinter import ttk, filedialog
from .midi_runtime import MidiRuntime, ArpSettings
from .presets import atomic_write
from . import windows_io, wasapi_io
from .effects import FXSettings, StereoEffects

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
        self.runtime = MidiRuntime(preset)
        self.preset = preset
        self._effects = StereoEffects()
        self._effects_settings = FXSettings()
        self._effects_pending = None
        self._effects_reset = False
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
        self.arp_enabled = tk.StringVar(root, 'Off')
        self.division = tk.StringVar(root, '1/8')
        self.direction = tk.StringVar(root, 'Up')
        self.octaves = tk.StringVar(root, '1')
        self.latch = tk.StringVar(root, 'Off')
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
        ttk.Label(frame, text='04   USB MIDI / LIVE SOUND', style='CardHeading.TLabel').grid(row=0, column=0, columnspan=5, sticky='w', pady=(0, 8))
        ttk.Label(frame, text='MIDI in', style='Card.TLabel').grid(row=1, column=0, sticky='w', padx=(0, 8))
        self.input_combo = ttk.Combobox(frame, textvariable=self.input_name, state='readonly', width=32)
        self.input_combo.grid(row=1, column=1, sticky='ew', padx=(0, 10))
        ttk.Label(frame, text='Sound out', style='Card.TLabel').grid(row=1, column=2, padx=(0, 8))
        self.output_combo = ttk.Combobox(frame, textvariable=self.output_name, values=tuple(self.outputs), state='readonly', width=30)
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
        auto.bind('<<ComboboxSelected>>', lambda e: self._save_device_preferences())
        ttk.Button(stream, text='Save audio report...', command=self.save_audio_report).pack(side='right')
        ttk.Label(frame, textvariable=self.stream_status, style='Hint.TLabel', wraplength=920).grid(row=4, column=0, columnspan=5, sticky='w', pady=(0, 8))
        learn = ttk.Frame(frame, style='Card.TFrame')
        learn.grid(row=5, column=0, columnspan=5, sticky='ew')
        ttk.Label(learn, text='MIDI LEARN', style='CardHeading.TLabel').pack(side='left', padx=(0, 10))
        ttk.Combobox(learn, textvariable=self.learn_parameter, values=tuple(PARAMETERS), state='readonly', width=12).pack(side='left', padx=(0, 8))
        ttk.Button(learn, text='Learn', command=self.begin_learn).pack(side='left', padx=(0, 6))
        ttk.Button(learn, text='Cancel learn', command=self.cancel_learn).pack(side='left', padx=(0, 6))
        ttk.Button(learn, text='Clear mapping', command=self.clear_mapping).pack(side='left')
        ttk.Label(frame, textvariable=self.learn_status, style='Hint.TLabel', wraplength=920).grid(row=6, column=0, columnspan=5, sticky='w', pady=(6, 0))
        self._update_backend_controls()

    def build_arp(self, parent, row=1):
        strip = ttk.Frame(parent, style='Card.TFrame')
        strip.grid(row=row, column=0, sticky='ew', pady=(10, 0))
        ttk.Label(strip, text='ARPEGGIATOR', style='CardHeading.TLabel').pack(side='left', padx=(0, 10))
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
                           gate=.65, latch=self.latch.get() == 'On')

    def update_arp(self):
        try:
            self.runtime.set_arp(self.settings())
            text = 'Arp uses held MIDI notes or Play selection; BPM above sets tempo.' if self.arp_on else 'Arpeggiator off. Held MIDI notes play together.'
            self.on_status(text)
        except (ValueError, tk.TclError) as error:
            self.on_status(str(error))

    def change_channel(self):
        self.runtime.set_channel(None if self.channel.get() == 'All' else int(self.channel.get())-1)
        self.midi_status.set('Channel filter updated. Press your notes again.')

    def device_changed(self):
        if self.active or self.input is not None:
            self.stop()
        self.midi_status.set('Device selected. Click Connect MIDI or Play to open it.')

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
        self.stop()
        self.outputs = {'Windows default output': self._default_output_id()}
        self._output_names = {'Windows default output': 'Windows default output'}
        self.output_name.set('Windows default output')
        self._update_backend_controls()
        if not self.silent:
            self.refresh_devices()
        self._save_device_preferences(preserve_output=True)
        self.on_status('Audio engine changed. Click Connect MIDI or Play when ready.')

    def buffer_changed(self):
        if self.audio_backend.get() == WASAPI_BACKEND:
            self._update_backend_controls()
            return
        self.stop()
        self._save_device_preferences()
        frames, buffers = BUFFER_PROFILES[self.buffer_profile.get()]
        self.stream_status.set(f'{frames*buffers/48:g} ms audio queue plus device latency. Click Connect MIDI to use it.')

    def auto_start(self):
        if self.silent or self._auto_suppressed or self.auto_connect_enabled.get() != 'On' or self.active:
            return
        self.refresh_devices()
        if self.input_name.get() in self.inputs:
            self.toggle_midi()
        else:
            self.midi_status.set('No MIDI input found. Plug it in, then Refresh and Connect MIDI.')

    def refresh_devices(self):
        if self.silent:
            self.on_status('Silent mode does not enumerate or open MIDI/audio devices.')
            return
        if self.active:
            self.on_status('Stop before refreshing device choices.')
            return
        try:
            midi = windows_io.list_midi_inputs()
            shared = self.audio_backend.get() == WASAPI_BACKEND
            audio = (wasapi_io if shared else windows_io).list_audio_outputs()
            self.inputs = {f'{device.id + 1}: {device.name}': device.id for device in midi}
            self._input_names = {f'{device.id + 1}: {device.name}': device.name for device in midi}
            self.outputs = {'Windows default output': self._default_output_id()}
            self._output_names = {'Windows default output': 'Windows default output'}
            endpoints = [device for device in audio if device.id is not None] if shared else [device for device in audio if device.id >= 0]
            for index, device in enumerate(endpoints, 1):
                label = f'{index if shared else device.id+1}: {device.name}'
                self.outputs[label] = device.id
                self._output_names[label] = device.name
            self.input_combo.configure(values=tuple(self.inputs))
            self.output_combo.configure(values=tuple(self.outputs))
            if self.input_name.get() not in self.inputs:
                preferred = next((label for label, name in self._input_names.items() if name == self._preferred_input), None)
                self.input_name.set(preferred or next(iter(self.inputs), 'No MIDI input found'))
            if self.output_name.get() not in self.outputs:
                self.output_name.set('Windows default output')
            if self.output_name.get() == 'Windows default output' and self._preferred_output != 'Windows default output':
                preferred = next((label for label, name in self._output_names.items() if name == self._preferred_output), None)
                if preferred:
                    self.output_name.set(preferred)
            self.midi_status.set(f'{len(self.inputs)} MIDI input(s). Nothing is connected yet.')
        except (OSError, RuntimeError, ValueError) as error:
            hint = ' Select WinMM (compatibility) and Stable (85 ms) if WASAPI is unavailable.' if self.audio_backend.get() == WASAPI_BACKEND else ''
            self.on_status(f'Device refresh failed: {error}.{hint}')

    def _native_error(self, generation, message):
        try:
            self.errors.put_nowait((generation, str(message)))
        except Exception:
            pass

    def ensure_output(self):
        if self.silent:
            raise RuntimeError('Silent mode cannot open MIDI/audio devices. Use offline arp previews and exports.')
        if self.output is not None:
            return
        self.before_start()
        self.runtime.set_preset(self.preset)
        self.runtime.set_arp(self.settings())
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

    def toggle_midi(self):
        if self.input is not None:
            self.stop()
            return
        if self.input_name.get() not in self.inputs:
            self.on_status('Click Refresh and choose a MIDI input first.')
            return
        try:
            self.ensure_output()
            self.change_channel()
            generation = self.generation
            midi = windows_io.MidiInput(self.inputs[self.input_name.get()], self.runtime.submit_message,
                                        on_error=lambda message: self._native_error(generation, message))
            self.input = midi
            midi.start()
            self._auto_suppressed = False
            self._save_device_preferences()
            self.connect_button.configure(text='Disconnect MIDI')
            self.midi_status.set('Connected. Play your controller; Stop disconnects and clears all notes.')
            self.on_status('MIDI ready. Notes, velocity, sustain (CC64), and learned controls are active.')
        except (OSError, RuntimeError, ValueError) as error:
            self.stop()
            self.on_status(f'Could not connect MIDI: {error}')

    def start_arp(self, notes):
        self.clear_preview()
        self.ensure_output()
        self.runtime.set_arp(self.settings())
        self.runtime.set_preview_notes(list(notes))
        self.on_status('Arpeggiator playing. Stop / Esc clears notes and latch.')

    def play_preview(self, events):
        self.clear_preview()
        self.ensure_output()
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
            with self._effects_lock:
                self._effects_reset = True
        self.runtime.set_preset(preset)

    def set_effects(self, settings):
        with self._effects_lock:
            self._effects_settings = settings
            self._effects_pending = settings
            if not settings.enabled:
                self._effects_reset = True

    def _render_audio(self, frames):
        with self._effects_lock:
            settings, reset = self._effects_pending, self._effects_reset
            self._effects_pending, self._effects_reset = None, False
        if reset:
            self._effects.reset()
        if settings is not None:
            self._effects.set_settings(settings)
        return self._effects.process(self.runtime.render(frames))

    def begin_learn(self):
        if self.input is None:
            self.on_status('Connect MIDI before using MIDI Learn.')
            return
        parameter = PARAMETERS[self.learn_parameter.get()]
        self.runtime.begin_learn(parameter)
        self.learn_status.set(f'Move a knob for {self.learn_parameter.get()}. Sustain and channel-mode messages are reserved.')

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
                self.learn_status.set(f"{event['parameter']} learned: channel {event['channel']+1}, CC {event['cc']}. Mapping saved locally.")
                self._save_mappings()
            elif kind == 'mapping_cleared':
                self._save_mappings()
            elif kind == 'panic':
                self.on_note({'reset': True})
                changed = True
            elif kind == 'note':
                if self.active:
                    self.on_note(event)
                    changed = True
                    if event['on']:
                        self.midi_status.set(f"MIDI note {event['note']} / velocity {event['velocity']} / channel {event['channel']+1}")
            elif kind == 'overflow':
                self.stop()
                self.on_status('MIDI traffic exceeded the queue limit. Notes were cleared; reconnect to resume.')
        return changed

    def stop(self):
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
        if self.output is None:
            self.runtime.render(1)
            self._effects.reset()
        if self.connect_button is not None:
            self.connect_button.configure(text='Connect MIDI' if self.input is None else 'Disconnect MIDI')
        self.midi_status.set('Stopped. Device connections and held/latching notes are cleared.' if not errors else 'Device cleanup needs attention: ' + '; '.join(errors))
