"""First music without devices: setup, audition routing, recovery and preferences."""
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from unittest import TestCase
from unittest.mock import Mock
from synth_workshop.playroom import PlayRoom,load_view,save_view,CHORDS
from test_pipeline import WorkshopFixture,complete_pipeline
from test_live_panel import Variable


class PlayroomTests(TestCase):
    def test_missing_corrupt_or_unbounded_preference_uses_playroom(self):
        with TemporaryDirectory() as folder:
            p=Path(folder)/'interface.json'
            self.assertEqual(load_view(p),'Playroom');self.assertFalse(p.exists())
            for data in (b'no',b'[]',b'{"version":true,"view":"Workshop"}',b'{"version":2,"view":"Workshop"}',b'x'*4097):
                p.write_bytes(data);self.assertEqual(load_view(p),'Playroom')

    def test_workspace_preference_roundtrip_does_not_touch_sounds(self):
        with TemporaryDirectory() as folder:
            p=Path(folder)/'interface.json';sound=Path(folder)/'my-sound.json';sound.write_text('untouched')
            save_view(p,'Workshop');self.assertEqual(load_view(p),'Workshop')
            with self.assertRaises(ValueError):save_view(p,'anything')
            self.assertEqual(load_view(p),'Workshop');self.assertEqual(sound.read_text(),'untouched')
            save_view(p,'Playroom');self.assertEqual(load_view(p),'Playroom')

    def make_room(self,app):
        app.octave=Variable(value='C4-C5');app.note_text=Variable(value='')
        room=PlayRoom(tk.Tcl(),app)
        return room

    def test_every_setup_is_silent_and_undo_restores_full_sound(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app;room=self.make_room(app);app.apply_pipeline(complete_pipeline())
                for mode in ('instrument','groove','duet'):
                    before=app.pipeline_snapshot();room.prepare(mode)
                    self.assertEqual(room.mode,mode);self.assertEqual(app.shape.get(),'Single note')
                    self.assertFalse(app.live.sequencer.snapshot[0] or app.live.drums.snapshot[0])
                    room.restore();self.assertEqual(app.pipeline_snapshot(),before)
                app.show_error.assert_not_called();app.controller.submit.assert_not_called();app.player.play.assert_not_called()
                fixture.assert_no_hardware(self)
            finally:fixture.close()

    def test_audition_action_matches_setup_and_restores_piano_shape(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app;room=self.make_room(app)
                app.play=Mock();app.play_sequence=Mock();app.play_drums=Mock()
                app.shape.set('Single note')
                room.mode='groove';room.play();app.play_drums.assert_called_once_with(True)
                room.mode='duet';room.play();app.play_sequence.assert_called_once()
                room.mode='instrument';app.play.side_effect=lambda:self.assertEqual(app.shape.get(),'Little coastal phrase')
                room.play();self.assertEqual(app.shape.get(),'Single note')
                app.play.side_effect=RuntimeError('failed audition')
                with self.assertRaises(RuntimeError):room.play()
                self.assertEqual(app.shape.get(),'Single note');fixture.assert_no_hardware(self)
            finally:fixture.close()

    def test_chord_pads_are_explicit_and_do_not_change_piano_mode(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app;room=self.make_room(app);before=app.pipeline_snapshot();app.shape.set('Single note')
                for _,note,shape in CHORDS:
                    app.play=Mock(side_effect=lambda:self.assertEqual(app.shape.get(),shape))
                    room.chord(note,shape);app.play.assert_called_once();self.assertEqual(app.root_note,note)
                    self.assertEqual(app.shape.get(),'Single note');self.assertEqual(app.pipeline_snapshot(),before)
                fixture.assert_no_hardware(self)
            finally:fixture.close()

    def test_your_turn_keeps_the_demo_band_and_routes_to_human_without_playback(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app;room=self.make_room(app);room.prepare('duet')
                self.assertEqual(app.live.duet_settings.follow,'Sequencer')
                room.follow_me()
                self.assertEqual(app.live.duet_settings.follow,'My playing')
                self.assertEqual(app.live.duet_settings.mode,'Chords & bass')
                self.assertEqual(app.duet_panel.current(),app.live.duet_settings)
                self.assertEqual(room.mode,'follow');app.show_error.assert_not_called()
                app.controller.submit.assert_not_called();fixture.assert_no_hardware(self)
            finally:fixture.close()

    def test_returning_to_playroom_preserves_custom_work(self):
        with TemporaryDirectory() as folder:
            fixture=WorkshopFixture(folder)
            try:
                app=fixture.app;room=self.make_room(app);app.apply_pipeline(complete_pipeline());before=app.pipeline_snapshot()
                room.use_current();self.assertEqual(app.pipeline_snapshot(),before);self.assertEqual(room.mode,'current')
                fixture.assert_no_hardware(self)
            finally:fixture.close()
