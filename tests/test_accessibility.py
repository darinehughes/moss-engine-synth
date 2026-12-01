"""Functional recovery, silent setup and text editing; no devices or windows."""
from dataclasses import replace
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock
import tkinter as tk
from synth_workshop.getting_started import starter_pipeline,performance_summary,PATHS
from synth_workshop.access_panel import AccessPanel
from synth_workshop.generative import GenerativeSettings
from synth_workshop.duet import DuetSettings
from synth_workshop.drums import drum_patterns
from test_pipeline import WorkshopFixture,complete_pipeline
from test_live_panel import Variable


class AccessTests(TestCase):
    def test_guided_paths_are_valid_and_groove_has_matching_three_four(self):
        for key in PATHS:
            p=starter_pipeline(key);self.assertEqual(type(p).from_dict(p.to_dict()),p)
        groove=starter_pipeline('groove')
        self.assertEqual(groove.sequence.meter,groove.drums.meter);self.assertEqual(groove.arp.bpm,104)
        self.assertFalse(groove.arp.enabled or groove.duet.enabled)
        self.assertTrue(starter_pipeline('partner').duet.enabled)
        with self.assertRaises(ValueError):starter_pipeline('anything')

    def test_prepare_and_swap_restore_complete_sound_without_playing(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app;app.apply_pipeline(complete_pipeline())
                app.access_panel=SimpleNamespace(guide=Variable(value=''),recovery=Variable(value=''),restore_button=Mock(),now=Variable(value=''))
                app.performance_status=Variable(value='')
                before=app.pipeline_snapshot()
                app.prepare_path('groove');prepared=app.pipeline_snapshot()
                self.assertEqual(prepared,starter_pipeline('groove'))
                app.restore_previous_sound();self.assertEqual(app.pipeline_snapshot(),before)
                app.restore_previous_sound();self.assertEqual(app.pipeline_snapshot(),prepared)
                app.controller.submit.assert_not_called();app.player.play.assert_not_called()
                self.assertFalse(app.live.drums.snapshot[0] or app.live.sequencer.snapshot[0])
                fixture.assert_no_hardware(self)
            finally:fixture.close()

    def test_bad_restore_capture_does_not_destroy_previous_point(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app;app.keep_restore_point();before=app._recovery_sound
                app.bpm.set('not a tempo');app.keep_restore_point()
                self.assertEqual(app._recovery_sound,before)
                self.assertIn('numeric edit',app.status.get())
            finally:fixture.close()

    def test_numeric_editor_validates_before_changing_parameter(self):
        root=tk.Tcl();status=Mock();callback=Mock();value=tk.DoubleVar(root,0.5)
        panel=AccessPanel(root,SimpleNamespace(status=SimpleNamespace(set=status)))
        panel.bindings={'Amount':(value,0,1,callback)};panel.selection.set('Amount')
        for invalid in ('nan','inf','-1','2','word'):
            panel.value.set(invalid);panel.commit();self.assertEqual(value.get(),.5)
        callback.assert_not_called()
        panel.value.set('.8');panel.commit();self.assertEqual(value.get(),.8);callback.assert_called_once_with(.8)

    def test_drums_text_editor_supports_all_meters_and_undo_without_audition(self):
        from synth_workshop.drum_panel import DrumPanel
        root=tk.Tcl();hit=Mock();changed=Mock();p=DrumPanel(root,changed,Mock(),hit,Mock(),Mock(),Mock())
        for pattern in drum_patterns().values():
            p.apply(pattern);p.edit_lane.set(p.lane_names[6]);p.edit_step.set(str(len(pattern.tracks[0])));p.select_text()
            p.edit_velocity.set('117');p.commit_text();self.assertEqual(p.current().tracks[6][-1],117)
            p.undo();self.assertEqual(p.current(),pattern)
            p.toggle_selected_mute();self.assertTrue(p.current().muted[6])
            self.assertIn('muted',p.selection_text.get())
            before=p.current();p.edit_velocity.set('128');p.commit_text();self.assertEqual(p.current(),before)
        hit.assert_not_called()

    def test_piano_arrow_selection_is_silent_and_enter_is_explicit(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app;app.octave=Variable(value='C4-C5');app.note_text=Variable(value='');app.play=Mock()
                for _ in range(40):app.keyboard_select(1)
                self.assertEqual(app.root_note,72);app.play.assert_not_called()
                app.keyboard_play();app.play.assert_called_once()
                fixture.assert_no_hardware(self)
            finally:fixture.close()

    def test_status_distinguishes_waiting_prediction_and_selected_follow_source(self):
        base=dict(sequence=False,drums=False,arp_enabled=False,arp_active=False,
                  duet=DuetSettings(),partner_active=False,audition='Together',
                  settings=GenerativeSettings(predictive=True),transitions=0,fx_enabled=False,midi_connected=False)
        routing,detail=performance_summary(**base)
        self.assertIn('stopped',routing);self.assertIn('no note player enabled',detail);self.assertIn('gathering notes',detail)
        routing,detail=performance_summary(**dict(base,duet=DuetSettings(enabled=True,follow='Sequencer'),transitions=12))
        self.assertIn('Duet: waiting / sequence',routing);self.assertIn('model ready',detail)
        routing,detail=performance_summary(**dict(base,arp_enabled=True,arp_active=False,settings=GenerativeSettings(predictive=True,freeze_learning=True)))
        self.assertIn('Arp: waiting',routing);self.assertIn('Learning: paused',detail)
