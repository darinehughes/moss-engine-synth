"""The stomp views edit existing settings, including preset recall and locks."""
from dataclasses import replace
from types import SimpleNamespace
import tkinter as tk
from unittest import TestCase
from unittest.mock import Mock
from synth_workshop.generative_pedals import GenerativePedals
from synth_workshop.generative_panel import GenerativePanel
from synth_workshop.duet_panel import DuetPanel
from synth_workshop.effects import FXSettings
from synth_workshop.generative import GenerativeSettings
from synth_workshop.duet import DuetSettings
from synth_workshop.pipeline import Pipeline


class GenerativePedalTests(TestCase):
    def setUp(self):
        self.root = tk.Tcl()
        self.live = SimpleNamespace(duet_settings=DuetSettings(), arp_on=False)
        self.change = Mock()
        self.gen = GenerativePanel(self.root, self.change, Mock(), on_awesome=Mock(),
            on_undo=Mock(), on_forget=Mock(), on_save_pipeline=Mock(), on_load_pipeline=Mock())
        self.band = DuetPanel(self.root, lambda s: setattr(self.live, 'duet_settings', s), Mock())
        self.view = GenerativePedals.__new__(GenerativePedals)
        self.view.app = SimpleNamespace(live=self.live, effects=SimpleNamespace(current=lambda:FXSettings()))
        self.view.gen, self.view.band = self.gen, self.band
        self.view.switches = {key:Mock() for key in ('band','notes','adaptive','predictive_fx')}
        self.view.hints = {key:tk.StringVar(self.root) for key in ('band','notes','fx')}
        self.view.freeze = Mock()
        self.view._states = {}

    def test_each_learning_switch_changes_only_its_field_and_roundtrips(self):
        before = GenerativeSettings(lock_delay=True, lock_tone=True, seed=84, surprise=.7)
        for switch, field in (('notes','predictive'),('adaptive','adaptive'),
                              ('predictive_fx','predictive_fx'),('freeze_learning','freeze_learning')):
            self.gen.apply(before, notify=False)
            self.view.toggle(switch)
            expected = replace(before, **{field:True})
            self.assertEqual(self.gen.current(), expected)
            self.change.assert_called_with(expected)
            from synth_workshop.song_garden_presets import song_garden_presets
            pipeline=replace(song_garden_presets()[0].pipeline, generative=expected)
            self.assertEqual(Pipeline.from_dict(pipeline.to_dict()), pipeline)
            self.view.toggle(switch)
            self.assertEqual(self.gen.current(), before)

    def test_band_bypass_preserves_role_instrument_meter_and_amounts(self):
        before=DuetSettings(enabled=True, behavior='Grow a song', mode='Chords & bass',
                            density=.73, adventure=.61, meter='3/4', continuation='Until Stop')
        self.band.apply(before);self.live.duet_settings=before
        self.view.toggle('band')
        self.assertEqual(self.live.duet_settings, replace(before,enabled=False))
        self.view.toggle('band')
        self.assertEqual(self.live.duet_settings, before)

    def test_engaging_zero_company_invites_an_audible_partner(self):
        self.band.apply(DuetSettings(density=0))
        self.view.toggle('band')
        self.assertTrue(self.live.duet_settings.enabled)
        self.assertEqual(self.live.duet_settings.density, .55)

    def test_preset_recall_updates_leds_without_writing_back(self):
        self.gen.apply(GenerativeSettings(predictive_fx=True, freeze_learning=True), notify=False)
        self.live.duet_settings=DuetSettings(enabled=True)
        self.change.reset_mock()
        self.view.refresh()
        self.assertEqual(self.view._states, dict(band=True,notes=False,adaptive=False,predictive_fx=True))
        self.change.assert_not_called()
        self.view.freeze.configure.assert_called_with(text='Resume learning')

    def test_prediction_reports_when_there_is_no_arp_or_band_to_play_it(self):
        self.gen.apply(GenerativeSettings(predictive=True), notify=False)
        self.view.refresh()
        self.assertIn('Arp off',self.view.hints['notes'].get())
        self.live.arp_on=True;self.view.refresh()
        self.assertIn('predictive arp',self.view.hints['notes'].get())

    def test_high_contrast_uses_readable_shared_control_palette(self):
        for index in (5,6,8):
            colors=self.view.palette(index,True)
            self.assertEqual(colors['panel'],'#000000')
            self.assertEqual(colors['text'],'#ffffff')
