"""Device-free graphical editing gestures and undo with real Tcl variables."""
import tkinter as tk
from types import SimpleNamespace
from unittest.mock import Mock,MagicMock,patch
import unittest
from synth_workshop.piano_roll import PianoRoll
from synth_workshop.sequence_panel import SequencePanel
from synth_workshop.sequencer import SequencePattern,Step


class PianoRollTests(unittest.TestCase):
    def setUp(self):
        root=tk.Tcl();self.changed=Mock();self.play=Mock();self.stop=Mock()
        self.panel=SequencePanel(root,tk.StringVar(root,'96'),self.changed,Mock(),self.play,self.stop,Mock())
        canvas=MagicMock(spec=tk.Canvas);canvas.winfo_width.return_value=760
        with patch('synth_workshop.piano_roll.tk.Canvas',return_value=canvas):
            p=self.panel
            p.roll=PianoRoll(None,p.edit,p.select,p.begin,p.end,p.undo,p.redo,p.range_label.set)
        self.roll=p.roll;self.canvas=canvas
        p.apply(SequencePattern(steps=(Step(),)*16),notify=False)

    def point(self,step,note=None,velocity=None):
        r=self.roll;_,cw,rh=r.geometry()
        y=r.VTOP+r.VHEIGHT*(1-velocity/127) if velocity is not None else r.TOP+(r.base+r.ROWS-1-note+.5)*rh
        return SimpleNamespace(x=r.LEFT+(step+.5)*cw,y=y)

    def test_drag_note_across_time_pitch_undo_redo_and_erase(self):
        r=self.roll;p=self.panel
        r.press(self.point(0,60));r.drag(self.point(1,62));r.drag(self.point(3,67));r.release()
        pattern=p.current()
        self.assertEqual([s.note for s in pattern.steps[:4]],[None,None,None,67])
        p.undo();self.assertTrue(all(s.note is None for s in p.current().steps))
        p.redo();self.assertEqual(p.current(),pattern)
        r.press(self.point(3,67),erase=True);r.release()
        self.assertIsNone(p.current().steps[3].note)
        p.undo();self.assertEqual(p.current(),pattern)
        self.play.assert_not_called();self.stop.assert_not_called()

    def test_velocity_lane_keyboard_and_bounds(self):
        r=self.roll;p=self.panel
        r.press(self.point(2,64));r.release()
        r.press(self.point(2,velocity=40));r.drag(self.point(2,velocity=105));r.release()
        self.assertEqual(p.current().steps[2].velocity,105)
        p.undo();self.assertEqual(p.current().steps[2].velocity,Step().velocity)
        r.key('Up');self.assertEqual(p.current().steps[2].note,65)
        r.key('delete');self.assertIsNone(p.current().steps[2].note)
        self.assertIsNone(r.hit(0,0));self.assertIsNone(r.hit(759,100))
        r.shift(1000);self.assertEqual(r.base,72)
        r.shift(-1000);self.assertEqual(r.base,36)
        self.play.assert_not_called()

    def test_restore_clears_history_playhead_is_separate_and_history_bounded(self):
        p=self.panel;r=self.roll
        for i in range(40):p.edit('note',0,48+i%12)
        self.assertEqual(len(p._undo),32)
        before=p.current();p.update_status((True,7,True))
        self.assertEqual(r.playing,7);self.assertEqual(p.current(),before)
        self.assertIn('next loop',p.status.get())
        p.apply(SequencePattern(),notify=False);p.undo()
        self.assertEqual(p.current(),SequencePattern())
        p.update_status((False,0,False));self.assertEqual(r.playing,-1)
        self.play.assert_not_called();self.stop.assert_not_called()
