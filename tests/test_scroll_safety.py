"""Real Tk event routing, immediately withdrawn; no devices or input injection."""
import gc
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock
from synth_workshop.ui import Workshop
from synth_workshop.pedal_ui import RotaryDial
from test_pedal_ui import COLORS


class ScrollSafetyTests(TestCase):
    def setUp(self):
        self.root=tk.Tk();self.root.withdraw()
        self.app=Workshop.__new__(Workshop);self.app.root=self.root
        self.app.workspace_view='Workshop'
        self.app.editor_canvas=tk.Canvas(self.root,height=100,yscrollincrement=24,scrollregion=(0,0,300,3000))
        self.app.playroom=SimpleNamespace(canvas=tk.Canvas(self.root,height=100,yscrollincrement=24,scrollregion=(0,0,300,3000)))
        self.root.bind('<MouseWheel>',self.app._scroll_board)
        self.root.bind('<Button-4>',self.app._scroll_board)
        self.root.bind('<Button-5>',self.app._scroll_board)

    def tearDown(self):
        self.root.destroy();self.app=None;self.root=None;gc.collect()

    def wheel(self,widget,event='<MouseWheel>',delta=-120):
        self.root.update_idletasks()
        widget.event_generate(event,**({'delta':delta} if event=='<MouseWheel>' else {}))
        self.root.update()

    def test_native_bug_reproduces_then_guard_prevents_selection_and_scrolls(self):
        value=tk.StringVar(self.root,'Wood');chosen=Mock()
        combo=ttk.Combobox(self.root,values=('Wood','Glass','Pad'),textvariable=value,state='readonly')
        combo.bind('<<ComboboxSelected>>',chosen)
        self.wheel(combo);self.assertEqual(value.get(),'Glass');chosen.assert_called_once()
        value.set('Wood');chosen.reset_mock();self.app._install_scroll_guards()
        self.app.editor_canvas.yview_moveto(.4);before=self.app.editor_canvas.yview()[0]
        self.wheel(combo)
        self.assertEqual(value.get(),'Wood');chosen.assert_not_called()
        self.assertGreater(self.app.editor_canvas.yview()[0],before)

    def test_closed_selectors_spinners_and_sliders_never_edit_on_wheel(self):
        for cls in (ttk.Combobox,ttk.Spinbox,tk.Spinbox,ttk.Scale,tk.Scale):
            variable=tk.DoubleVar(self.root,2)
            options={'values':(1,2,3),'textvariable':variable} if cls is ttk.Combobox else (
                {'from_':0,'to':10,'textvariable':variable} if cls in (ttk.Spinbox,tk.Spinbox) else {'from_':0,'to':10,'variable':variable})
            widget=cls(self.root,**options);self.app._install_scroll_guards()
            for delta in (-240,-120,-30,30,120,240):self.wheel(widget,delta=delta)
            for event in ('<Button-4>','<Button-5>'):self.wheel(widget,event)
            self.assertEqual(variable.get(),2,cls.__name__)

    def test_wheel_over_rotary_scrolls_active_page_without_sound_callback(self):
        value=tk.DoubleVar(self.root,.35);changed=Mock()
        dial=RotaryDial(self.root,'Space','Reverb',value,0,1,.35,changed,COLORS,str)
        self.app._install_scroll_guards()
        for view,canvas in (('Workshop',self.app.editor_canvas),('Playroom',self.app.playroom.canvas)):
            self.app.workspace_view=view;canvas.yview_moveto(.4);before=canvas.yview()[0]
            # Unmapped Canvas events do not bubble through Tk's toplevel tag.
            # Check the routing directly here; the private-desktop integration
            # check dispatches actual events over mapped application controls.
            self.assertEqual(dial.canvas.bind('<MouseWheel>'),'')
            self.app._scroll_board(SimpleNamespace(widget=dial.canvas,delta=-120))
            self.assertGreater(canvas.yview()[0],before)
            self.assertEqual(value.get(),.35);changed.assert_not_called()

    def test_native_dropdown_list_and_explicit_selection_are_preserved(self):
        items=tuple(str(i) for i in range(30));chosen=Mock()
        combo=ttk.Combobox(self.root,values=items,state='readonly');combo.current(0)
        combo.bind('<<ComboboxSelected>>',chosen)
        bindings=self.root.bind_class('TCombobox')
        self.app._install_scroll_guards()
        self.assertEqual(self.root.bind_class('TCombobox'),bindings)
        # Create the native popup but never post/map it or move focus.
        popup=self.root.tk.call('ttk::combobox::PopdownWindow',str(combo));listing=str(popup)+'.f.l'
        self.root.tk.call(listing,'insert',0,*items)
        self.assertIn('Listbox',self.root.tk.call('bindtags',listing))
        self.assertEqual(self.root.tk.call('bind',listing,'<MouseWheel>'),'')
        self.assertIn('yview scroll',self.root.bind_class('Listbox','<MouseWheel>'))
        self.assertEqual(combo.get(),'0');chosen.assert_not_called()
        self.root.tk.call('ttk::combobox::SelectEntry',str(combo),2);self.root.update()
        self.assertEqual(combo.get(),'2');chosen.assert_called_once()
        self.assertEqual(self.root.state(),'withdrawn')
