"""Safe keys cover input before the band, recorder, and arp; no hardware."""
from unittest import TestCase
from unittest.mock import Mock
from dataclasses import replace
from types import SimpleNamespace
from test_midi_runtime import create,message
from synth_workshop.duet import DuetSettings,SCALES
from synth_workshop.midi_runtime import ArpSettings
from synth_workshop.ui import Workshop
from synth_workshop.keyboard_guide import draw_keys,legend


class SafeKeyTests(TestCase):
    def test_all_harmonies_filter_note_ons_before_observation(self):
        for key in range(12):
            for scale,intervals in SCALES.items():
                runtime,synth=create();runtime._on_note=Mock()
                runtime.set_scale_guard(True);runtime.set_duet(DuetSettings(key=key,scale=scale))
                for note in range(60,72):runtime.submit_message(message(0x92,note,95))
                runtime.render(1)
                expected={n for n in range(60,72) if (n-key)%12 in intervals}
                self.assertEqual(synth.active,{(2,n) for n in expected})
                self.assertEqual({call.args[0] for call in runtime._on_note.call_args_list},expected)
                self.assertEqual({n['note'] for n in runtime.poll_notifications() if n['type']=='note'},expected)

    def test_guard_off_restores_original_pitches_without_quantizing(self):
        runtime,synth=create();runtime.set_scale_guard(True)
        runtime.submit_message(message(0x90,61,100));runtime.render(1)
        self.assertFalse(synth.active)
        runtime.set_scale_guard(False);runtime.submit_message(message(0x90,61,100));runtime.render(1)
        self.assertEqual(synth.active,{(0,61)})

    def test_note_offs_sustain_and_stop_survive_guard_and_key_changes(self):
        runtime,synth=create();runtime.set_scale_guard(True)
        runtime.submit_message(message(0xb0,64,127));runtime.submit_message(message(0x90,64,90))
        runtime.submit_message(message(0x80,64));runtime.render(1)
        self.assertIn((0,64),runtime._sustained)
        runtime.set_duet(DuetSettings(scale='Minor'));runtime.render(1)
        self.assertFalse(runtime._sustained);self.assertFalse(synth.active)
        runtime.submit_message(message(0x90,64,0));runtime.submit_message(message(0xb0,64,0))
        runtime.panic();runtime.render(1);self.assertTrue(runtime.scale_guard)
        runtime.submit_message(message(0x90,63,90));runtime.render(1)
        self.assertEqual(synth.active,{(0,63)})

    def test_guard_configuration_is_preserved_by_idle_stop(self):
        runtime,synth=create();runtime.set_scale_guard(True);runtime.panic();runtime.render(1)
        runtime.submit_message(message(0x90,61,90));runtime.render(1)
        self.assertFalse(synth.active);self.assertTrue(runtime.scale_guard)
        with self.assertRaises(ValueError):runtime.set_scale_guard('On')

    def test_latched_arp_and_screen_preview_cannot_seed_forbidden_notes(self):
        runtime,synth=create();runtime.set_scale_guard(True)
        runtime.set_arp(ArpSettings(enabled=True,latch=True))
        runtime.submit_message(message(0x90,61,90));runtime.set_preview_notes([61])
        runtime.render(1000);self.assertFalse(synth.active);self.assertFalse(runtime._effective())
        runtime.submit_message(message(0x90,64,90));runtime.render(1000)
        self.assertTrue(runtime._latched)
        runtime.set_duet(DuetSettings(scale='Minor'));runtime.render(1000)
        self.assertFalse(runtime._effective());self.assertFalse(runtime._latched)
        self.assertFalse(synth.active)

    def test_mode_change_releases_forbidden_held_notes_but_keeps_good_notes(self):
        runtime,synth=create()
        for n in (60,61):runtime.submit_message(message(0x90,n,90))
        runtime.render(1);runtime.set_scale_guard(True);runtime.render(1)
        self.assertEqual(synth.active,{(0,60)})
        self.assertEqual(set(runtime._physical),{(0,60)})
        runtime.submit_message(message(0x80,61));runtime.submit_message(message(0x80,60));runtime.render(1)
        self.assertFalse(synth.active)

    def app(self):
        app=Workshop.__new__(Workshop);app.basic_mode=True
        app.live=SimpleNamespace(duet_settings=DuetSettings())
        app.status=Mock();app.root_note=60;app.note_text=Mock();app.draw_keyboard=Mock()
        return app

    def test_gray_click_does_not_change_root_or_play_and_enter_is_guarded(self):
        app=self.app();app.keyboard=Mock();app.keyboard.find_overlapping.return_value=[1]
        app.keyboard.gettags.return_value=('note:61','outside-scale');app.play=Mock()
        app.click_key(SimpleNamespace(x=1,y=1));app.play.assert_not_called();self.assertEqual(app.root_note,60)
        app.basic_mode=False;app.click_key(SimpleNamespace(x=1,y=1))
        app.play.assert_called_once();self.assertEqual(app.root_note,61)
        app.basic_mode=True;Workshop.play(app)  # Returns before any render/device access.
        app.status.set.assert_called_with('Safe keys: play a bright key. Advanced opens every note.')

    def test_arrows_skip_gray_keys_and_locked_selection_stays_gray(self):
        app=self.app();app.octave=Mock();app.octave.get.return_value='C4-C5'
        app.keyboard_select(1);self.assertEqual(app.root_note,62)
        canvas=Mock();canvas.winfo_width.return_value=1000;canvas.winfo_height.return_value=60
        draw_keys(canvas,60,61,{61},DuetSettings(),str,locked=True)
        call=next(c for c in canvas.create_rectangle.call_args_list if 'note:61' in c.kwargs['tags'])
        self.assertEqual(call.kwargs['fill'],'#393e3c');self.assertIn('Safe keys ON',legend(DuetSettings(),locked=True))
