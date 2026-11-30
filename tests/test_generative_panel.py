"""Generative panel integration through fake Tk widgets; no windows or audio."""
from contextlib import ExitStack
from dataclasses import asdict, replace
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from synth_workshop import generative_panel as panel_module
from synth_workshop.generative import GenerativeSettings


class Variable:
    def __init__(self, master=None, value=None):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class Widget:
    created = []

    def __init__(self, parent=None, **options):
        self.parent, self.options = parent, options
        self.bindings, self.layout = {}, {}
        self.created.append(self)

    def configure(self, **options):
        self.options.update(options)

    def grid(self, **options):
        self.layout = options

    def pack(self, **options):
        self.layout = options

    def columnconfigure(self, *args, **kwargs):
        pass

    def bind(self, event, callback):
        self.bindings[event] = callback

    def invoke(self):
        if self.options.get('state') != 'disabled':
            callback = self.options.get('command')
            if callback:
                callback()


class Scale(Widget):
    def __init__(self, parent=None, **options):
        super().__init__(parent, **options)
        # A native scale may notify while being configured; build must suppress it.
        if options.get('command'):
            options['command']('0')


class GenerativePanelTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        Widget.created = []
        for name in ('StringVar', 'DoubleVar'):
            self.stack.enter_context(patch.object(panel_module.tk, name, Variable))
        for name in ('Frame', 'Label', 'Combobox', 'Button'):
            self.stack.enter_context(patch.object(panel_module.ttk, name, Widget))
        self.stack.enter_context(patch.object(panel_module.ttk, 'Scale', Scale))
        self.callbacks = {name: Mock() for name in ('change', 'status', 'awesome', 'undo', 'forget', 'save', 'load')}
        self.panel = panel_module.GenerativePanel(object(), self.callbacks['change'], self.callbacks['status'],
            on_awesome=self.callbacks['awesome'], on_undo=self.callbacks['undo'],
            on_forget=self.callbacks['forget'], on_save_pipeline=self.callbacks['save'],
            on_load_pipeline=self.callbacks['load'])

    def assert_no_actions(self):
        for callback in self.callbacks.values():
            callback.assert_not_called()

    def test_defaults_are_off_and_build_has_no_side_effects(self):
        self.assertEqual(self.panel.current(), GenerativeSettings())
        self.assertFalse(self.panel.current().adaptive)
        self.assertFalse(self.panel.current().predictive)
        self.assert_no_actions()
        self.panel.build(object())
        self.assert_no_actions()
        self.assertEqual(self.panel.undo_button.options['state'], 'disabled')
        combos = [widget for widget in Widget.created if 'textvariable' in widget.options and 'values' in widget.options]
        self.assertEqual(len(combos), 8)
        for combo in combos:
            self.assertEqual(combo.options['values'], ('Off', 'On'))
            self.assertEqual(combo.options['state'], 'readonly')
        scales = [widget for widget in Widget.created if isinstance(widget, Scale)]
        self.assertEqual(len(scales), 3)
        for scale in scales:
            self.assertEqual((scale.options['from_'], scale.options['to']), (0, 1))
        headings = [widget.options.get('text', '') for widget in Widget.created]
        self.assertTrue(any('notes you hold' in text for text in headings))
        self.assertTrue(any('base values' in text for text in headings))
        self.assertTrue(any('keep playing' in text for text in headings))

    def test_embedded_editor_omits_duplicate_primary_actions(self):
        self.panel.build(object(), show_actions=False)
        self.assertEqual(set(self.panel.buttons), {'forget'})
        self.panel.set_undo_available(True)
        self.panel.set_awesome_state('A chosen sound', available=True)
        self.assertIsNone(self.panel.undo_button)
        self.assert_no_actions()

    def test_comparison_control_and_recipe_text_survive_learning_status_updates(self):
        callback = Mock()
        self.panel.on_compare = callback
        self.panel.build(object())
        compare = self.panel.buttons['compare']
        compare.invoke()
        callback.assert_not_called()
        self.panel.set_awesome_state('Moss Bloom: long warm reverb', available=True)
        compare.invoke()
        callback.assert_called_once()
        self.panel.update_status({'notes_seen': 12, 'transitions': 8})
        self.assertEqual(self.panel.awesome_status.get(), 'Moss Bloom: long warm reverb')
        self.panel.set_awesome_state('Original settings', available=True, original=True)
        self.assertEqual(compare.options['text'], 'Hear awesome')
        self.panel.set_awesome_state('Your current sound')
        self.assertEqual(compare.options['state'], 'disabled')

    def test_apply_round_trip_is_silent_when_requested_before_or_after_build(self):
        settings = GenerativeSettings(adaptive=True, predictive=True, fx_influence=.35,
            arp_influence=.82, surprise=.19, freeze_learning=True, lock_reverb=True,
            lock_delay=False, lock_tone=True, lock_feedback=True, seed=808)
        self.panel.apply(settings, notify=False)
        self.assertEqual(self.panel.current(), settings)
        self.panel.build(object(), row=8)
        self.assertEqual(self.panel.current(), settings)
        self.assertEqual(self.panel.labels['fx_influence'].options['text'], '35%')
        self.assertEqual(self.panel.labels['arp_influence'].options['text'], '82%')
        self.assert_no_actions()
        other = replace(settings, adaptive=False, surprise=.6, seed=909)
        self.panel.apply(other, notify=False)
        self.assertEqual(asdict(self.panel.current()), asdict(other))
        self.assert_no_actions()

    def test_apply_notifies_once_with_validated_settings(self):
        self.panel.build(object())
        settings = replace(GenerativeSettings(), adaptive=True, fx_influence=.55, seed=732)
        self.panel.apply(settings)
        self.callbacks['change'].assert_called_once_with(settings)
        for name in ('awesome', 'undo', 'forget', 'save', 'load'):
            self.callbacks[name].assert_not_called()

    def test_widget_changes_emit_settings_and_preserve_hidden_seed(self):
        self.panel.apply(replace(GenerativeSettings(), seed=999), notify=False)
        self.panel.build(object())
        self.panel.toggles['adaptive'].set('On')
        combo = next(widget for widget in Widget.created
                     if widget.options.get('textvariable') is self.panel.toggles['adaptive'])
        combo.bindings['<<ComboboxSelected>>'](None)
        self.assertTrue(self.callbacks['change'].call_args.args[0].adaptive)
        self.panel.values['fx_influence'].set(.67)
        scale = next(widget for widget in Widget.created
                     if widget.options.get('variable') is self.panel.values['fx_influence'])
        scale.options['command']('0.67')
        self.assertEqual(self.callbacks['change'].call_count, 2)
        settings = self.callbacks['change'].call_args.args[0]
        self.assertEqual(settings.fx_influence, .67)
        self.assertEqual(settings.seed, 999)
        self.assertEqual(self.panel.labels['fx_influence'].options['text'], '67%')

    def test_invalid_values_rejected_and_change_reports_without_callback(self):
        for value in (-.1, 1.1, float('nan'), float('inf')):
            with self.subTest(value=value):
                self.panel.values['surprise'].set(value)
                with self.assertRaises(ValueError):
                    self.panel.current()
                self.panel.changed()
        self.callbacks['change'].assert_not_called()
        self.assertEqual(self.callbacks['status'].call_count, 4)
        self.panel.values['surprise'].set(.2)
        self.panel.toggles['predictive'].set('maybe')
        with self.assertRaisesRegex(ValueError, 'Off or On'):
            self.panel.current()
        self.panel.toggles['predictive'].set('Off')
        self.panel.seed = 'invalid'
        with self.assertRaises(ValueError):
            self.panel.current()

    def test_invalid_apply_does_not_partially_change_controls(self):
        before = self.panel.current()
        invalid = replace(before, adaptive=True)
        object.__setattr__(invalid, 'surprise', 8)
        with self.assertRaises(ValueError):
            self.panel.apply(invalid)
        self.assertEqual(self.panel.current(), before)
        with self.assertRaises(TypeError):
            self.panel.apply(asdict(before))
        self.assert_no_actions()

    def test_actions_route_to_owner_and_undo_requires_availability(self):
        self.panel.build(object())
        for name in ('awesome', 'forget', 'save', 'load'):
            self.panel.buttons[name].invoke()
            self.callbacks[name].assert_called_once_with()
        self.panel.buttons['undo'].invoke()
        self.panel._undo()
        self.callbacks['undo'].assert_not_called()
        self.panel.set_undo_available(True)
        self.assertEqual(self.panel.undo_button.options['state'], 'normal')
        self.panel.buttons['undo'].invoke()
        self.callbacks['undo'].assert_called_once_with()
        self.panel.set_undo_available(False)
        self.assertEqual(self.panel.undo_button.options['state'], 'disabled')
        self.panel.buttons['undo'].invoke()
        self.callbacks['undo'].assert_called_once_with()
        self.callbacks['change'].assert_not_called()

    def test_undo_availability_before_build_is_preserved_without_action(self):
        self.panel.set_undo_available(True)
        self.panel.build(object())
        self.assertEqual(self.panel.undo_button.options['state'], 'normal')
        self.assert_no_actions()

    def test_status_separates_learning_activity_and_effective_values(self):
        settings = replace(GenerativeSettings(), adaptive=True, freeze_learning=True)
        snapshot = SimpleNamespace(notes_seen=19, transitions=7, confidence=.64,
            activity_label='flowing', settings=settings,
            effective_fx=SimpleNamespace(enabled=True, reverb=.24, delay=.18, delay_ms=375,
                                         tone_hz=3400, feedback=.32))
        before = self.panel.current()
        self.panel.update_status(snapshot)
        self.assertIn('Learning paused', self.panel.status.get())
        self.assertIn('Observed notes 19', self.panel.status.get())
        self.assertIn('Learned steps 7', self.panel.status.get())
        self.assertIn('Learning depth 64%', self.panel.status.get())
        self.assertIn('flowing', self.panel.status.get())
        self.assertIn('reverb 24%', self.panel.effective_status.get())
        self.assertIn('delay 18% at 375 ms', self.panel.effective_status.get())
        self.assertIn('tone 3400 Hz', self.panel.effective_status.get())
        self.assertIn('feedback 32%', self.panel.effective_status.get())
        self.assertEqual(self.panel.current(), before)
        self.assert_no_actions()

    def test_status_accepts_dict_and_handles_partial_or_nonfinite_snapshots(self):
        self.panel.update_status({'notes_seen': 3, 'transitions': 0, 'confidence': float('nan'),
                                  'activity_label': 'Play a few notes', 'effective_fx': {'enabled': False}})
        self.assertIn('Observed notes 3', self.panel.status.get())
        self.assertIn('Learning depth 0%', self.panel.status.get())
        self.assertIn('Learning off', self.panel.status.get())
        self.assertIn('bypassed', self.panel.effective_status.get())
        previous = self.panel.status.get()
        self.panel.update_status(None)
        self.assertEqual(self.panel.status.get(), previous)
        self.panel.update_status({})
        self.assertIn('Waiting for notes', self.panel.status.get())
        self.assertIn('appear here', self.panel.effective_status.get())
        self.assert_no_actions()

    def test_learning_status_distinguishes_off_enabled_and_frozen(self):
        for settings, text in (
            (GenerativeSettings(), 'Learning off'),
            (GenerativeSettings(freeze_learning=True), 'Learning off'),
            (GenerativeSettings(predictive=True), 'Learning as you play'),
            (GenerativeSettings(adaptive=True, freeze_learning=True), 'Learning paused'),
        ):
            self.panel.update_status({'settings': settings})
            self.assertTrue(self.panel.status.get().startswith(text))


if __name__ == '__main__':
    unittest.main()
