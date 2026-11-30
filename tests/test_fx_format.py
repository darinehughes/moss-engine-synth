"""Versioned effect recall through files and editor callbacks; no Tk windows."""
from dataclasses import asdict, replace
import json
from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

from synth_workshop.effects import FXSettings
from synth_workshop.fx_format import decode_effects
from synth_workshop.effects_panel import EffectsPanel, ROWS


def legacy(settings):
    result = asdict(settings)
    result.pop('stereo_spread')
    result.pop('echo_pattern')
    return result


class EffectFormatTests(unittest.TestCase):
    def test_legacy_recall_adds_only_inactive_stereo_defaults_without_mutation(self):
        expected = FXSettings(enabled=True, feedback=.57, delay_ms=734, reverb=.16)
        before = legacy(expected)
        original = dict(before)
        self.assertEqual(decode_effects(before, 1), expected)
        self.assertEqual(before, original)

    def test_version_two_round_trips_complete_stereo_controls(self):
        for name in ('pingpong', 'cascade', 'orbit'):
            value = FXSettings(enabled=True, stereo_spread=.83, echo_pattern=name)
            self.assertEqual(decode_effects(asdict(value), 2), value)

    def test_versions_and_complete_parameter_sets_are_strict(self):
        complete = asdict(FXSettings())
        old = legacy(FXSettings())
        for version in (0, 3, True, '2', None):
            with self.subTest(version=version), self.assertRaises(ValueError):
                decode_effects(complete, version)
        cases = [(complete, 1), (old, 2), (dict(old, extra=1), 1),
                 ({key: value for key, value in old.items() if key != 'feedback'}, 1),
                 (dict(complete, extra=1), 2), (None, 2)]
        for data, version in cases:
            with self.subTest(data=data, version=version), self.assertRaises(ValueError):
                decode_effects(data, version)

    def test_new_values_validate_instead_of_falling_back(self):
        for changes in ({'stereo_spread': 1.01}, {'stereo_spread': float('nan')},
                        {'stereo_spread': True}, {'echo_pattern': 'unknown'},
                        {'echo_pattern': 1}, {'echo_pattern': ['orbit']}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                decode_effects(dict(asdict(FXSettings()), **changes), 2)


class EffectEditorFileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'my-effects.json'
        self.changed, self.status = Mock(), Mock()
        self.panel = EffectsPanel(tk.Tcl(), self.changed, self.status)
        self.panel.labels = {name: Mock() for name, *_ in ROWS}
        self.panel.loading = False

    def test_new_pattern_survives_editor_save_and_load(self):
        sound = FXSettings(enabled=True, stereo_spread=.92, echo_pattern='orbit', delay=.47)
        self.panel.apply(sound)
        self.changed.assert_called_with(sound)
        with patch('synth_workshop.effects_panel.filedialog.asksaveasfilename', return_value=str(self.path)):
            self.panel.save()
        document = json.loads(self.path.read_text())
        self.assertEqual(document['schema_version'], 2)
        self.assertEqual(document['effects'], asdict(sound))
        self.panel.apply(FXSettings())
        with patch('synth_workshop.effects_panel.filedialog.askopenfilename', return_value=str(self.path)):
            self.panel.load()
        self.assertEqual(self.panel.current(), sound)
        self.changed.assert_called_with(sound)

    def test_loading_legacy_file_restores_classic_echo_and_invalid_file_preserves_current(self):
        original = FXSettings(enabled=True, delay=.39, feedback=.24)
        self.path.write_text(json.dumps({'schema_version': 1, 'effects': legacy(original)}))
        self.panel.apply(replace(original, stereo_spread=1, echo_pattern='cascade'))
        with patch('synth_workshop.effects_panel.filedialog.askopenfilename', return_value=str(self.path)):
            self.panel.load()
            self.assertEqual(self.panel.current(), original)
            self.path.write_text(json.dumps({'schema_version': 2, 'effects': legacy(original)}))
            self.changed.reset_mock()
            self.panel.load()
        self.changed.assert_not_called()
        self.assertEqual(self.panel.current(), original)
        self.assertIn('Could not load effects', self.status.call_args.args[0])


if __name__ == '__main__':
    unittest.main()
