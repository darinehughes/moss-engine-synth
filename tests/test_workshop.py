"""Quiet regression tests: no windows, playback, device queries, or Pantheon imports."""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, patch
from contextlib import ExitStack
import numpy as np
import soundfile as sf

from synth_workshop.engine import (SR, NoteEvent, render_voice, render, make_preview,
                                   PEAK_CEILING, RenderCancelled)
from synth_workshop.presets import Preset, factory, PresetStore, load_preset
from synth_workshop.audio import write_wav, write_midi, WindowsPlayer
from synth_workshop.controller import RenderController
from synth_workshop.pcm_timeline import PCMFormat
from reference import original_dsp

ROOT = Path(__file__).resolve().parents[1]


class FactoryTests(unittest.TestCase):
    def test_approved_marimba_is_sample_exact(self):
        for note, phase in ((48, 0), (60, .4), (72, 2.9), (84, .9)):
            event = NoteEvent(note, duration=2.5, phase=phase)
            np.testing.assert_array_equal(render_voice(factory(), event), original_dsp.marimba(note, 2.5, phase))

    def test_frozen_dry_wav_with_trim(self):
        frozen, rate = sf.read(ROOT/'reference/wood_marimba_v1_C4_dry.wav')
        actual = render_voice(factory(), NoteEvent(60))*10**(-3/20)
        self.assertEqual(rate, SR)
        self.assertEqual(len(frozen), 120000)
        self.assertLessEqual(float(np.max(np.abs(frozen-actual))), 2**-23)

    def test_frozen_room_wav_with_trim(self):
        frozen, rate = sf.read(ROOT/'reference/wood_marimba_v1_C4_room.wav', dtype='float32')
        # Undo only preview master and velocity; original -3 dB trim stays present.
        preset = factory().changed(output_db=-6)
        result = render(preset, [NoteEvent(60, velocity=127)])
        actual = np.zeros_like(frozen)
        actual[:len(result.audio)] = result.audio / (10**(-6/20))
        self.assertEqual(rate, SR)
        self.assertLessEqual(float(np.max(np.abs(frozen-actual))), 3*2**-23)

    def test_other_factory_voices_match_original(self):
        for kind, original, duration in (('key', original_dsp.render_key, 4), ('glass', original_dsp.render_glass, 4)):
            np.testing.assert_array_equal(render_voice(factory(kind), NoteEvent(60, duration=duration)), original(60, duration, .4))
        np.testing.assert_array_equal(render_voice(factory('pad'), NoteEvent(60, duration=6)), original_dsp.render_pad(60, 6, .4, 1))

    def test_source_assets_unchanged_in_bundle(self):
        manifest = json.loads((ROOT/'PROVENANCE.json').read_text())
        for record in manifest['records']:
            if 'copied_functions' not in record:
                copied = ROOT/record['destination']
                self.assertEqual(hashlib.sha256(copied.read_bytes()).hexdigest(), record['sha256'])


class EngineTests(unittest.TestCase):
    def test_determinism_shape_and_finite_output(self):
        for kind in ('marimba', 'key', 'glass', 'pad'):
            preset = factory(kind)
            events = make_preview(preset, 60, 'Minor chord')
            first = render(preset, events)
            second = render(preset, events)
            np.testing.assert_array_equal(first.audio, second.audio)
            self.assertEqual(first.audio.shape[1], 2)
            self.assertEqual(first.audio.dtype, np.float32)
            self.assertTrue(np.isfinite(first.audio).all())
            self.assertLessEqual(float(np.max(np.abs(first.audio))), PEAK_CEILING)
            self.assertTrue(np.all(first.audio[0] == 0))
            self.assertTrue(np.all(first.audio[-100:] == 0))

    def test_controls_change_sound(self):
        event = NoteEvent(60)
        baseline = render(factory(), [event]).audio
        for field, value in [('attack_ms', 30), ('decay', .5), ('brightness', .25), ('mallet', 0), ('output_db', -24)]:
            changed = render(factory().changed(**{field: value}), [event]).audio
            self.assertFalse(np.array_equal(baseline, changed), field)
        dry = render(factory().changed(room=0), [event]).audio
        self.assertFalse(np.array_equal(baseline[:len(dry)], dry))

    def test_extreme_settings_and_peak_guard(self):
        for kind in ('marimba', 'key', 'glass', 'pad'):
            preset = factory(kind).changed(brightness=2, mallet=2, decay=2.5, room=2, output_db=-6, attack_ms=1)
            result = render(preset, [NoteEvent(84, duration=.25, velocity=127)]*32)
            self.assertTrue(np.isfinite(result.audio).all())
            self.assertLessEqual(float(np.max(np.abs(result.audio))), PEAK_CEILING + 1e-7)
            self.assertLess(result.attenuation_db, 0)

    def test_invalid_and_unbounded_inputs(self):
        for kwargs in ({'note': 35}, {'note': True}, {'note': 97}, {'note': 60, 'duration': float('nan')},
                       {'note': 60, 'start': -1}, {'note': 60, 'velocity': 128}, {'note': 60, 'pan': 2}):
            with self.assertRaises(ValueError):
                NoteEvent(**kwargs)
        for events in ([], [NoteEvent(60)]*65, [NoteEvent(60, start=29)]):
            with self.assertRaises(ValueError):
                render(factory(), events)
        with self.assertRaises(ValueError):
            make_preview(factory(), bpm=float('nan'))

    def test_cancel_before_render(self):
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(RenderCancelled):
            render(factory(), [NoteEvent(60)], cancel)


class FilesTests(unittest.TestCase):
    def test_preset_roundtrip_and_factory_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = PresetStore(tmp)
            edited = factory().changed(name='../My moss / sound', brightness=1.7, room=.4)
            path = store.save(edited)
            self.assertEqual(path.parent, Path(tmp))
            self.assertEqual(load_preset(path), edited)
            self.assertEqual(factory().brightness, 1)
            store.save(edited.changed(brightness=.2))
            self.assertEqual(len(store.list()[0]), 1)
            self.assertEqual(load_preset(path).brightness, .2)

    def test_malformed_presets_fail_without_poisoning_library(self):
        for field, value in (('output_db', 0), ('brightness', float('nan')), ('room', True),
                             ('schema_version', 99), ('instrument', 'unknown'), ('attack_ms', 5000)):
            data = factory().to_dict()
            data[field] = value
            with self.assertRaises(ValueError):
                Preset.from_dict(data)
        with tempfile.TemporaryDirectory() as tmp:
            store = PresetStore(tmp)
            store.save(factory())
            (Path(tmp)/'broken.json').write_text('{broken')
            self.assertEqual(len(store.list()[0]), 1)
            self.assertEqual(len(store.list()[1]), 1)
            path = Path(tmp)/'huge.json'
            path.write_bytes(b' ' * 20000)
            with self.assertRaises(ValueError):
                load_preset(path)

    def test_odd_byte_silence_regression(self):
        for width in (2, 3, 4):
            pcm = PCMFormat(2, width, SR)
            # This duration rounds to a non-frame-aligned BYTE count in the old approach.
            seconds = .00003
            old_byte_count = round(seconds*SR*pcm.frame_bytes)
            self.assertNotEqual(old_byte_count % pcm.frame_bytes, 0)
            silence = pcm.silence(seconds)
            self.assertEqual(len(silence), round(seconds*SR)*pcm.frame_bytes)
            self.assertEqual(len(silence) % pcm.frame_bytes, 0)
            with self.assertRaises(ValueError):
                pcm.require_aligned(b'\0')
            data = bytearray(silence)
            pcm.pad_to_frames(data, 5)
            self.assertEqual(len(data), 5*pcm.frame_bytes)

    def test_wav_frames_format_and_readback(self):
        result = render(factory(), [NoteEvent(60, start=.123456)])
        with tempfile.TemporaryDirectory() as tmp:
            for subtype, precision in (('PCM_16', 2**-15), ('PCM_24', 2**-23)):
                path = Path(tmp)/f'{subtype}.wav'
                write_wav(path, result.audio, subtype)
                info = sf.info(path)
                self.assertEqual((info.samplerate, info.channels, info.frames, info.subtype), (SR, 2, len(result.audio), subtype))
                loaded, rate = sf.read(path)
                self.assertLessEqual(float(np.max(np.abs(loaded-result.audio))), precision)
                self.assertTrue(np.all(loaded[:round(.123456*SR)] == 0))
            original = path.read_bytes()
            with self.assertRaises(ValueError):
                write_wav(path, np.ones((100, 2)))
            self.assertEqual(path.read_bytes(), original)

    def test_midi_valid_timing_and_repeated_notes(self):
        events = [NoteEvent(60, start=0, duration=2), NoteEvent(60, start=.5, duration=1),
                  NoteEvent(64, start=1.0, duration=.5)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'notes.mid'
            write_midi(path, events, 'marimba', 120)
            data = path.read_bytes()
        self.assertEqual(data[:4], b'MThd')
        self.assertEqual(struct.unpack('>IHHH', data[4:14]), (6, 1, 2, 960))
        position, messages = 14, []
        for track_index in range(2):
            self.assertEqual(data[position:position+4], b'MTrk')
            size = int.from_bytes(data[position+4:position+8], 'big')
            track = data[position+8:position+8+size]
            position += 8+size
            offset, tick = 0, 0
            while offset < len(track):
                delta = 0
                while True:
                    byte = track[offset]; offset += 1
                    delta = (delta << 7) | (byte & 127)
                    if byte < 128:
                        break
                tick += delta
                status = track[offset]; offset += 1
                if status == 255:
                    meta = track[offset]; offset += 1
                    length = track[offset]; offset += 1
                    value = track[offset:offset+length]; offset += length
                    if meta == 81:
                        self.assertEqual(int.from_bytes(value, 'big'), 500000)
                else:
                    length = 1 if status & 0xf0 == 0xc0 else 2
                    value = track[offset:offset+length]; offset += length
                    if status & 0xf0 in (0x80, 0x90):
                        messages.append((tick, status, *value))
        self.assertEqual(position, len(data))
        self.assertIn((960, 0x80, 60, 0), messages)
        self.assertIn((960, 0x90, 60, 72), messages)
        self.assertLess(messages.index((960, 0x80, 60, 0)), messages.index((960, 0x90, 60, 72)))


class TransportTests(unittest.TestCase):
    def test_stop_invalidates_inflight_result(self):
        entered, release = threading.Event(), threading.Event()
        def fake_render(preset, events, cancel):
            entered.set()
            release.wait(2)
            return 'old audio'
        controller = RenderController(fake_render)
        try:
            controller.submit(factory(), [NoteEvent(60)], 'preview')
            self.assertTrue(entered.wait(1))
            controller.stop()
            release.set()
            controller.future.result(timeout=2)
            self.assertEqual(controller.drain(), [])
        finally:
            release.set()
            controller.close()

    def test_replacing_and_worker_error_delivery(self):
        def fake_render(preset, events, cancel):
            raise ValueError('synthetic render failure')
        controller = RenderController(fake_render)
        try:
            controller.submit(factory(), [NoteEvent(60)], 'preview')
            deadline = time.monotonic()+2
            items = []
            while not items and time.monotonic() < deadline:
                items = controller.drain()
                threading.Event().wait(.005)
            self.assertEqual(len(items), 1)
            self.assertIsInstance(items[0][2], ValueError)
        finally:
            controller.close()

    def test_player_is_opt_in_and_stop_cleans_temp(self):
        # Mock the only OS playback API. No sound is produced by this test.
        with patch('winsound.PlaySound') as api:
            player = WindowsPlayer()
            player.stop()
            api.assert_not_called()
            player.play(np.zeros((480, 2), dtype=np.float32))
            preview_path = player._path
            self.assertTrue(preview_path.exists())
            self.assertEqual(sf.info(preview_path).subtype, 'PCM_16')
            player.stop()
            self.assertFalse(preview_path.exists())
            self.assertEqual(api.call_args.args, (None, 0))


class HeadlessUIWiringTests(unittest.TestCase):
    def test_window_minimum_tracks_requested_font_geometry(self):
        from synth_workshop.ui import Workshop
        workshop = Workshop.__new__(Workshop)
        workshop.root = MagicMock()
        dimensions = {'navigation': (820, 62), 'pedal_content': (940, 520),
                      'transport': (1080, 144), 'status_label': (1, 62)}
        for name, (width, height) in dimensions.items():
            widget = MagicMock()
            widget.winfo_reqwidth.return_value = width
            widget.winfo_reqheight.return_value = height
            setattr(workshop, name, widget)
        workshop._fit_window()
        workshop.root.update_idletasks.assert_called_once()
        workshop.root.minsize.assert_called_once_with(1104, 620)
        workshop.root.geometry.assert_called_once_with('1104x830')
        workshop.root.winfo_screenheight.return_value = 768
        workshop._fit_window()
        workshop.root.minsize.assert_called_with(1104, 620)
        workshop.root.geometry.assert_called_with('1104x688')

    def test_build_theme_presets_controls_and_stop_without_window(self):
        # Mock native widgets but retain real headless Tcl variables. This checks
        # bindings and lifecycle only; it does NOT validate layout or actual Tk rendering.
        import tkinter as tk
        from tkinter import ttk
        from synth_workshop import ui
        tcl = tk.Tcl()
        original_string, original_double = tk.StringVar, tk.DoubleVar
        original_bool = tk.BooleanVar
        original_canvas, original_button, original_native_button = tk.Canvas, ttk.Button, tk.Button
        original_combo = ttk.Combobox
        root = MagicMock(spec=tk.Tk)
        buttons = []
        def widget(kind):
            def create(*args, **kwargs):
                value = MagicMock(spec=kind)
                if kind in (original_button, original_native_button):
                    buttons.append(kwargs)
                if kind is original_canvas:
                    value.winfo_width.return_value = 640
                    value.winfo_height.return_value = 100
                if kind is original_combo:
                    value.current.return_value = -1  # No selected shelf entry.
                return value
            return create
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            stack.enter_context(patch.object(ui.tk, 'StringVar', side_effect=lambda master, value: original_string(tcl, value)))
            stack.enter_context(patch.object(ui.tk, 'DoubleVar', side_effect=lambda master, value: original_double(tcl, value)))
            stack.enter_context(patch.object(ui.tk, 'BooleanVar', side_effect=lambda master, value: original_bool(tcl, value)))
            stack.enter_context(patch.object(ui.tk, 'Canvas', side_effect=widget(tk.Canvas)))
            for name in ('Frame', 'Label', 'Button'):
                stack.enter_context(patch.object(ui.tk, name, side_effect=widget(getattr(tk, name))))
            for name in ('Frame', 'Label', 'Button', 'Radiobutton', 'Combobox', 'Entry', 'Scale', 'Spinbox', 'Scrollbar', 'Treeview', 'Separator', 'Checkbutton', 'Progressbar'):
                stack.enter_context(patch.object(ui.ttk, name, side_effect=widget(getattr(ttk, name))))
            stack.enter_context(patch.object(ui.ttk, 'Style', return_value=MagicMock(spec=ttk.Style)))
            stack.enter_context(patch('PIL.ImageTk.PhotoImage', return_value='headless-image'))
            stack.enter_context(patch('synth_workshop.windows_io._NativeAPI', side_effect=AssertionError('Headless tests must not touch hardware')))
            player = stack.enter_context(patch.object(ui, 'WindowsPlayer'))
            dialogs = stack.enter_context(patch.object(ui.messagebox, 'showerror'))
            workshop = ui.Workshop(root, silent=True, data_dir=tmp)
            player.return_value.play.assert_not_called()
            self.assertEqual(workshop.workspace_view, 'Playroom')
            self.assertIsNone(workshop.controller.future)
            from synth_workshop.song_garden_presets import song_garden_presets
            self.assertEqual(workshop.pipeline_snapshot(), song_garden_presets()[0].pipeline)
            self.assertIsNone(workshop.live.output)
            self.assertFalse(workshop.live.arp_on)
            self.assertTrue(workshop.live.duet_settings.enabled)
            self.assertFalse(workshop.sound_library.directory.exists())
            for variable, value in ((workshop.bpm, '110'), (workshop.live.arp_enabled, 'On'),
                                    (workshop.live.division, '1/16'), (workshop.live.direction, 'Down'),
                                    (workshop.live.octaves, '2'), (workshop.live.latch, 'On')):
                workshop.sound_choice.set('Previously saved sound')
                variable.set(value)
                self.assertEqual(workshop.sound_choice.get(), 'Unsaved sound')
            workshop.restore_approved()
            workshop.values['brightness'].set(.5)
            workshop.control_changed('brightness')
            before = workshop.current()
            workshop.theme.set('Pantheon')
            workshop.apply_theme()
            self.assertEqual(workshop.current(), before)
            workshop.theme.set('Deep Sea')
            workshop.apply_theme()
            self.assertEqual(workshop.current(), before)
            self.assertFalse(workshop.effects.current().enabled)
            from synth_workshop.effects import deep_sea
            workshop.effects.apply(deep_sea())
            self.assertTrue(workshop.effects.current().enabled)
            workshop.restore_approved()
            self.assertFalse(workshop.effects.current().enabled)
            self.assertEqual(workshop.current(), factory())
            for octave_label, expected_root in ui.KEYBOARD_OCTAVES.items():
                workshop.octave.set(octave_label)
                workshop.change_octave()
                self.assertEqual(workshop.root_note, expected_root)
                workshop.stop()
            workshop.show_generative()
            self.assertEqual(workshop.editor_section.get(), 'Generative')
            workshop.generative_panel.toggles['predictive'].set('On')
            workshop.generative_panel.changed()
            self.assertTrue(workshop.live.generative_settings.predictive)
            workshop.generative_panel.toggles['predictive'].set('Off')
            workshop.generative_panel.changed()
            workshop.live.arp_enabled.set('On')
            workshop.live.update_arp()
            preset, performance, bpm = workshop.snapshot()
            from synth_workshop.performance import ArpPerformance
            self.assertIsInstance(performance, ArpPerformance)
            workshop.live.arp_enabled.set('Off')
            workshop.live.update_arp()
            workshop.preset_name.set('Moss test')
            workshop.save_preset()
            self.assertEqual(len(workshop.store.list()[0]), 1)
            workshop.apply_preset(factory())
            self.assertEqual(workshop.current(), factory())
            for kind in ('key', 'glass', 'pad', 'marimba'):
                workshop.instrument.set(ui.INSTRUMENTS[kind])
                workshop.select_instrument()
                self.assertEqual(workshop.current(), factory(kind))
            self.assertTrue(any('STOP' in b['text'] for b in buttons))
            self.assertEqual(sum(b['text'] == 'MAKE AWESOME' for b in buttons), 3)  # Each view plus the fixed transport.
            self.assertEqual(sum(b['text'] == 'Save sound...' for b in buttons), 1)
            self.assertFalse(any(b['text'] == 'Save Pipeline...' for b in buttons))
            self.assertEqual(set(workshop.pedal_dials), {'tone', 'space', 'echo', 'level'})
            workshop.pedal_page.grid_remove.reset_mock()
            workshop.show_page('edit')
            workshop.pedal_page.grid_remove.assert_not_called()
            workshop.editor_section.set('MIDI')
            workshop.show_editor_section()
            workshop.editor_pages['MIDI'].grid.assert_called()
            workshop.show_page('pedal')
            workshop.editor_page.grid_remove.assert_not_called()
            workshop.editor_canvas.yview_moveto.assert_called_with(0)
            self.assertEqual(len(workshop.effects.dials),24)
            self.assertEqual(len(workshop.effects.labels),20)
            self.assertEqual(len(workshop.effects.boxes),12)
            stop = next(b for b in buttons if 'STOP' in b['text'])
            stop['command']()
            workshop.bpm.set('bad input')
            workshop.play()
            dialogs.assert_called_once()
            player.return_value.play.assert_not_called()
            workshop.close()
            root.destroy.assert_called_once()


if __name__ == '__main__':
    unittest.main(verbosity=2)
