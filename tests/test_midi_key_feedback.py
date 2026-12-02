from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from synth_workshop.midi_key_feedback import MidiKeyFeedback, follow_base
from synth_workshop.ui import Workshop, keyboard_base
from synth_workshop.keyboard_guide import draw_keys
from synth_workshop.duet import DuetSettings
from synth_workshop.midi_runtime import MidiRuntime
from test_live_panel import PanelFixture, Variable, message


def event(note, on=True, channel=0):
    return dict(note=note, on=on, channel=channel, velocity=100 if on else 0)


class MidiKeyFeedbackTests(TestCase):
    def test_notification_coalescing_retains_tap_and_final_edge(self):
        runtime = MidiRuntime()
        feedback = MidiKeyFeedback(set())
        for statuses, held in (((0x90,0x80),False), ((0x90,0x80,0x90),True)):
            feedback.receive({'reset':True},0)
            for status in statuses:
                runtime.submit_message(message(status,60,100 if status==0x90 else 0))
            runtime.render(1)
            notices = [e for e in runtime.poll_notifications() if e['type']=='note']
            self.assertEqual(len(notices),2)
            for e in notices:feedback.receive(e,0)
            self.assertEqual(feedback.notes(.05),{60})
            self.assertEqual(bool(feedback.held),held)
        for i in range(1000):runtime._notify('note',note=i%61+36,channel=i%16,on=bool(i%2))
        self.assertLessEqual(len(runtime.poll_notifications()),128)

    def test_quick_tap_survives_one_poll_and_expires_without_another_event(self):
        feedback = MidiKeyFeedback(set())
        feedback.receive(event(60), 10)
        feedback.receive(event(60, False), 10)
        self.assertEqual(feedback.notes(10.05), {60})
        self.assertTrue(feedback.advance(10.15))
        self.assertFalse(feedback.notes(10.15))
        self.assertFalse(feedback.advance(10.2))

    def test_chords_channels_and_held_notes_do_not_expire(self):
        feedback = MidiKeyFeedback(set())
        for note, channel in ((60, 0), (64, 0), (60, 1)):
            feedback.receive(event(note, channel=channel), 0)
        feedback.advance(1)
        feedback.receive(event(60, False), 1)
        self.assertEqual(feedback.notes(1), {60, 64})
        feedback.receive({'reset_channel': 0}, 1)
        self.assertEqual(feedback.notes(1), {60})
        feedback.receive({'reset': True}, 1)
        self.assertFalse(feedback.notes(1))

    def test_repeated_taps_restart_the_short_flash(self):
        feedback = MidiKeyFeedback(set())
        for t in (0, .1):
            feedback.receive(event(60), t)
            feedback.receive(event(60, False), t)
        self.assertEqual(feedback.notes(.2), {60})
        self.assertFalse(feedback.notes(.25))

    def test_every_supported_input_fits_followed_octave(self):
        for base in (36, 48, 60, 72, 84):
            for note in range(36, 97):
                actual = follow_base(note, base)
                self.assertTrue(actual <= note <= actual+12)
                if base <= note <= base+12:
                    self.assertEqual(actual, base)

    def test_raw_midi_poll_highlights_and_channel_panic_clears_only_its_keys(self):
        with TemporaryDirectory() as folder:
            fixture = PanelFixture(folder)
            try:
                app = Workshop.__new__(Workshop)
                app.active_midi_notes = set()
                app.octave = Variable(value='C4-C5')
                app.root_note = 60
                fixture.panel.on_note = app.midi_note
                fixture.connect()
                fixture.panel.poll()
                for status, note, velocity in ((0x90, 48, 90), (0x91, 52, 100)):
                    fixture.panel.runtime.submit_message(message(status, note, velocity))
                fixture.panel.runtime.render(1)
                self.assertTrue(fixture.panel.poll())
                self.assertEqual(keyboard_base(app.octave.get()), 48)
                self.assertEqual(app.root_note, 60)  # Display follow never transposes music.
                self.assertEqual(app.active_midi_notes, {(0,48), (1,52)})
                fixture.panel.runtime.submit_message(message(0xb0, 123, 0))
                fixture.panel.runtime.render(1);fixture.panel.poll()
                self.assertEqual(app.active_midi_notes, {(1,52)})
                fixture.panel.runtime.submit_message(message(0x91, 52, 0))
                fixture.panel.runtime.render(1);fixture.panel.poll()
                self.assertFalse(app.active_midi_notes)
                app.midi_note({'reset':True})
                self.assertFalse(app.midi_key_feedback.flashes)
            finally:
                fixture.close()

    def test_cyan_input_is_distinct_from_gold_selection_and_gray_safe_keys(self):
        canvas = Mock()
        canvas.winfo_width.return_value = 800
        canvas.winfo_height.return_value = 60
        draw_keys(canvas,60,60,{61,64},DuetSettings(),str,locked=True)
        keys = {int(call.kwargs['tags'][0].split(':')[1]):call.kwargs
                for call in canvas.create_rectangle.call_args_list}
        self.assertEqual(keys[60]['fill'], '#efc875')
        self.assertEqual(keys[64]['fill'], '#65e4df')
        self.assertIn('midi-active',keys[64]['tags'])
        self.assertNotIn('midi-active',keys[61]['tags'])
        self.assertEqual(keys[61]['fill'], '#393e3c')
