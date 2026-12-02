"""Musical scene controls, recovery, and predictive wet-space integration."""
from dataclasses import asdict, replace
import unittest
from unittest.mock import Mock, patch
from synth_workshop.effects import FXSettings
from synth_workshop.soundscapes import SOUNDSCAPES, DREAM_SCENES, TIPS, SPACE_FIELDS, DEPTH_FIELDS, choose_soundscape, soundscape_depth
from synth_workshop.soundscape_panel import SoundscapePanel
from synth_workshop.awesome_blend import scale_awesome
from synth_workshop.generative import GenerativeController, GenerativeSettings, make_awesome


class Var:
    def __init__(self, root=None, value=None):self.value = value
    def get(self):return self.value
    def set(self, value):self.value = value


class SoundscapeTests(unittest.TestCase):
    def setUp(self):
        self.original = FXSettings(enabled=True, fuzz_mix=.4, fuzz_drive=.6,
                                   comp_mix=.7, tremolo_depth=.15, reverb=.1)

    def test_scenes_are_distinct_complete_and_explain_how_to_play_them(self):
        self.assertEqual(len(DREAM_SCENES), 4)
        self.assertEqual(len(SOUNDSCAPES), 12)
        self.assertEqual(set(TIPS), set(SOUNDSCAPES))
        self.assertEqual(len(set(DREAM_SCENES.values())), 4)
        for name, scene in DREAM_SCENES.items():
            self.assertGreater(scene.reverse+scene.prism, 0)
            self.assertGreater(len(TIPS[name]), 40)
            self.assertEqual(FXSettings(**asdict(scene)), scene)

    def test_only_ambience_changes_and_depth_keeps_timing_fixed(self):
        for name in SOUNDSCAPES:
            scene = choose_soundscape(self.original, name)
            for field in asdict(self.original):
                if field not in SPACE_FIELDS and field != 'enabled':
                    self.assertEqual(getattr(scene, field), getattr(self.original, field))
            for amount in (0, .25, .75, 1):
                blended = soundscape_depth(scene, amount)
                for field in asdict(scene):
                    expected = getattr(scene, field)*amount if field in DEPTH_FIELDS else getattr(scene, field)
                    self.assertEqual(getattr(blended, field), expected)
        with self.assertRaises(ValueError):soundscape_depth(scene, float('nan'))
        with self.assertRaises(ValueError):choose_soundscape(self.original, 'Unknown')

    def panel(self):
        app = Mock();app.status = Var(value='')
        state = [self.original]
        app.effects.current.side_effect = lambda:state[0]
        app.effects.apply.side_effect = lambda fx:state.__setitem__(0, fx)
        with patch('synth_workshop.soundscape_panel.tk.StringVar', Var), patch('synth_workshop.soundscape_panel.tk.DoubleVar', Var):
            panel = SoundscapePanel(None, app)
        return panel, app, state

    def test_browsing_scenes_is_silent_and_one_undo_restores_original_effects(self):
        panel, app, state = self.panel()
        for name in DREAM_SCENES:
            panel.choice.set(name);panel.choose()
            self.assertEqual(panel._before, self.original)
            self.assertEqual(state[0], choose_soundscape(self.original, name))
        self.assertEqual(set(call[0] for call in app.method_calls), {'effects.current', 'effects.apply'})
        panel.undo()
        self.assertEqual(state[0], self.original)
        self.assertIsNone(panel._target)

    def test_depth_is_not_cumulative_and_external_load_prevents_stale_edits(self):
        panel, app, state = self.panel()
        panel.choice.set('Night Lens Prism');panel.choose();target=state[0]
        for value in ('30', '70', '30'):
            panel.depth.set(float(value));panel.change_depth(value)
            self.assertEqual(state[0], soundscape_depth(target, float(value)/100))
        external = FXSettings(enabled=True, delay=.1, reverse=.3)
        state[0] = external
        panel.change_depth('80');panel.undo()
        self.assertEqual(state[0], external)
        self.assertIsNone(panel._target)

    def test_new_selection_after_external_change_rebases_undo(self):
        panel, app, state = self.panel()
        panel.choice.set('Moss Dreamwalk');panel.choose()
        external = FXSettings(enabled=True, delay=.3, prism=.2)
        state[0] = external
        panel.choice.set('Broken Choir Halo');panel.choose();panel.undo()
        self.assertEqual(state[0], external)

    def test_awesome_amount_scales_both_new_returns_and_lock_protects_them(self):
        settings = GenerativeSettings()
        model = GenerativeController(settings, threaded=False);self.addCleanup(model.close)
        base = replace(self.original, reverse=.61, prism=.37)
        for variation in range(4):
            fx, gs, text = make_awesome(base, settings, model.snapshot(), False, variation=variation)
            self.assertGreater(fx.reverse+fx.prism, 0)
            wet, _ = scale_awesome((fx, gs), .3)
            self.assertAlmostEqual(wet.reverse, fx.reverse*.3)
            self.assertAlmostEqual(wet.prism, fx.prism*.3)
            locked, _, _ = make_awesome(base, replace(settings, lock_reverb=True), model.snapshot(), False, variation=variation)
            self.assertEqual((locked.reverse, locked.prism), (base.reverse, base.prism))

    def test_prediction_prepares_room_for_next_note_and_respects_space_lock(self):
        base = replace(self.original, reverse=.8, prism=.6)
        for locked in (False, True):
            model = GenerativeController(GenerativeSettings(predictive_fx=True, fx_influence=1, lock_reverb=locked), base, threaded=False)
            self.addCleanup(model.close)
            for index, note in enumerate((60, 62, 64, 66, 68, 70)):
                model.observe(note, 80, index*15000)
            model.process_pending();model.advance(90000-2400)
            fx = model.process_pending().effective_fx
            if locked:self.assertEqual((fx.reverse, fx.prism), (base.reverse, base.prism))
            else:
                self.assertLess(fx.reverse, base.reverse);self.assertLess(fx.prism, base.prism)
            model.reset_activity()
            self.assertEqual(model.snapshot().effective_fx, base)
