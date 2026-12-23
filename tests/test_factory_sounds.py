"""Factory recall uses real controllers, but never opens devices or a window."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import numpy as np

from synth_workshop.factory_sounds import factory_sounds
from synth_workshop.pipeline import load_pipeline, save_pipeline
from synth_workshop.presets import factory, INSTRUMENTS
from synth_workshop.generative import GenerativeController
from test_pipeline import WorkshopFixture


class FactorySoundTests(unittest.TestCase):
    def test_all_voices_covered_reference_intact_and_models_detached(self):
        entries = factory_sounds()
        self.assertEqual(len(entries), 27)
        self.assertEqual(len({e.label for e in entries}), 27)
        # The original bank stays recoverable. New families have their own
        # complete collection in the front preset browser.
        from synth_workshop.new_instrument_presets import new_instrument_presets
        legacy = {e.pipeline.instrument.instrument for e in entries}
        self.assertEqual(legacy, {'marimba','key','glass','pad','pluck','bass','reed'})
        expanded = {e.pipeline.instrument.instrument for e in new_instrument_presets()}
        from synth_workshop.travelling_presets import travelling_presets
        players={e.pipeline.instrument.instrument for e in travelling_presets()}
        from synth_workshop.horizon_presets import horizon_presets
        hybrids={e.pipeline.instrument.instrument for e in horizon_presets()}
        self.assertEqual(legacy | expanded | players | hybrids, set(INSTRUMENTS))
        original = entries[0].pipeline
        self.assertEqual(original.instrument, factory())
        self.assertFalse(original.effects.enabled or original.arp.enabled)
        self.assertTrue(all(e.description and e.play_tip for e in entries))
        self.assertTrue(all(e.pipeline.instrument.output_db <= -18 for e in entries))
        oracle = next(e.pipeline for e in entries if e.pipeline.name == 'Oracle Garden')
        oracle.model['counts'][0]['count'] = 999
        fresh = next(e.pipeline for e in factory_sounds() if e.pipeline.name == oracle.name)
        self.assertNotEqual(fresh.model, oracle.model)

    def test_complete_library_roundtrips_and_prediction_has_demo_plan(self):
        with TemporaryDirectory() as folder:
            for entry in factory_sounds():
                path = Path(folder)/(entry.pipeline.name+'.json')
                save_pipeline(path, entry.pipeline)
                self.assertEqual(load_pipeline(path), entry.pipeline)
                if entry.pipeline.generative.predictive:
                    learner = GenerativeController(entry.pipeline.generative, entry.pipeline.effects, threaded=False)
                    try:
                        learner.import_model(entry.pipeline.model)
                        plan = learner.snapshot().plan
                        self.assertEqual(len(plan.intervals), 64)
                        self.assertTrue(any(plan.use))
                        self.assertGreater(len(set(plan.intervals)), 1)
                    finally:
                        learner.close()

    def test_selection_is_silent_complete_and_saved_names_cannot_hide_factory(self):
        with TemporaryDirectory() as folder:
            fixture = WorkshopFixture(folder)
            try:
                app = fixture.app
                original = factory_sounds()[0].pipeline
                saved = replace(original, instrument=original.instrument.changed(brightness=.5))
                app.sound_library.save(saved)
                app.refresh_sounds()
                self.assertEqual(len(app.sound_options), 28)
                self.assertEqual(app.sound_options[factory_sounds()[0].label], original)
                self.assertEqual(app.sound_options['Saved: '+original.name], saved)
                for entry in factory_sounds():
                    app.sound_choice.set(entry.label)
                    app.select_sound()
                    self.assertEqual(app.sound_choice.get(), entry.label)
                    self.assertEqual(app.sound_hint.get(), entry.hint)
                    self.assertEqual(app.pipeline_snapshot(), entry.pipeline)
                    np.testing.assert_array_equal(app.live._render_audio(512), np.zeros((512, 2), np.float32))
                    self.assertFalse(app.live.sequencer.snapshot[0])
                app.show_error.assert_not_called()
                self.assertEqual(app.sound_library.list()[0][0][1], saved)
                fixture.assert_no_hardware(self)
            finally:
                fixture.close()
