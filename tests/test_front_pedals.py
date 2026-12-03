"""Basic controls share the actual rack and preserve a complete saved sound."""
import tkinter as tk
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock
from synth_workshop.effects_panel import EffectsPanel
from synth_workshop.effects import FXSettings
from synth_workshop.front_pedals import FrontPedals, PEDALS
from synth_workshop.fx_pedal import WET_FIELDS


class FrontPedalTests(TestCase):
    def setUp(self):
        self.root = tk.Tcl()  # No Tk window and no audio devices.
        self.changed = Mock()
        self.panel = EffectsPanel(self.root, self.changed, Mock())
        self.front = FrontPedals.__new__(FrontPedals)
        self.front.panel = self.panel
        self.front.improv = Mock()
        self.front.rack_button = Mock()
        self.front.switches = {index: Mock() for index, *_ in PEDALS}
        self.front._active = {}
        self.panel.front = self.front
        self.panel.apply(FXSettings(enabled=True, reverb=.42, bloom=.4, delay=.28, comp_mix=1))

    def test_bypass_and_reenable_preserve_all_rack_settings(self):
        before = self.panel.current()
        self.front.toggle_rack()
        self.assertEqual(self.panel.current(), replace(before, enabled=False))
        self.assertFalse(any(self.front._active.values()))
        self.front.toggle_rack()
        self.assertEqual(self.panel.current(), before)
        self.changed.assert_called_with(before)

    def test_space_footswitch_restores_all_atmosphere_components(self):
        before = self.panel.current()
        self.panel.toggle_box(3)
        self.assertTrue(all(getattr(self.panel.current(), field) == 0 for field in WET_FIELDS[3]))
        self.assertFalse(self.front._active[3])
        self.panel.toggle_box(3)
        self.assertEqual(self.panel.current(), before)
        self.assertTrue(self.front._active[3])

    def test_compressor_gesture_engages_bypassed_compressor_and_rack(self):
        self.panel.toggle_box(4)
        self.front.toggle_rack()
        self.panel.values['comp_threshold_db'].set(-31)
        self.front.adjusted(4)
        result = self.panel.current()
        self.assertTrue(result.enabled and self.front._active[4])
        self.assertEqual(result.comp_mix, 1)
        self.assertEqual(result.comp_threshold_db, -31)
        self.changed.assert_called_with(result)

    def test_preset_recall_updates_front_switches_without_feedback_changes(self):
        preset = FXSettings(enabled=True, delay=.2, chorus_mix=.8, cathedral_mix=.6)
        self.changed.reset_mock()
        self.panel.apply(preset)
        self.changed.assert_called_once_with(preset)
        self.assertTrue(self.front._active[2] and self.front._active[5] and self.front._active[7])
        self.assertFalse(self.front._active[0])
