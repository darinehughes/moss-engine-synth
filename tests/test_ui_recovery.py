"""Regression for the octave-label crash; no GUI, devices, or playback."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock
from synth_workshop.ui import Workshop, KEYBOARD_OCTAVES, keyboard_base


class RecoveryTests(TestCase):
    def test_generative_edit_and_pedal_navigation_stays_reachable(self):
        import tkinter as tk
        interpreter = tk.Tcl()  # No Tk window or native devices.
        app = Workshop.__new__(Workshop)
        app.root=Mock();app.editor_host=Mock()
        app.editor_host.winfo_reqheight.return_value=5000
        app.editor_section = tk.StringVar(interpreter, 'Sound')
        app.editor_pages = {name: Mock() for name in ('Sound', 'Effects', 'Generative', 'MIDI')}
        for index,frame in enumerate(app.editor_pages.values()):frame.winfo_y.return_value=500+index*600
        app.page_buttons = {name: Mock() for name in ('pedal', 'edit', 'generative')}
        app.pedal_page, app.editor_page, app.editor_canvas = Mock(), Mock(), Mock()
        for _ in range(3):
            app.show_generative()
            self.assertEqual(app.editor_section.get(), 'Generative')
            app.page_buttons['edit'].configure.assert_called_with(state='normal')
            app.page_buttons['generative'].configure.assert_called_with(state='normal')
            app.editor_canvas.yview_moveto.assert_called_with((1700-8)/5000)
            app.show_page('edit')
            self.assertEqual(app.editor_section.get(), 'Sound')
            app.editor_canvas.yview_moveto.assert_called_with((500-8)/5000)
            app.page_buttons['generative'].configure.assert_called_with(state='normal')
            app.show_page('pedal')
            app.editor_page.grid_remove.assert_not_called()
            app.editor_canvas.yview_moveto.assert_called_with(0)
            app.page_buttons['edit'].configure.assert_called_with(state='normal')
        # Selecting a subsection directly must also update the top buttons.
        app.show_page('edit')
        for section in ('Generative', 'Effects', 'MIDI'):
            app.editor_section.set(section)
            app.show_editor_section()
            app.page_buttons['edit'].configure.assert_called_with(state='normal')
            app.show_page('edit')
            self.assertEqual(app.editor_section.get(), 'Sound')

    def test_stop_button_silences_but_internal_disconnect_still_closes_devices(self):
        app = Workshop.__new__(Workshop)
        app._stop_preview = Mock()
        app.live = Mock()
        app.active_midi_notes = {(0, 60)}
        app.draw_keyboard = Mock()
        app._sync_pedal = Mock()
        app.status = Mock()
        app.stop()
        app.live.silence.assert_called_once()
        app.live.stop.assert_not_called()
        self.assertFalse(app.active_midi_notes)
        app.stop(announce=False, disconnect=True)
        app.live.stop.assert_called_once()

    def test_each_menu_octave_draws_complete_keyboard(self):
        from synth_workshop.duet import DuetSettings
        app = Workshop.__new__(Workshop)
        app.live=SimpleNamespace(duet_settings=DuetSettings())
        app.keyboard = Mock()
        app.keyboard.winfo_width.return_value = 640
        app.keyboard.winfo_height.return_value = 55
        app.octave = Mock()
        app.root_note = 60
        app.active_midi_notes = set()
        app.colors = {'accent': '#c2d98c'}
        for label, expected in KEYBOARD_OCTAVES.items():
            for spelling in (label, label.replace('-', '\u2013')):
                app.octave.get.return_value = spelling
                app.keyboard.reset_mock()
                self.assertEqual(keyboard_base(spelling), expected)
                app.draw_keyboard()
                self.assertEqual(app.keyboard.create_rectangle.call_count, 13)
                self.assertEqual(app.keyboard.create_text.call_count, 13)
        self.assertEqual(keyboard_base('invalid old setting'), 60)

    def test_close_cleans_every_component_even_after_error_without_redrawing(self):
        app = Workshop.__new__(Workshop)
        app._closing = False
        app.root = Mock()
        app._stop_preview = Mock(side_effect=RuntimeError('preview failure'))
        app.live = Mock()
        app.live.stop.side_effect = RuntimeError('device cleanup failure')
        app.controller = Mock()
        app.take_writer = Mock()
        app._log_error = Mock()
        app.draw_keyboard = Mock(side_effect=AssertionError('No drawing during close'))
        app.close()
        app.close()
        app.live.stop.assert_called_once()
        app.live.generative.close.assert_called_once()
        app.controller.close.assert_called_once()
        app.take_writer.close.assert_called_once_with(wait=True)
        app.draw_keyboard.assert_not_called()
        app.root.destroy.assert_called_once()
        self.assertEqual(app._log_error.call_count, 2)

    def test_poll_error_stops_audio_logs_and_keeps_event_pump_alive(self):
        app = Workshop.__new__(Workshop)
        app._closing = False
        app._last_callback_error = None
        app.root = Mock()
        app._poll_once = Mock(side_effect=KeyError('C4-C5'))
        app._stop_preview = Mock()
        app.live = Mock()
        app.status = Mock()
        app.active_midi_notes = {(0,60)}
        with TemporaryDirectory() as folder:
            app.store = SimpleNamespace(directory=Path(folder))
            app.poll()
            app.root.after.assert_called_once_with(50, app.poll)
            app.live.stop.assert_called_once()
            self.assertFalse(app.active_midi_notes)
            log=Path(folder)/'diagnostics/mes-errors.log'
            self.assertIn("KeyError: 'C4-C5'", log.read_text())
            before=log.read_bytes()
            app.poll()
            self.assertEqual(log.read_bytes(), before)
