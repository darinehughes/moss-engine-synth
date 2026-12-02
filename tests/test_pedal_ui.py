"""Pedal drawing/input tests with no Tk windows, playback or native devices."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from synth_workshop import pedal_ui


COLORS = dict(bg='#14231d', panel='#20372b', inset='#0e1914', text='#f2eedc', muted='#b7c7b3',
              accent='#c2d98c', hover='#364e35', border='#455e43')


class Variable:
    def __init__(self, value):
        self.value, self.traces = value, []

    def get(self):
        return self.value

    def set(self, value):
        self.value = value
        for callback in self.traces:
            callback()

    def trace_add(self, kind, callback):
        self.traces.append(callback)
        return 'trace'


class FakeWidget:
    def __init__(self, parent=None, **options):
        self.options, self.bindings, self.operations = options, {}, []
        self.focused = False

    def bind(self, name, callback):
        self.bindings[name] = callback

    def configure(self, **options):
        self.options.update(options)

    def winfo_width(self):
        return self.options.get('width', 150)

    def grid(self, **options):
        self.layout = options

    def focus_set(self):
        self.focused = True

    def __getattr__(self, name):
        if name.startswith('create_') or name in ('delete', 'coords', 'itemconfigure', 'tag_lower'):
            def record(*args, **kwargs):
                self.operations.append((name, args, kwargs))
                return len(self.operations)
            return record
        raise AttributeError(name)


class PedalWidgetTests(unittest.TestCase):
    def setUp(self):
        self.canvas = patch.object(pedal_ui.tk, 'Canvas', FakeWidget)
        self.button = patch.object(pedal_ui.tk, 'Button', FakeWidget)
        self.canvas.start()
        self.button.start()
        self.addCleanup(self.canvas.stop)
        self.addCleanup(self.button.stop)

    def dial(self):
        value, callback = Variable(.35), Mock()
        dial = pedal_ui.RotaryDial(object(), 'Space', 'Reverb mix', value, 0, .65, .35,
                                  callback, COLORS, lambda number: f'{number:.0%}')
        return dial, value, callback

    def test_construction_and_external_value_changes_only_redraw(self):
        dial, value, callback = self.dial()
        callback.assert_not_called()
        value.set(.612345)
        self.assertEqual(value.get(), .612345)
        callback.assert_not_called()
        self.assertTrue(any(op[0] == 'create_text' and op[2].get('text') == '61%'
                            for op in dial.canvas.operations))
        self.assertEqual(dial.canvas.options['takefocus'], 1)
        self.assertIn('<Up>', dial.canvas.bindings)
        self.assertIn('<Down>', dial.canvas.bindings)

    def test_vertical_drag_is_bounded_and_preserves_fractional_value(self):
        dial, value, callback = self.dial()
        dial._press(SimpleNamespace(y=100))
        self.assertTrue(dial.canvas.focused)
        dial._drag(SimpleNamespace(y=86))
        self.assertAlmostEqual(value.get(), .415)
        callback.assert_called_once_with(value.get())
        dial._drag(SimpleNamespace(y=-1000))
        self.assertEqual(value.get(), .65)
        dial._drag(SimpleNamespace(y=1000))
        self.assertEqual(value.get(), 0)

    def test_keyboard_and_reset_edit_but_wheel_is_left_for_page_scrolling(self):
        dial, value, callback = self.dial()
        dial.canvas.bindings['<Up>'](None)
        self.assertAlmostEqual(value.get(), .3565)
        self.assertNotIn('<MouseWheel>',dial.canvas.bindings)
        dial.canvas.bindings['<Down>'](None)
        self.assertAlmostEqual(value.get(), .35)
        dial.canvas.bindings['<Home>'](None)
        self.assertEqual(value.get(), 0)
        dial.canvas.bindings['<End>'](None)
        self.assertEqual(value.get(), .65)
        dial.canvas.bindings['<Double-Button-1>'](None)
        self.assertEqual(value.get(), .35)
        self.assertEqual(callback.call_count, 5)

    def test_same_value_gesture_still_notifies_to_enable_bypassed_effect(self):
        dial, value, callback = self.dial()
        dial.set_user_value(.35)
        callback.assert_called_once_with(.35)
        self.assertEqual(value.get(), .35)

    def test_theme_and_focus_redraw_do_not_change_sound(self):
        dial, value, callback = self.dial()
        dial.set_theme(dict(COLORS, accent='#e5bd72'))
        dial.canvas.bindings['<FocusIn>'](None)
        self.assertTrue(dial._focused)
        dial.canvas.bindings['<FocusOut>'](None)
        self.assertFalse(dial._focused)
        self.assertEqual(value.get(), .35)
        callback.assert_not_called()

    def test_footswitch_is_a_named_focusable_button_with_explicit_command(self):
        callback = Mock()
        switch = pedal_ui.PedalSwitch(object(), 'MAKE AWESOME', callback, COLORS, primary=True, width=250)
        self.assertEqual(switch.button.options['text'], 'MAKE AWESOME')
        self.assertTrue(switch.button.options['takefocus'])
        callback.assert_not_called()
        switch.configure(text='Original FX', state='disabled', active=True)
        self.assertTrue(switch.active)
        self.assertEqual(switch.button.options['state'], 'disabled')
        switch.set_theme(dict(COLORS, accent='#8ce1de'))
        callback.assert_not_called()
        switch.button.options['command']()
        callback.assert_called_once_with()

    def test_motion_only_updates_existing_art_and_never_changes_audio_controls(self):
        dial,value,callback=self.dial()
        c=dial.canvas
        c.winfo_viewable=lambda:True
        c.winfo_rooty=lambda:100
        c.winfo_height=lambda:154
        c.winfo_toplevel=lambda:SimpleNamespace(winfo_rooty=lambda:0,winfo_height=lambda:900)
        c.operations.clear()
        dial.animate(10,playing=True)
        dial.animate(10.2,playing=True)
        self.assertTrue(dial._animation_visible)
        self.assertEqual(value.get(),.35);callback.assert_not_called()
        self.assertTrue(all(op[0]=='itemconfigure' for op in c.operations))
        dial.animate(10.3,playing=True,motion=False)
        self.assertFalse(dial._animation_visible)
        c.operations.clear();c.winfo_rooty=lambda:1200
        dial.animate(11,playing=True)
        self.assertFalse(c.operations)


if __name__ == '__main__':
    unittest.main()
