from synth_workshop.fx_format import _LOAFIAN_DEFAULTS
from synth_workshop.fx_format import _PLAYFUL_DEFAULTS, _AMBIENT_DEFAULTS
from synth_workshop.fx_format import _PEDAL_DEFAULTS, _COMP_DEFAULTS, _DREAM_DEFAULTS
"""Pipeline persistence and Workshop actions without devices, windows or workers."""
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, Mock, patch

import numpy as np
from synth_workshop import live_panel as live_module, pipeline as pipeline_module, ui as ui_module
from synth_workshop.effects import FXSettings
from synth_workshop.generative import GenerativeController, GenerativeSettings
from synth_workshop.generative_panel import GenerativePanel
from synth_workshop.midi_runtime import ArpSettings
from synth_workshop.performance import EffectPerformance
from synth_workshop.pipeline import Pipeline, load_pipeline, save_pipeline
from synth_workshop.presets import factory
from test_live_panel import PanelFixture, Variable, message


def learned_model():
    controller = GenerativeController(GenerativeSettings(predictive=True, seed=812), threaded=False)
    try:
        for index, note in enumerate((60, 64, 67, 62, 65, 69, 60, 64, 67, 62, 65, 69)):
            controller.observe(note, 70 + index, index * 15000)
        controller.process_pending()
        return controller.export_model()
    finally:
        controller.close()


def complete_pipeline():
    return Pipeline('A remembered coastal space',
        factory('pad').changed(name='A soft pad', attack_ms=2100, decay=1.7, brightness=.74,
                               mallet=.8, room=.42, output_db=-25.5),
        FXSettings(enabled=True, reverb=.41, delay=.28, delay_ms=412, feedback=.39,
                   tone_hz=3700, noise_cut_db=-66, decay_seconds=4.2,
                   stereo_spread=.67, echo_pattern='orbit', bloom=.74, drift=.62, mist=.29),
        ArpSettings(enabled=True, bpm=117, division='1/16', direction='As played', octaves=3,
                    gate=.43, latch=True),
        GenerativeSettings(adaptive=True, predictive=True, predictive_fx=True, fx_influence=.63, arp_influence=.82,
                           surprise=.14, freeze_learning=True, lock_reverb=True, lock_delay=False,
                           lock_tone=True, lock_feedback=False, seed=294731),
        learned_model())


class FakeEffectsPanel:
    def __init__(self, callback):
        self.settings = FXSettings()
        self.callback = callback

    def current(self):
        return self.settings

    def apply(self, settings):
        self.settings = settings
        self.callback(settings)


class WorkshopFixture:
    def __init__(self, directory):
        self.stack = ExitStack()
        self.stack.enter_context(patch.object(live_module, 'GenerativeController',
                                              side_effect=lambda: GenerativeController(threaded=False)))
        self.stack.enter_context(patch.object(ui_module.tk, 'DoubleVar', Variable))
        self.fixture = PanelFixture(directory)
        app = self.app = object.__new__(ui_module.Workshop)
        app.root, app.live = self.fixture.root, self.fixture.panel
        app.silent = True
        app.listening_level=Variable(value=0.)
        app.controller, app.player = Mock(), Mock()
        app.finish_after = None
        app._awesome_undo = None
        app._awesome_result = None
        app._awesome_variant = 0
        app._awesome_context = None
        app._awesome_original_active = False
        app._awesome_description = ''
        app._applying_awesome = False
        app.awesome_take = Variable(value='Your current sound')
        app.awesome_compare_button = app.awesome_undo_button = None
        from synth_workshop.sound_library import SoundLibrary
        app.sound_library = SoundLibrary(Path(directory) / 'sounds')
        app.sound_options = {}
        app.sound_choice = Variable(value='Save a sound to keep it here')
        app.sound_hint = Variable(value='')
        app.sounds_combo = MagicMock()
        app.pedal_values = {name: Variable(value=0.) for name in ('tone', 'space', 'echo', 'level')}
        app.loading = False
        app.base_preset = factory().changed(name='My wooden sound', output_db=-27, room=.3)
        app.bpm = app.live.bpm
        app.values = {name: Variable(value=getattr(app.base_preset, name)) for name, *_ in ui_module.CONTROL_ROWS}
        app.sliders = {name: MagicMock() for name in app.values}
        app.value_labels = {name: MagicMock() for name in app.values}
        for name in ('instrument', 'preset_name', 'sound_label', 'preset_choice', 'trim_label', 'status'):
            setattr(app, name, Variable(value='My wooden sound'))
        app.shape, app.root_note = Variable(value='Major chord'), 60
        app.active_midi_notes = set()
        app.draw_keyboard = Mock()
        app.show_error = Mock()
        app.effects = FakeEffectsPanel(app.effects_changed)
        app.generative_panel = GenerativePanel(app.root, app.generative_changed, app.status.set,
            on_awesome=app.make_awesome, on_undo=app.undo_awesome, on_forget=app.forget_learning,
            on_save_pipeline=app.save_pipeline, on_load_pipeline=app.load_pipeline,
            on_compare=app.compare_awesome)
        from synth_workshop.sequence_panel import SequencePanel
        app.sequence_panel = SequencePanel(app.root,app.bpm,app.sequence_changed,app.status.set,
                                           app.play_sequence,app.stop,app.export_sequence)
        from synth_workshop.drum_panel import DrumPanel
        app.drum_panel=DrumPanel(app.root,app.drums_changed,app.play_drums,app.hit_drum,app.stop,app.export_drums,app.status.set)
        from synth_workshop.duet_panel import DuetPanel
        app.duet_panel = DuetPanel(app.root,app.duet_changed,app.status.set)
        app.live.on_duet_state = app.duet_panel.apply
        app.live.set_preset(app.base_preset)
        app.live.runtime.render(1)

    def assert_no_hardware(self, test):
        for mock in (self.fixture.list_midi, self.fixture.list_audio, self.fixture.list_winmm_audio,
                     self.fixture.create_input, self.fixture.create_output, self.fixture.create_winmm_output):
            mock.assert_not_called()
        test.assertIsNone(self.app.live.generative._thread)

    def close(self):
        try:
            self.fixture.close()
            self.app.live.generative.close()
        finally:
            self.stack.close()


class PipelineFileTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'coastal-pipeline.json'
        self.pipeline = complete_pipeline()

    def test_round_trip_preserves_entire_pipeline_and_model(self):
        save_pipeline(self.path, self.pipeline)
        loaded = load_pipeline(self.path)
        self.assertEqual(loaded, self.pipeline)
        self.assertEqual(loaded.to_dict(), self.pipeline.to_dict())
        self.assertEqual(loaded.arp.gate, .43)
        self.assertTrue(loaded.generative.freeze_learning)
        self.assertTrue(loaded.generative.predictive_fx)
        self.assertEqual(loaded.generative.seed, 294731)
        self.assertGreater(sum(item['count'] for item in loaded.model['counts']), 4)
        self.assertEqual(json.loads(self.path.read_text())['routing'], ['instrument', 'room', 'deep_sea'])
        self.assertEqual(json.loads(self.path.read_text())['schema_version'], 18)
        self.assertEqual(loaded.effects.stereo_spread, .67)
        self.assertEqual(loaded.effects.echo_pattern, 'orbit')
        self.assertEqual((loaded.effects.bloom, loaded.effects.drift, loaded.effects.mist), (.74, .62, .29))

    def test_legacy_v1_pipeline_gains_neutral_defaults_and_saves_as_v3(self):
        legacy = self.pipeline.to_dict()
        legacy['schema_version'] = 1; legacy.pop('output_gain_db',None)
        legacy.pop('drums')
        legacy.pop('sequence'); legacy.pop('duet')
        for field in _PEDAL_DEFAULTS | _COMP_DEFAULTS | (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)): legacy['effects'].pop(field)
        for field in ('stereo_spread', 'echo_pattern', 'bloom', 'drift', 'mist'):
            legacy['effects'].pop(field)
        legacy['generative'].pop('predictive_fx')
        self.path.write_text(json.dumps(legacy), encoding='utf-8')
        loaded = load_pipeline(self.path)
        self.assertEqual(loaded.effects, replace(self.pipeline.effects, stereo_spread=0., echo_pattern='pingpong',
                                                bloom=0., drift=0., mist=0.))
        self.assertEqual(loaded.generative, replace(self.pipeline.generative, predictive_fx=False))
        for field in ('name', 'instrument', 'arp', 'model'):
            self.assertEqual(getattr(loaded, field), getattr(self.pipeline, field))
        save_pipeline(self.path, loaded)
        upgraded = json.loads(self.path.read_text(encoding='utf-8'))
        self.assertEqual(upgraded['schema_version'], 18)
        self.assertEqual(upgraded['effects']['stereo_spread'], 0.)
        self.assertEqual(upgraded['effects']['echo_pattern'], 'pingpong')
        self.assertTrue(all(upgraded['effects'][field] == 0 for field in ('bloom', 'drift', 'mist')))
        self.assertIs(upgraded['generative']['predictive_fx'], False)
        self.assertEqual(load_pipeline(self.path), loaded)

    def test_legacy_v2_pipeline_keeps_stereo_and_gains_neutral_atmosphere(self):
        legacy = self.pipeline.to_dict()
        legacy['schema_version'] = 2; legacy.pop('output_gain_db',None)
        legacy.pop('drums')
        legacy.pop('sequence'); legacy.pop('duet')
        for field in _PEDAL_DEFAULTS | _COMP_DEFAULTS | (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)): legacy['effects'].pop(field)
        for field in ('bloom', 'drift', 'mist'):
            legacy['effects'].pop(field)
        legacy['generative'].pop('predictive_fx')
        original = deepcopy(legacy)
        loaded = Pipeline.from_dict(legacy)
        self.assertEqual(legacy, original)
        self.assertEqual(loaded.effects, replace(self.pipeline.effects, bloom=0., drift=0., mist=0.))
        self.assertEqual(loaded.generative, replace(self.pipeline.generative, predictive_fx=False))
        for field in ('name', 'instrument', 'arp', 'model'):
            self.assertEqual(getattr(loaded, field), getattr(self.pipeline, field))
        save_pipeline(self.path, loaded)
        upgraded = json.loads(self.path.read_text(encoding='utf-8'))
        self.assertEqual(upgraded['schema_version'], 18)
        self.assertEqual(upgraded['effects']['stereo_spread'], .67)
        self.assertEqual(upgraded['effects']['echo_pattern'], 'orbit')
        self.assertTrue(all(upgraded['effects'][field] == 0 for field in ('bloom', 'drift', 'mist')))
        self.assertIs(upgraded['generative']['predictive_fx'], False)
        self.assertEqual(load_pipeline(self.path), loaded)

    def test_legacy_and_current_fx_field_sets_remain_strict(self):
        legacy = self.pipeline.to_dict()
        legacy['schema_version'] = 1; legacy.pop('output_gain_db',None)
        legacy.pop('drums')
        legacy.pop('sequence'); legacy.pop('duet')
        for field in _PEDAL_DEFAULTS | _COMP_DEFAULTS | (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)): legacy['effects'].pop(field)
        for field in ('stereo_spread', 'echo_pattern', 'bloom', 'drift', 'mist'):
            legacy['effects'].pop(field)
        legacy['generative'].pop('predictive_fx')
        stereo = self.pipeline.to_dict()
        stereo['schema_version'] = 2; stereo.pop('output_gain_db',None)
        stereo.pop('drums')
        stereo.pop('sequence'); stereo.pop('duet')
        for field in _PEDAL_DEFAULTS | _COMP_DEFAULTS | (_DREAM_DEFAULTS | _PLAYFUL_DEFAULTS | (_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)): stereo['effects'].pop(field)
        for field in ('bloom', 'drift', 'mist'):
            stereo['effects'].pop(field)
        stereo['generative'].pop('predictive_fx')
        for label, original, mutate in (
            ('legacy extra', legacy, lambda d: d['effects'].update(other=0)),
            ('legacy hybrid', legacy, lambda d: d['effects'].update(stereo_spread=0)),
            ('legacy missing', legacy, lambda d: d['effects'].pop('feedback')),
            ('v1 atmosphere hybrid', legacy, lambda d: d['effects'].update(bloom=0)),
            ('v2 atmosphere hybrid', stereo, lambda d: d['effects'].update(mist=0)),
            ('v2 extra', stereo, lambda d: d['effects'].update(other=0)),
            ('v2 missing', stereo, lambda d: d['effects'].pop('echo_pattern')),
            ('v1 generative hybrid', legacy, lambda d: d['generative'].update(predictive_fx=False)),
            ('v2 generative hybrid', stereo, lambda d: d['generative'].update(predictive_fx=False)),
            ('v2 generative missing', stereo, lambda d: d['generative'].pop('predictive')),
            ('new missing spread', self.pipeline.to_dict(), lambda d: d['effects'].pop('stereo_spread')),
            ('new missing pattern', self.pipeline.to_dict(), lambda d: d['effects'].pop('echo_pattern')),
            ('new missing bloom', self.pipeline.to_dict(), lambda d: d['effects'].pop('bloom')),
            ('new missing drift', self.pipeline.to_dict(), lambda d: d['effects'].pop('drift')),
            ('new missing mist', self.pipeline.to_dict(), lambda d: d['effects'].pop('mist')),
            ('new missing predictive FX', self.pipeline.to_dict(), lambda d: d['generative'].pop('predictive_fx')),
            ('new extra', self.pipeline.to_dict(), lambda d: d['effects'].update(other=0)),
        ):
            with self.subTest(label=label):
                data = deepcopy(original)
                mutate(data)
                with self.assertRaises(ValueError):
                    Pipeline.from_dict(data)

    def test_saved_model_reproduces_seeded_prediction_choices(self):
        save_pipeline(self.path, self.pipeline)
        loaded = load_pipeline(self.path)
        before = GenerativeController(self.pipeline.generative, self.pipeline.effects, threaded=False)
        after = GenerativeController(loaded.generative, loaded.effects, threaded=False)
        self.addCleanup(before.close)
        self.addCleanup(after.close)
        before.import_model(self.pipeline.model)
        after.import_model(loaded.model)
        expected, actual = before.snapshot().plan, after.snapshot().plan
        self.assertEqual(len(actual.intervals), 64)
        self.assertEqual((actual.intervals, actual.rhythms, actual.use),
                         (expected.intervals, expected.rhythms, expected.use))

    def test_pipeline_detaches_caller_model_and_serialized_model(self):
        original = learned_model()
        snapshot = replace(self.pipeline, model=original)
        expected = deepcopy(snapshot.model)
        original['counts'][0]['count'] = 999
        self.assertEqual(snapshot.model, expected)
        exported = snapshot.to_dict()
        exported['model']['counts'][0]['count'] = 999
        self.assertEqual(snapshot.model, expected)

    def test_strict_schema_routing_and_parameter_validation(self):
        cases = (
            ('extra top-level field', lambda d: d.update(extra=True)),
            ('missing top-level field', lambda d: d.pop('model')),
            ('wrong format', lambda d: d.update(kind='other')),
            ('boolean schema', lambda d: d.update(schema_version=True)),
            ('future schema', lambda d: d.update(schema_version=19)),
            ('routing order', lambda d: d.update(routing=['deep_sea', 'instrument', 'room'])),
            ('routing type', lambda d: d.update(routing='instrument,room,deep_sea')),
            ('control character name', lambda d: d.update(name='bad\nname')),
            ('instrument field missing', lambda d: d['instrument'].pop('room')),
            ('FX field missing', lambda d: d['effects'].pop('feedback')),
            ('arp field missing', lambda d: d['arp'].pop('gate')),
            ('generative field missing', lambda d: d['generative'].pop('seed')),
            ('instrument NaN', lambda d: d['instrument'].update(output_db=float('nan'))),
            ('FX infinity', lambda d: d['effects'].update(delay=float('inf'))),
            ('FX stereo spread out of bounds', lambda d: d['effects'].update(stereo_spread=1.1)),
            ('FX stereo spread NaN', lambda d: d['effects'].update(stereo_spread=float('nan'))),
            ('FX echo pattern unknown', lambda d: d['effects'].update(echo_pattern='unknown')),
            ('FX bloom out of bounds', lambda d: d['effects'].update(bloom=1.01)),
            ('FX drift NaN', lambda d: d['effects'].update(drift=float('nan'))),
            ('FX mist boolean', lambda d: d['effects'].update(mist=True)),
            ('arp NaN', lambda d: d['arp'].update(gate=float('nan'))),
            ('generative NaN', lambda d: d['generative'].update(surprise=float('nan'))),
            ('predictive FX integer', lambda d: d['generative'].update(predictive_fx=1)),
            ('seed type', lambda d: d['generative'].update(seed=True)),
        )
        for label, corrupt in cases:
            with self.subTest(label=label):
                data = self.pipeline.to_dict()
                corrupt(data)
                with self.assertRaises(ValueError):
                    Pipeline.from_dict(data)

    def test_rejects_malformed_or_unbounded_learned_model(self):
        cases = (
            ('model shape', []),
            ('version', {'version': True, 'notes_seen': 0, 'counts': []}),
            ('note count', {'version': 1, 'notes_seen': -1, 'counts': []}),
            ('raw pitches', {'version': 1, 'notes_seen': 1, 'counts': [], 'notes': [60]}),
            ('interval', {'version': 1, 'notes_seen': 1, 'counts': [{'interval': 13, 'rhythm': 1., 'count': 1}]}),
            ('NaN rhythm', {'version': 1, 'notes_seen': 1, 'counts': [{'interval': 1, 'rhythm': float('nan'), 'count': 1}]}),
            ('float weight', {'version': 1, 'notes_seen': 2, 'counts': [{'interval': 1, 'rhythm': 1., 'count': 1.5}]}),
            ('duplicate', {'version': 1, 'notes_seen': 2, 'counts': [{'interval': 1, 'rhythm': 1., 'count': 1}] * 2}),
            ('too much evidence', {'version': 1, 'notes_seen': 1, 'counts': [{'interval': 1, 'rhythm': 1., 'count': 2}]}),
            ('weight cap', {'version': 1, 'notes_seen': 1000, 'counts': [{'interval': 1, 'rhythm': 1., 'count': 257}]}),
            ('bin cap', {'version': 1, 'notes_seen': 1000, 'counts': [{}] * 76}),
        )
        for label, model in cases:
            with self.subTest(label=label):
                data = self.pipeline.to_dict()
                data['model'] = model
                with self.assertRaises(ValueError):
                    Pipeline.from_dict(data)

    def test_file_size_encoding_json_and_nan_are_rejected(self):
        data = self.pipeline.to_dict()
        data['effects']['reverb'] = float('nan')
        for content in (b' ' * (pipeline_module.MAX_BYTES + 1), b'\xff\xfe\xff', b'{bad json',
                        ('[' * 1100 + '0' + ']' * 1100).encode(), json.dumps(data).encode()):
            with self.subTest(size=len(content)):
                self.path.write_bytes(content)
                with self.assertRaises(ValueError):
                    load_pipeline(self.path)

    def test_failed_save_leaves_previous_file_intact(self):
        save_pipeline(self.path, self.pipeline)
        before = self.path.read_bytes()
        invalid = replace(self.pipeline)
        invalid.model['counts'][0]['count'] = -1
        with self.assertRaises(ValueError):
            save_pipeline(self.path, invalid)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(load_pipeline(self.path), self.pipeline)


class PipelineWorkshopTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.fixture = WorkshopFixture(self.directory.name)
        self.addCleanup(self.fixture.close)
        self.app = self.fixture.app

    def assert_pedal_matches_current(self):
        instrument, effects = self.app.current(), self.app.effects.current()
        expected = {'tone': instrument.brightness, 'space': effects.reverb,
                    'echo': effects.delay, 'level': instrument.output_db}
        for name, value in expected.items():
            self.assertAlmostEqual(self.app.pedal_values[name].get(), value, places=7, msg=name)

    def test_pedal_macros_update_their_canonical_parameter_and_preserve_stereo_design(self):
        app = self.app
        designed = replace(app.effects.current(), stereo_spread=.61, echo_pattern='cascade',
                           delay_ms=463, decay_seconds=5.2)
        app.effects.apply(designed)
        before = app.current()
        app.set_pedal_control('tone', 1.45)
        self.assertEqual(app.current(), before.changed(brightness=1.45))
        self.assertEqual(app.effects.current(), designed)
        app.set_pedal_control('space', .51)
        app.set_pedal_control('echo', .38)
        self.assertEqual(app.effects.current(), replace(designed, enabled=True, reverb=.51, delay=.38))
        app.set_pedal_control('level', -33.5)
        self.assertEqual(app.current(), before.changed(brightness=1.45, output_db=-33.5))
        app.live.runtime.render(1)
        self.assertEqual(app.live.runtime.preset, app.current())
        self.assert_pedal_matches_current()
        app.show_error.assert_not_called()
        self.fixture.assert_no_hardware(self)

    def test_pedal_display_sync_does_not_quantize_loaded_pipeline_values(self):
        app = self.app
        target = complete_pipeline()
        target = replace(target, effects=replace(target.effects, reverb=.413218, delay=.287654,
                                                 stereo_spread=.678912, delay_ms=412.375))
        app.apply_pipeline(target)
        before = app.pipeline_snapshot().to_dict()
        for _ in range(4):
            app._sync_pedal()
        self.assertEqual(app.pipeline_snapshot().to_dict(), before)
        self.assertEqual(app.effects.current(), target.effects)
        self.assert_pedal_matches_current()
        self.fixture.assert_no_hardware(self)

    def test_pedal_edits_after_stop_do_not_rearm_midi_or_start_playback(self):
        app = self.app
        app.stop()
        for name, value in (('tone', .8), ('space', .44), ('echo', .31), ('level', -30)):
            app.set_pedal_control(name, value)
        self.assertFalse(app.root.timers)
        self.assertTrue(app.live._auto_suppressed)
        app.player.play.assert_not_called()
        app.controller.submit.assert_not_called()
        self.fixture.assert_no_hardware(self)

    def test_invalid_pedal_values_cannot_change_the_saved_sound_or_output_ceiling(self):
        app = self.app
        before = app.pipeline_snapshot().to_dict()
        for name, value in (('level', -5.9), ('space', .66), ('echo', -.1),
                            ('tone', float('nan')), ('tone', True), ('missing', 1)):
            with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                app.set_pedal_control(name, value)
            self.assertEqual(app.pipeline_snapshot().to_dict(), before)
        self.assertFalse(app.root.timers)
        self.fixture.assert_no_hardware(self)

    def test_learned_midi_parameter_updates_refresh_visible_pedal_values(self):
        app = self.app
        app.live.on_parameter = app.midi_parameter
        for parameter, cc in (('brightness', 74), ('output_db', 71)):
            app.live.runtime.begin_learn(parameter)
            app.live.runtime.submit_message(message(0xB0, cc, 127))
            app.live.runtime.render(1)
            app.live.poll()
        self.assertEqual(app.current().brightness, 2)
        self.assertEqual(app.current().output_db, -6)
        self.assert_pedal_matches_current()
        self.assertFalse(app.root.timers)
        self.fixture.assert_no_hardware(self)

    def test_pedal_ab_undo_and_save_keep_full_stereo_treatment_in_sync(self):
        app = self.app
        original_fx = FXSettings(enabled=True, stereo_spread=.24, echo_pattern='orbit', delay=.16)
        app.effects.apply(original_fx)
        app.make_awesome()
        candidate = app.effects.current()
        self.assertNotEqual(candidate, original_fx)
        self.assertGreater(candidate.stereo_spread, 0)
        self.assert_pedal_matches_current()
        for effects in (original_fx, candidate):
            app.compare_awesome()
            self.assertEqual(app.effects.current(), effects)
            self.assert_pedal_matches_current()
            target = Path(self.directory.name)/'pedal-current-side.json'
            save_pipeline(target, app.pipeline_snapshot())
            self.assertEqual(load_pipeline(target).effects, effects)
        app.undo_awesome()
        self.assertEqual(app.effects.current(), original_fx)
        self.assert_pedal_matches_current()
        self.assertIsNone(app._awesome_result)
        self.fixture.assert_no_hardware(self)

    def test_pedal_factory_recovery_clears_stereo_fx_motion_and_latch(self):
        app = self.app
        app.apply_pipeline(complete_pipeline())
        app.make_awesome()
        app.restore_approved()
        self.assertEqual(app.current(), factory())
        self.assertEqual(app.effects.current(), FXSettings())
        self.assertEqual(app.live.settings(), ArpSettings())
        self.assertEqual(app.generative_panel.current(), GenerativeSettings())
        self.assertIsNone(app._awesome_result)
        self.assert_pedal_matches_current()
        self.assertFalse(app.root.timers)
        self.fixture.assert_no_hardware(self)

    def test_awesome_cycles_from_original_without_accumulation_and_undo_recovers_it(self):
        app = self.app
        original = (app.effects.current(), app.generative_panel.current())
        instrument = app.current()
        choices = []
        for index in range(5):
            app.make_awesome()
            choices.append((app.effects.current(), app.generative_panel.current()))
            self.assertEqual(app._awesome_undo, original)
            self.assertEqual(app.current(), instrument)
            self.assertFalse(app.live.arp_on)
        self.assertEqual(len(set(fx for fx, _ in choices[:4])), 4)
        self.assertEqual(choices[0], choices[4])
        self.assertIn('Moss Bloom', app.awesome_take.get())
        app.undo_awesome()
        self.assertEqual((app.effects.current(), app.generative_panel.current()), original)
        self.assertIsNone(app._awesome_result)
        self.assertFalse(app.generative_panel._undo_available)
        app.show_error.assert_not_called()
        self.fixture.assert_no_hardware(self)

    def test_awesome_compare_preserves_candidate_memory_and_saves_the_auditioned_side(self):
        app = self.app
        original = (app.effects.current(), app.generative_panel.current())
        app.live.generative.import_model(learned_model())
        learned = app.live.generative.export_model()
        app.make_awesome()
        candidate = (app.effects.current(), app.generative_panel.current())
        for _ in range(3):
            app.compare_awesome()
            self.assertTrue(app._awesome_original_active)
            self.assertEqual((app.effects.current(), app.generative_panel.current()), original)
            saved = app.pipeline_snapshot()
            self.assertEqual((saved.effects, saved.generative), original)
            app.compare_awesome()
            self.assertFalse(app._awesome_original_active)
            self.assertEqual((app.effects.current(), app.generative_panel.current()), candidate)
            saved = app.pipeline_snapshot()
            self.assertEqual((saved.effects, saved.generative), candidate)
            self.assertEqual(app.live.generative.export_model(), learned)
        app.undo_awesome()
        app.compare_awesome()
        self.assertEqual((app.effects.current(), app.generative_panel.current()), original)
        self.fixture.assert_no_hardware(self)

    def test_playing_between_clicks_cannot_repeat_a_recipe_in_the_four_take_cycle(self):
        app = self.app
        app.make_awesome()
        takes = [app.effects.current()]
        for index, note in enumerate((76, 48, 64)):
            app.live.generative.observe(note, 110 if index == 2 else 80, index * 15000)
            app.make_awesome()
            takes.append(app.effects.current())
        self.assertEqual(len(set(takes)), 4)
        self.assertEqual(app._awesome_variant, 3)
        app.undo_awesome()
        self.assertIsNone(app._awesome_context)
        self.fixture.assert_no_hardware(self)

    def test_manual_effect_or_lock_changes_start_a_fresh_awesome_baseline(self):
        app = self.app
        app.make_awesome()
        manual = replace(app.effects.current(), delay=.1, delay_ms=123)
        app.effects.apply(manual)
        self.assertIsNone(app._awesome_undo)
        self.assertIsNone(app._awesome_result)
        locked = replace(app.generative_panel.current(), lock_delay=True)
        app.generative_panel.apply(locked)
        app.make_awesome()
        self.assertEqual(app.effects.current().delay, .1)
        self.assertEqual(app.effects.current().delay_ms, 123)
        app.undo_awesome()
        self.assertEqual(app.effects.current(), manual)
        self.assertEqual(app.generative_panel.current(), locked)
        self.fixture.assert_no_hardware(self)

    def test_invalid_awesome_tempo_leaves_comparison_and_sound_unchanged(self):
        app = self.app
        app.make_awesome()
        state = (app.effects.current(), app.generative_panel.current(), app._awesome_undo,
                 app._awesome_result, app._awesome_variant)
        app.bpm.set('')
        app.make_awesome()
        app.show_error.assert_called_once()
        self.assertEqual((app.effects.current(), app.generative_panel.current(), app._awesome_undo,
                          app._awesome_result, app._awesome_variant), state)
        self.fixture.assert_no_hardware(self)

    def test_quick_pipeline_save_uses_chosen_filename_and_recovers_auditioned_sound(self):
        app = self.app
        app.make_awesome()
        effects = app.effects.current()
        target = Path(self.directory.name) / 'My favourite moss.json'
        with patch.object(ui_module.filedialog, 'asksaveasfilename', return_value=str(target)) as dialog:
            app.save_pipeline()
        self.assertEqual(dialog.call_args.kwargs['initialfile'], 'Moss-Bloom.json')
        saved = load_pipeline(target)
        self.assertEqual(saved.name, 'My favourite moss')
        self.assertEqual(saved.effects, effects)
        self.assertEqual(app.preset_name.get(), saved.name)
        self.assertIsNotNone(app._awesome_undo)
        self.fixture.assert_no_hardware(self)

    def test_make_awesome_and_undo_preserve_locks_and_instrument_output(self):
        app = self.app
        base = FXSettings(enabled=True, reverb=.41, delay=.17, feedback=.48, tone_hz=3200)
        settings = GenerativeSettings(fx_influence=.8, arp_influence=.21, surprise=.32,
                                      lock_reverb=True, lock_delay=False, lock_tone=False,
                                      lock_feedback=True, seed=917)
        app.effects.apply(base)
        app.generative_panel.apply(settings)
        original = app.current()
        app.make_awesome()
        enhanced = app.effects.current()
        self.assertEqual(enhanced.reverb, base.reverb)
        self.assertEqual(enhanced.feedback, base.feedback)
        self.assertNotEqual(enhanced.delay, base.delay)
        self.assertNotEqual(enhanced.tone_hz, base.tone_hz)
        self.assertTrue(app.generative_panel.current().adaptive)
        self.assertTrue(app.generative_panel._undo_available)
        self.assertEqual(app.current(), original)
        self.assertEqual(app.current().output_db, -27)
        app.undo_awesome()
        self.assertEqual(app.effects.current(), base)
        self.assertEqual(app.generative_panel.current(), settings)
        self.assertEqual(app.live.generative_settings, settings)
        self.assertFalse(app.generative_panel._undo_available)
        self.assertEqual(app.current(), original)
        app.undo_awesome()  # Repeated Undo has no further effect.
        self.assertEqual(app.effects.current(), base)
        app.show_error.assert_not_called()
        self.fixture.assert_no_hardware(self)

    def test_restore_approved_clears_generative_model_and_extra_effects(self):
        app = self.app
        app.apply_pipeline(complete_pipeline())
        app.bpm.set('')  # Recovery also works while the editable tempo is incomplete.
        app.restore_approved()
        self.assertEqual(app.current(), factory())
        self.assertEqual(app.effects.current(), FXSettings())
        self.assertEqual(app.generative_panel.current(), GenerativeSettings())
        self.assertEqual(app.live.generative_settings, GenerativeSettings())
        self.assertEqual(app.live.generative.export_model(), {'version': 2, 'notes_seen': 0, 'counts': [], 'motifs': [], 'context': None})
        self.assertFalse(app.generative_panel._undo_available)
        self.assertFalse(app.live.arp_on)
        self.assertEqual(app.live.latch.get(), 'Off')
        self.assertEqual(app.live.arp_gate, .65)
        self.assertEqual(app.live.settings(), ArpSettings())
        self.fixture.assert_no_hardware(self)

    def test_incomplete_tempo_does_not_block_effects_or_pipeline_recall(self):
        app = self.app
        for tempo in ('', 'not a tempo', 'nan', '200'):
            with self.subTest(tempo=tempo):
                app.bpm.set(tempo)
                app.effects.apply(FXSettings(enabled=True, reverb=.3))
                app.generative_panel.apply(GenerativeSettings(adaptive=True))
                self.assertTrue(app.live.generative_settings.adaptive)
                target = complete_pipeline()
                app.apply_pipeline(target)
                self.assertEqual(app.live.settings(), target.arp)
                self.assertEqual(app.pipeline_snapshot().name, target.name)
        self.fixture.assert_no_hardware(self)

    def test_make_awesome_from_bypass_and_undo_restore_the_dry_state(self):
        app = self.app
        settings = GenerativeSettings(lock_reverb=True, lock_delay=True, lock_tone=True, lock_feedback=True)
        app.generative_panel.apply(settings)
        base, instrument = app.effects.current(), app.current()
        self.assertFalse(base.enabled)
        app.make_awesome()
        self.assertEqual(app.effects.current(), replace(base, enabled=True))
        self.assertTrue(app.generative_panel.current().adaptive)
        self.assertEqual(app.current(), instrument)
        app.undo_awesome()
        self.assertEqual(app.effects.current(), base)
        self.assertEqual(app.live.effective_effects, base)
        self.assertEqual(app.generative_panel.current(), settings)
        self.assertEqual(app.current(), instrument)
        self.fixture.assert_no_hardware(self)

    def test_stopped_pipeline_apply_clears_notes_tails_and_preserves_all_settings(self):
        app, target = self.app, complete_pipeline()
        app.live.runtime.submit_message(message(0x90, 60, 100))
        app.live.runtime.render(512)
        self.assertGreater(app.live.runtime.active_voice_count, 0)
        # Seed a real effect tail in memory, without playback or a worker.
        app.live._effects.set_settings(FXSettings(enabled=True, reverb=.4, delay=.3))
        impulse = np.zeros((256, 2), np.float32)
        impulse[0] = .2
        app.live._effects.process(impulse)
        app.apply_pipeline(target)
        self.assertEqual(app.current(), target.instrument)
        self.assertEqual(app.effects.current(), target.effects)
        self.assertEqual(app.live.settings(), target.arp)
        self.assertEqual(app.generative_panel.current(), target.generative)
        self.assertEqual(app.live.generative.export_model(), target.model)
        self.assertEqual(app.live.runtime.active_voice_count, 0)
        np.testing.assert_array_equal(app.live._render_audio(1024), np.zeros((1024, 2), np.float32))
        self.assertEqual(app.live.runtime.arp, target.arp)
        saved = app.pipeline_snapshot()
        self.assertEqual(saved.name, target.name)
        for field in ('instrument', 'effects', 'arp', 'generative', 'model'):
            self.assertEqual(getattr(saved, field), getattr(target, field))
        self.assertFalse(app.root.timers)
        self.fixture.assert_no_hardware(self)

    def test_stop_clears_atmosphere_audio_but_preserves_complete_effect_controls(self):
        app = self.app
        effects = FXSettings(enabled=True, reverb=.5, delay=.4, stereo_spread=.8,
                             echo_pattern='orbit', bloom=1., drift=1., mist=1.)
        app.effects.apply(effects)
        app.live.runtime.submit_message(message(0x90, 60, 90))
        sounding = np.concatenate([app.live._render_audio(1024) for _ in range(12)])
        self.assertTrue(np.any(sounding))
        app.stop()
        self.assertEqual(app.effects.current(), effects)
        self.assertEqual(app.live.effective_effects, effects)
        for _ in range(48):
            np.testing.assert_array_equal(app.live._render_audio(1024), np.zeros((1024, 2), np.float32))
        self.assertFalse(app.root.timers)
        self.fixture.assert_no_hardware(self)

    def test_bad_pipeline_load_is_atomic_for_ui_model_and_transport(self):
        app = self.app
        app.apply_pipeline(complete_pipeline())
        before = app.pipeline_snapshot().to_dict()
        app.stop = Mock(wraps=app.stop)
        path = Path(self.directory.name) / 'bad-pipeline.json'
        malformed = deepcopy(before)
        malformed['model']['counts'][0]['count'] = 100000
        path.write_text(json.dumps(malformed))
        with patch.object(ui_module.filedialog, 'askopenfilename', return_value=str(path)):
            app.load_pipeline()
        app.show_error.assert_called_once()
        self.assertIsInstance(app.show_error.call_args.args[0], ValueError)
        app.stop.assert_not_called()
        self.assertEqual(app.pipeline_snapshot().to_dict(), before)
        self.fixture.assert_no_hardware(self)

    def test_export_captures_effective_fx_before_stop_clears_recent_activity(self):
        app = self.app
        base = FXSettings(enabled=True, reverb=.35, delay=.2, tone_hz=4500,
                          bloom=.73, drift=.61, mist=.28)
        app.effects.apply(base)
        app.generative_panel.apply(GenerativeSettings(adaptive=True, fx_influence=1))
        for index, note in enumerate((60, 64, 67, 62)):
            app.live.generative.observe(note, 100, index * 16000)
        app.live.generative.process_pending()
        app.live.sync_generative()
        effective = app.live.effective_effects
        self.assertNotEqual(effective, base)
        with patch.object(ui_module.filedialog, 'asksaveasfilename', return_value='headless-export.wav'):
            app.export_wav()
        app.controller.submit.assert_called_once()
        preset, performance, action = app.controller.submit.call_args.args
        self.assertIsInstance(performance, EffectPerformance)
        self.assertEqual(performance.effects, effective)
        self.assertEqual(action, ('wav', 'headless-export.wav'))
        self.assertEqual(app.live.effective_effects, base)
        self.assertEqual(preset, app.current())
        app.show_error.assert_not_called()
        self.fixture.assert_no_hardware(self)


if __name__ == '__main__':
    unittest.main()
