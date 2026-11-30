"""Bounded local learner tests: no GUI, audio, network, or native devices."""
from dataclasses import FrozenInstanceError, replace
import copy
import json
import threading
import time
import unittest
from unittest.mock import patch

from synth_workshop.effects import FXSettings, deep_sea
from synth_workshop.engine import SR
from synth_workshop.generative import (
    GenerativeController, GenerativeSettings, MAX_OBSERVATIONS, MAX_TRANSITIONS,
    PredictionPlan, make_awesome, validate_model_state,
)


def controller(settings=None, base=None):
    settings = settings if settings is not None else GenerativeSettings(predictive=True, surprise=0, arp_influence=1)
    result = GenerativeController(settings, base, threaded=False)
    result.configure(settings, bpm=120)
    return result


def train(model, notes=(48, 50, 52, 54, 56, 58), step=12000, start=0, velocity=72):
    for index, note in enumerate(notes):
        model.observe(note, velocity, start + index * step)
    return model.process_pending()


class GenerativeTests(unittest.TestCase):
    def test_frozen_settings_and_strict_json(self):
        settings = GenerativeSettings()
        self.assertEqual(GenerativeSettings.from_dict(json.loads(json.dumps(settings.to_dict()))), settings)
        with self.assertRaises(FrozenInstanceError):
            settings.seed = 9
        for change in ({'adaptive': 1}, {'freeze_learning': 'yes'}, {'lock_feedback': 0},
                       {'fx_influence': float('nan')}, {'surprise': float('inf')},
                       {'arp_influence': True}, {'fx_influence': 1.01}, {'seed': True},
                       {'seed': -1}, {'seed': 2**32}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(settings, **change)
        for value in ({}, {**settings.to_dict(), 'unknown': 1}, None):
            with self.assertRaises(ValueError):
                GenerativeSettings.from_dict(value)
        for value in (False, {}, 0):
            with self.assertRaises(ValueError):
                GenerativeController(value, threaded=False)

    def test_plan_contract_is_immutable_and_bounded(self):
        self.assertEqual(PredictionPlan().intervals, ())
        good = PredictionPlan((2,) * 64, (1.0,) * 64, (True,) * 64, 1)
        for change in ({'intervals': [2] * 64}, {'intervals': (13,) * 64},
                       {'intervals': (True,) * 64}, {'rhythms': (1,) * 64},
                       {'rhythms': (float('nan'),) * 64}, {'use': (1,) * 64},
                       {'use': ()}, {'revision': -1}, {'revision': True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(good, **change)

    def test_cold_start_then_learned_interval_and_rhythm(self):
        model = controller()
        cold = train(model, (48, 50, 52, 54))
        self.assertEqual(cold.transitions, 3)
        self.assertFalse(cold.learning_ready)
        self.assertEqual(cold.plan.use, ())
        model.observe(56, 72, 4 * 12000)
        ready = model.process_pending()
        self.assertTrue(ready.learning_ready)
        self.assertEqual(ready.plan.intervals, (2,) * 64)
        self.assertEqual(ready.plan.rhythms, (1.0,) * 64)
        self.assertEqual(ready.plan.use, (True,) * 64)
        self.assertGreater(ready.confidence, 0)
        for step, rhythm in ((6000, .5), (24000, 2.0)):
            alternate = train(controller(), step=step)
            self.assertEqual(alternate.plan.rhythms, (rhythm,) * 64)

    def test_simultaneous_chords_do_not_train_internal_intervals(self):
        model = controller()
        for group in range(6):
            for offset, note in ((0, 48 + 2 * group), (100, 55 + 2 * group), (900, 60 + 2 * group)):
                model.observe(note, 80, group * 12000 + offset)
        result = model.process_pending()
        self.assertEqual(result.notes_seen, 18)
        self.assertEqual(result.transitions, 5)
        self.assertEqual(result.plan.intervals, (2,) * 64)
        self.assertEqual(result.plan.rhythms, (1.0,) * 64)

    def test_seeded_surprise_and_use_masks_are_reproducible(self):
        settings = GenerativeSettings(predictive=True, surprise=.3, arp_influence=.5, seed=5)
        first, second = controller(settings), controller(settings)
        a, b = train(first), train(second)
        self.assertEqual(a.plan, b.plan)
        self.assertGreater(sum(a.plan.use), 10)
        self.assertLess(sum(a.plan.use), 54)
        self.assertIn(2, a.plan.intervals)
        self.assertGreater(len(set(a.plan.intervals)), 1)
        self.assertGreater(a.plan.intervals.count(2), 30)
        self.assertEqual(first.process_pending().plan, a.plan)
        first.configure(replace(settings, seed=6))
        self.assertNotEqual(first.snapshot().plan.intervals, a.plan.intervals)
        first.configure(replace(settings, arp_influence=0))
        self.assertEqual(first.snapshot().plan.use, (False,) * 64)

    def test_freeze_retains_model_but_activity_still_responds(self):
        settings = GenerativeSettings(adaptive=True, predictive=True, surprise=0, arp_influence=1)
        model = controller(settings, deep_sea())
        learned = train(model)
        counts = model.export_model()['counts']
        model.configure(replace(settings, freeze_learning=True))
        frozen = train(model, (80,) * 20, step=2500, start=100000, velocity=120)
        self.assertEqual(model.export_model()['counts'], counts)
        self.assertEqual(frozen.plan, learned.plan)
        self.assertEqual(frozen.notes_seen, 26)
        self.assertGreater(frozen.density, learned.density)
        self.assertGreater(frozen.mean_velocity, learned.mean_velocity)
        self.assertNotEqual(frozen.effective_fx, learned.effective_fx)
        model.configure(settings)
        model.observe(40, 72, 150000)
        self.assertEqual(model.process_pending().transitions, learned.transitions)

    def test_off_bypass_zero_influence_and_no_input_are_exact_base(self):
        base = deep_sea()
        off = controller(GenerativeSettings(), base)
        self.assertEqual(train(off).notes_seen, 0)
        self.assertIs(off.snapshot().effective_fx, base)
        for settings, base in ((GenerativeSettings(adaptive=True), FXSettings()),
                               (GenerativeSettings(adaptive=True, fx_influence=0), deep_sea())):
            model = controller(settings, base)
            self.assertIs(model.snapshot().effective_fx, base)
            self.assertIs(train(model).effective_fx, base)

    def test_off_activity_guides_make_awesome_without_training_or_thread(self):
        off_settings = GenerativeSettings()
        for notes, step, label in (((60,), 12000, 'Sparse'), ((60,) * 20, 2000, 'Dense')):
            model = GenerativeController()
            model.configure(off_settings)
            result = train(model, notes, step=step)
            self.assertIsNone(model._thread)
            self.assertEqual(result.notes_seen, 0)
            self.assertEqual(result.transitions, 0)
            self.assertGreater(result.density, 0)
            _, _, why = make_awesome(FXSettings(), off_settings, result, False)
            self.assertIn(label, why)
            model.configure(off_settings)
            self.assertEqual(model.snapshot().density, result.density)
            model.close()
        model = controller(off_settings)
        for index in range(10):
            model.observe(48 + index * 2, 72, index * 12000)
        enabled = GenerativeSettings(predictive=True)
        model.configure(enabled)
        result = model.process_pending()
        self.assertEqual(result.transitions, 0)
        self.assertEqual(result.notes_seen, 0)
        self.assertEqual(result.plan.use, ())
        model.observe(60, 72, 120000)
        self.assertEqual(model.process_pending().transitions, 0)

    def test_targets_are_from_stable_base_and_return_after_idle(self):
        base = deep_sea()
        model = controller(GenerativeSettings(adaptive=True), base)
        result = train(model, (48,), velocity=50)
        self.assertNotEqual(result.effective_fx, base)
        for _ in range(10):
            self.assertEqual(model.process_pending().effective_fx, result.effective_fx)
        model.advance(SR * 5)
        idle = model.process_pending()
        self.assertEqual(idle.density, 0)
        self.assertIs(idle.effective_fx, base)
        self.assertEqual(idle.activity_label, 'Waiting for notes')
        new_base = replace(base, reverb=.1)
        settings = replace(model.snapshot().settings, fx_influence=.7)
        model.configure(settings, new_base)
        self.assertIs(model.snapshot().base_fx, new_base)
        self.assertIs(model.snapshot().effective_fx, new_base)
        self.assertIs(model.snapshot().settings, settings)

    def test_parameter_locks_and_conservative_bounds(self):
        all_locked = GenerativeSettings(adaptive=True, fx_influence=1, lock_reverb=True,
                                       lock_delay=True, lock_tone=True, lock_feedback=True)
        base = deep_sea()
        self.assertEqual(train(controller(all_locked, base)).effective_fx, base)
        unlocked = replace(all_locked, lock_reverb=False, lock_delay=False, lock_tone=False,
                           lock_feedback=False)
        for base in (FXSettings(enabled=True, reverb=0, delay=0, feedback=0, tone_hz=300),
                     FXSettings(enabled=True, reverb=.65, delay=.5, feedback=.7, tone_hz=18000)):
            for notes, velocity, step in (((36,), 1, 12000), ((96,) * 40, 127, 2000)):
                effect = train(controller(unlocked, base), notes, step=step, velocity=velocity).effective_fx
                # Reconstructing validates every bound, while timing/gate/base
                # enable stay untouched by the adaptive target.
                self.assertEqual(FXSettings(**effect.__dict__), effect)
                for field in ('enabled', 'delay_ms', 'decay_seconds', 'noise_cut_db'):
                    self.assertEqual(getattr(effect, field), getattr(base, field))
        for lock, field in (('lock_reverb', 'reverb'), ('lock_delay', 'delay'),
                            ('lock_tone', 'tone_hz'), ('lock_feedback', 'feedback')):
            effect = train(controller(replace(unlocked, **{lock: True}), base), (60,)).effective_fx
            self.assertEqual(getattr(effect, field), getattr(base, field))

    def test_inbox_recent_activity_and_model_memory_are_bounded(self):
        model = controller()
        for index in range(MAX_OBSERVATIONS + 40):
            model.observe(48 + index % 12, 72, index * 2000)
        result = model.process_pending()
        self.assertEqual(result.notes_seen, MAX_OBSERVATIONS)
        self.assertEqual(result.dropped_observations, 40)
        for batch in range(30):
            for offset in range(64):
                index = 400 + batch * 64 + offset
                model.observe(48 + index % 12, 72, index * 6000)
            model.process_pending()
        state = model.export_model()
        self.assertLessEqual(len(state['counts']), 75)
        self.assertLessEqual(sum(item['count'] for item in state['counts']), MAX_TRANSITIONS)
        self.assertLessEqual(len(model._recent), MAX_OBSERVATIONS)
        self.assertGreater(model.snapshot().notes_seen, 2000)

    def test_hooks_do_not_wait_on_busy_inbox_and_ignore_invalid_input(self):
        model = controller()
        with model._inbox_lock:
            model.observe(60, 72, 0)
            model.advance(512)
        for args in ((35, 72, 0), (97, 72, 0), (60, 0, 0), (60, 128, 0),
                     (True, 72, 0), (60, 72, -1), (60, 72, float('nan'))):
            model.observe(*args)
        result = model.process_pending()
        self.assertEqual(result.notes_seen, 0)
        self.assertEqual(result.dropped_observations, 1)

    def test_reset_and_forget_clear_queued_activity_without_cross_gap_training(self):
        model = controller(GenerativeSettings(adaptive=True, predictive=True), deep_sea())
        learned = train(model)
        state = model.export_model()
        model.observe(72, 72, 100000)
        model.reset_activity()
        reset = model.snapshot()
        self.assertEqual(reset.plan, learned.plan)
        self.assertEqual(reset.notes_seen, learned.notes_seen)
        self.assertEqual(reset.effective_fx, reset.base_fx)
        self.assertEqual(reset.density, 0)
        self.assertEqual(model.export_model(), state)
        model.observe(42, 100, 120000)
        self.assertEqual(model.process_pending().transitions, learned.transitions)
        model.observe(44, 100, 132000)
        model.forget()
        forgotten = model.process_pending()
        self.assertEqual(forgotten.plan.intervals, ())
        self.assertEqual(forgotten.notes_seen, 0)
        self.assertEqual(forgotten.transitions, 0)
        self.assertEqual(forgotten.effective_fx, forgotten.base_fx)

    def test_serialized_statistics_restore_plan_without_raw_performance(self):
        settings = GenerativeSettings(predictive=True, surprise=.2, arp_influence=.6)
        original = controller(settings)
        before = train(original, (48, 50, 53, 51, 56, 58, 60))
        exported = original.export_model()
        self.assertEqual(set(exported), {'version', 'notes_seen', 'counts', 'motifs', 'context'})
        self.assertTrue(all(set(item) == {'interval', 'rhythm', 'count'} for item in exported['counts']))
        data = json.loads(json.dumps(exported))
        restored = controller(settings)
        restored.import_model(data)
        after = restored.snapshot()
        self.assertEqual(after.plan.intervals, before.plan.intervals)
        self.assertEqual(after.plan.rhythms, before.plan.rhythms)
        self.assertEqual(after.plan.use, before.plan.use)
        self.assertEqual(after.notes_seen, before.notes_seen)
        self.assertEqual(after.density, 0)
        self.assertEqual(after.effective_fx, after.base_fx)
        data['counts'][0]['count'] = 99
        self.assertEqual(restored.export_model(), exported)
        validated = validate_model_state(exported)
        validated['counts'].clear()
        self.assertNotEqual(validated, exported)

    def test_model_validation_is_strict_and_failed_import_is_atomic(self):
        model = controller()
        train(model)
        good = model.export_model()
        invalid = [None, {}, {**good, 'notes': []}, {**good, 'version': True},
                   {**good, 'notes_seen': -1}, {**good, 'notes_seen': 0},
                   {**good, 'counts': good['counts'] * 76},
                   {**good, 'counts': good['counts'] * 2}]
        for change in ({'interval': 13}, {'interval': True}, {'rhythm': float('nan')},
                       {'rhythm': True}, {'count': 257}, {'count': 0}, {'extra': 1}):
            modified = copy.deepcopy(good)
            modified['counts'][0].update(change)
            invalid.append(modified)
        for data in invalid:
            with self.subTest(data=data), self.assertRaises(ValueError):
                model.import_model(data)
            self.assertEqual(model.export_model(), good)

    def test_constructor_off_import_and_close_have_safe_thread_lifecycle(self):
        settings = GenerativeSettings(predictive=True)
        with patch('synth_workshop.generative.threading.Thread', wraps=threading.Thread) as thread_type:
            model = GenerativeController(settings)
            self.assertEqual(thread_type.call_count, 0)
            model.configure(GenerativeSettings())
            model.import_model({'version': 1, 'notes_seen': 6,
                                'counts': [{'interval': 2, 'rhythm': 1, 'count': 5}]})
            self.assertEqual(thread_type.call_count, 0)
            self.assertEqual(model.snapshot().plan.use, ())
            model.configure(settings)
            self.assertEqual(thread_type.call_count, 1)
            model.observe(60, 72, 0)
            for _ in range(30):
                if model.snapshot().notes_seen == 7:
                    break
                time.sleep(.01)
            self.assertEqual(model.snapshot().notes_seen, 7)
            model.close()
            model.close()
            self.assertFalse(model._thread.is_alive())
            model.observe(62, 72, 12000)
            self.assertEqual(model.process_pending().notes_seen, 7)
            with self.assertRaises(RuntimeError):
                model.configure(settings)

    def test_make_awesome_is_pure_reversible_and_respects_locks(self):
        settings = GenerativeSettings(lock_reverb=True, lock_feedback=True, freeze_learning=True)
        base = deep_sea()
        model = controller(settings, base)
        snapshot = model.snapshot()
        memory = model.export_model()
        new_fx, new_settings, explanation = make_awesome(base, settings, snapshot, False)
        self.assertEqual(new_fx.reverb, base.reverb)
        self.assertEqual(new_fx.decay_seconds, base.decay_seconds)
        self.assertEqual(new_fx.feedback, base.feedback)
        self.assertTrue(new_settings.adaptive)
        self.assertFalse(new_settings.predictive)
        self.assertTrue(new_settings.freeze_learning)
        self.assertEqual(model.snapshot(), snapshot)
        self.assertEqual(model.export_model(), memory)
        self.assertEqual(snapshot.settings, settings)
        self.assertIn('Moss Bloom', explanation)
        self.assertIn('reverb + decay', explanation)
        self.assertIn('feedback', explanation)
        for density, label in ((.5, 'Sparse'), (8, 'Dense')):
            proposal, enabled, why = make_awesome(base, settings, replace(snapshot, density=density), True)
            self.assertTrue(enabled.predictive)
            self.assertIn(label, why)
            for field in ('enabled', 'decay_seconds', 'noise_cut_db'):
                self.assertEqual(getattr(proposal, field), getattr(base, field))
        bypass, _, _ = make_awesome(FXSettings(), settings, snapshot, True)
        self.assertFalse(bypass.enabled)

    def test_make_awesome_default_is_a_pronounced_target_without_click_creep(self):
        settings, base = GenerativeSettings(), FXSettings()
        snapshot = controller(settings, base).snapshot()
        proposed, enabled, explanation = make_awesome(base, settings, snapshot, False)
        # Previous neutral nudges were +.03 reverb, +.02 delay, and -5% tone.
        # A curated treatment changes several independent dimensions strongly.
        self.assertGreater(proposed.reverb - base.reverb, .03 * 5)
        self.assertGreater(proposed.delay - base.delay, .02 * 5)
        self.assertGreater(base.tone_hz - proposed.tone_hz, base.tone_hz * .05 * 5)
        self.assertGreater(proposed.decay_seconds - base.decay_seconds, 2)
        self.assertGreaterEqual(enabled.fx_influence, .7)
        self.assertGreaterEqual(enabled.arp_influence, .8)
        self.assertIn('eighth-note', explanation)
        for _ in range(8):
            repeated, enabled, _ = make_awesome(proposed, enabled, snapshot, False)
            self.assertEqual(repeated, proposed)
        self.assertFalse(proposed.enabled)

    def test_make_awesome_four_distinct_tempo_linked_textures(self):
        settings = GenerativeSettings(lock_feedback=False)
        base = FXSettings(enabled=True)
        snapshot = controller(settings, base).snapshot()
        outputs = [make_awesome(base, settings, snapshot, False, bpm=120, variation=index)
                   for index in range(4)]
        self.assertEqual([item[2].split(':')[0] for item in outputs],
                         ['Moss Bloom', 'Prism Pulse', 'Deep Drift', 'Orbit'])
        for result, expected in zip(outputs, (250, 375, 500, 500 / 3)):
            self.assertAlmostEqual(result[0].delay_ms, expected)
        self.assertEqual(len({result[0].decay_seconds for result in outputs}), 4)
        self.assertEqual(len({result[0].tone_hz for result in outputs}), 4)
        self.assertEqual(len({result[0].reverb for result in outputs}), 4)
        self.assertEqual(len({result[0].delay for result in outputs}), 4)
        self.assertEqual(len({result[0].feedback for result in outputs}), 4)
        self.assertEqual(len({result[1].seed for result in outputs}), 4)
        for index in range(4):
            exact = make_awesome(base, settings, snapshot, False, bpm=120, variation=index)
            cycled = make_awesome(base, settings, snapshot, False, bpm=120, variation=index + 4)
            self.assertEqual(exact, outputs[index])
            self.assertEqual(cycled, exact)
            faster = make_awesome(base, settings, snapshot, False, bpm=160, variation=index)[0]
            self.assertAlmostEqual(faster.delay_ms / exact[0].delay_ms, .75)

    def test_make_awesome_activity_chooses_the_initial_treatment(self):
        settings, base = GenerativeSettings(), FXSettings()
        snapshot = controller(settings, base).snapshot()
        cases = (({'density': 5, 'mean_velocity': 75, 'mean_note': 60}, 'Prism Pulse'),
                 ({'density': 1, 'mean_velocity': 110, 'mean_note': 60}, 'Prism Pulse'),
                 ({'density': 1, 'mean_velocity': 75, 'mean_note': 48}, 'Deep Drift'),
                 ({'density': 1, 'mean_velocity': 45, 'mean_note': 60}, 'Deep Drift'),
                 ({'density': 1, 'mean_velocity': 75, 'mean_note': 84}, 'Orbit'),
                 ({'density': 1, 'mean_velocity': 75, 'mean_note': 60}, 'Moss Bloom'))
        for features, expected in cases:
            with self.subTest(features=features):
                result = make_awesome(base, settings, replace(snapshot, **features), False)
                self.assertTrue(result[2].startswith(expected + ':'))

    def test_make_awesome_family_locks_preserve_timing_and_decay(self):
        base = FXSettings(enabled=True, reverb=.07, decay_seconds=.7, delay=.09,
                          delay_ms=123, tone_hz=3333, feedback=.13, noise_cut_db=-67)
        settings = GenerativeSettings(lock_feedback=False)
        snapshot = controller(settings, base).snapshot()
        families = (('lock_reverb', ('reverb', 'decay_seconds')),
                    ('lock_delay', ('delay', 'delay_ms', 'stereo_spread', 'echo_pattern')),
                    ('lock_tone', ('tone_hz',)), ('lock_feedback', ('feedback',)))
        for lock, preserved in families:
            for variation in range(4):
                locked = replace(settings, **{lock: True})
                result, _, explanation = make_awesome(base, locked, snapshot, True, variation=variation)
                for field in preserved:
                    self.assertEqual(getattr(result, field), getattr(base, field))
                self.assertIn('Kept locked:', explanation)
                self.assertEqual(result.noise_cut_db, base.noise_cut_db)
                self.assertEqual(result.enabled, base.enabled)
        all_locked = replace(settings, **{lock: True for lock, _ in families})
        for variation in range(4):
            self.assertEqual(make_awesome(base, all_locked, snapshot, True, variation=variation)[0], base)

    def test_make_awesome_adds_distinct_repeatable_stereo_identities(self):
        settings = GenerativeSettings()
        base = FXSettings(enabled=True, stereo_spread=.15, echo_pattern='orbit')
        snapshot = controller(settings, base).snapshot()
        proposed = [make_awesome(base, settings, snapshot, False, variation=i)[0] for i in range(4)]
        self.assertEqual([p.echo_pattern for p in proposed], ['cascade', 'pingpong', 'pingpong', 'orbit'])
        self.assertTrue(all(p.stereo_spread >= .8 for p in proposed))
        self.assertEqual(base.stereo_spread, .15)
        for i, effect in enumerate(proposed):
            self.assertEqual(make_awesome(effect, settings, snapshot, False, variation=i)[0], effect)
        frozen = replace(settings, lock_delay=True)
        for i in range(4):
            effect = make_awesome(base, frozen, snapshot, False, variation=i)[0]
            self.assertEqual((effect.delay, effect.delay_ms, effect.stereo_spread, effect.echo_pattern),
                             (base.delay, base.delay_ms, base.stereo_spread, base.echo_pattern))

    def test_make_awesome_bounds_and_tempo_validation(self):
        settings = GenerativeSettings(seed=2**32 - 1, fx_influence=1, arp_influence=1,
                                      lock_feedback=False, freeze_learning=True)
        base = FXSettings()
        snapshot = controller(settings, base).snapshot()
        for bpm in (60, 96, 160):
            for variation in range(4):
                effect, updated, explanation = make_awesome(base, settings, snapshot, True,
                                                           bpm=bpm, variation=variation)
                self.assertEqual(FXSettings(**effect.__dict__), effect)
                self.assertEqual(GenerativeSettings.from_dict(updated.to_dict()), updated)
                self.assertEqual(updated.fx_influence, 1)
                self.assertEqual(updated.arp_influence, 1)
                self.assertTrue(updated.freeze_learning)
                self.assertEqual(updated.surprise, settings.surprise)
                if bpm == 60 and variation == 2:
                    self.assertEqual(effect.delay_ms, 900)
                    self.assertIn('capped at 900', explanation)
        for bpm in (59, 161, True, float('nan'), float('inf'), '96'):
            with self.assertRaises(ValueError):
                make_awesome(base, settings, snapshot, False, bpm=bpm)
        for variation in (-1, True, .5, '1'):
            with self.assertRaises(ValueError):
                make_awesome(base, settings, snapshot, False, variation=variation)

    def test_make_awesome_seed_variation_preserves_learned_statistics(self):
        settings = GenerativeSettings(predictive=True, surprise=.4)
        model = controller(settings)
        learned = train(model)
        memory = model.export_model()
        plans = []
        for variation in range(4):
            _, updated, _ = make_awesome(FXSettings(), settings, learned, False, variation=variation)
            self.assertTrue(updated.predictive)
            restored = controller(updated)
            restored.import_model(memory)
            plans.append(restored.snapshot().plan.intervals)
            self.assertEqual(restored.export_model(), memory)
        self.assertEqual(len(set(plans)), 4)
        self.assertEqual(model.snapshot(), learned)
        self.assertEqual(model.export_model(), memory)


if __name__ == '__main__':
    unittest.main()
