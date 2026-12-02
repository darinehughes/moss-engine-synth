from synth_workshop.fx_format import _LOAFIAN_DEFAULTS
from synth_workshop.fx_format import _PLAYFUL_DEFAULTS, _AMBIENT_DEFAULTS
"""Versioned effect recall through files and editor callbacks; no Tk windows."""
from dataclasses import asdict, replace
import json
from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

from synth_workshop.effects import FXSettings
from synth_workshop.fx_format import decode_effects, _PEDAL_DEFAULTS, _COMP_DEFAULTS, _DREAM_DEFAULTS
from synth_workshop.effects_panel import EffectsPanel, ROWS


def legacy(settings, version=1):
    result = asdict(settings)
    for field in _PEDAL_DEFAULTS | _COMP_DEFAULTS | (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)):
        result.pop(field)
    for field in ('bloom', 'drift', 'mist'):
        result.pop(field)
    if version == 1:
        result.pop('stereo_spread')
        result.pop('echo_pattern')
    return result


class EffectFormatTests(unittest.TestCase):
    def test_version_one_adds_only_neutral_stereo_and_atmosphere_without_mutation(self):
        expected = FXSettings(enabled=True, feedback=.57, delay_ms=734, reverb=.16)
        before = legacy(expected)
        original = dict(before)
        self.assertEqual(decode_effects(before, 1), expected)
        self.assertEqual(before, original)

    def test_version_two_keeps_stereo_controls_and_adds_neutral_atmosphere(self):
        for name in ('pingpong', 'cascade', 'orbit'):
            value = FXSettings(enabled=True, stereo_spread=.83, echo_pattern=name)
            before = legacy(value, 2)
            original = dict(before)
            self.assertEqual(decode_effects(before, 2), value)
            self.assertEqual(before, original)

    def test_version_three_round_trips_complete_atmosphere_controls(self):
        value = FXSettings(enabled=True, stereo_spread=.83, echo_pattern='orbit',
                           bloom=.72, drift=.64, mist=.27)
        self.assertEqual(decode_effects({k:v for k,v in asdict(value).items() if k not in (_PEDAL_DEFAULTS | _COMP_DEFAULTS | (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)))}, 3), value)

    def test_versions_and_complete_parameter_sets_are_strict(self):
        complete = asdict(FXSettings())
        old, stereo = legacy(FXSettings()), legacy(FXSettings(), 2)
        for version in (0, 10, True, '3', None):
            with self.subTest(version=version), self.assertRaises(ValueError):
                decode_effects(complete, version)
        cases = [(complete, 1), (complete, 2), (old, 2), (old, 3), (stereo, 3),
                 (dict(old, extra=1), 1), (dict(old, bloom=0), 1), (dict(stereo, mist=0), 2),
                 ({key: value for key, value in old.items() if key != 'feedback'}, 1),
                 ({key: value for key, value in stereo.items() if key != 'echo_pattern'}, 2),
                 (dict(complete, extra=1), 9), (None, 9)]
        cases.extend(({key: value for key, value in complete.items() if key != field}, 9)
                     for field in ('bloom', 'drift', 'mist'))
        for data, version in cases:
            with self.subTest(data=data, version=version), self.assertRaises(ValueError):
                decode_effects(data, version)

    def test_new_values_validate_instead_of_falling_back(self):
        for changes in ({'stereo_spread': 1.01}, {'stereo_spread': float('nan')},
                        {'stereo_spread': True}, {'echo_pattern': 'unknown'},
                        {'echo_pattern': 1}, {'echo_pattern': ['orbit']}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                decode_effects(dict(asdict(FXSettings()), **changes), 9)
        for field in ('bloom', 'drift', 'mist'):
            for value in (-.01, 1.01, float('nan'), float('inf'), True, None, '0.5'):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    decode_effects(dict(asdict(FXSettings()), **{field: value}), 9)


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
        sound = FXSettings(enabled=True, stereo_spread=.92, echo_pattern='orbit', delay=.47,
                           bloom=.73, drift=.59, mist=.24, fuzz_mix=.81, fuzz_drive=.63,
                           fuzz_tone_hz=1900, fuzz_level_db=-12, tremolo_depth=.7, tremolo_hz=2.4,
                           tremolo_stereo=.8, delay_right_ratio=1.5, delay_crossfeed=.4, delay_duck=.6,
                           reverse=.65, prism=.82)
        self.panel.apply(sound)
        self.changed.assert_called_with(sound)
        with patch('synth_workshop.effects_panel.filedialog.asksaveasfilename', return_value=str(self.path)):
            self.panel.save()
        document = json.loads(self.path.read_text())
        self.assertEqual(document['schema_version'], 9)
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

    def test_loading_v2_file_clears_atmosphere_but_keeps_stereo_echo(self):
        original = FXSettings(enabled=True, stereo_spread=.8, echo_pattern='cascade', delay=.39)
        self.path.write_text(json.dumps({'schema_version': 2, 'effects': legacy(original, 2)}))
        self.panel.apply(replace(original, bloom=1, drift=1, mist=1))
        with patch('synth_workshop.effects_panel.filedialog.askopenfilename', return_value=str(self.path)):
            self.panel.load()
        self.assertEqual(self.panel.current(), original)
        self.changed.assert_called_with(original)


if __name__ == '__main__':
    unittest.main()
