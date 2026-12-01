"""Ordinary text controls complement the graphical pedal and grid interfaces.

Tk assistive-technology exposure is platform dependent; this is not a claim of
screen-reader certification. All fields support focus and keyboard editing.
"""
import math
import tkinter as tk
from tkinter import ttk
from .getting_started import PATHS
from .lore_ui import panel_heading


class AccessPanel:
    def __init__(self,root,app):
        self.app=app;self.root=root;self.bindings={};self._trace=None;self._watched=None
        self.selection=tk.StringVar(root,'');self.value=tk.StringVar(root,'')
        self.range_text=tk.StringVar(root,'');self.guide=tk.StringVar(root,'Choose a starting point. It prepares settings without starting playback; Restore previous sound brings your setup back.')
        self.now=tk.StringVar(root,'Drums and sequence stopped. No automatic playback.')
        self.recovery=tk.StringVar(root,'No restore point yet. Preparing or loading a complete sound remembers the previous one.')
        self.restore_button=None

    def build(self,parent):
        frame=ttk.Frame(parent,padding=14,style='Card.TFrame');frame.grid(row=0,column=0,sticky='ew');frame.columnconfigure(0,weight=1)
        panel_heading(frame,'Start').grid(row=0,column=0,sticky='ew')
        self.art=ttk.Label(frame,style='Card.TLabel')
        self.art.grid(row=0,column=1,rowspan=2,padx=(12,0),sticky='ne')
        try:
            from PIL import Image,ImageTk
            from .paths import app_root
            with Image.open(app_root()/'art/pantheon-companions.png') as source:
                picture=source.copy();picture.thumbnail((220,124))
            self._art_image=ImageTk.PhotoImage(picture,master=self.root);self.art.configure(image=self._art_image)
        except (ImportError,OSError,tk.TclError):self.art.configure(text='PANTHEON / HEARTH PATHS')
        paths=ttk.Frame(frame,style='Card.TFrame');paths.grid(row=1,column=0,sticky='w',pady=6)
        for key,(title,_,_) in PATHS.items():
            ttk.Button(paths,text=title,command=lambda key=key:self.app.prepare_path(key)).pack(anchor='w',fill='x',pady=3)
        ttk.Label(frame,textvariable=self.guide,style='CardAccent.TLabel',wraplength=820).grid(row=2,column=0,columnspan=2,sticky='w',pady=8)
        actions=ttk.Frame(frame,style='Card.TFrame');actions.grid(row=3,column=0,columnspan=2,sticky='w',pady=4)
        for title,command in (('Play selected note',self.app.play),('Play Together',lambda:self.app.play_drums(True)),('Open Duet',lambda:self.app.show_page('duet')),('STOP / fade',self.app.fade_stop)):
            ttk.Button(actions,text=title,command=command).pack(side='left',padx=(0,8))
        ttk.Label(frame,text='WHAT IS HAPPENING',style='CardHeading.TLabel').grid(row=4,column=0,columnspan=2,sticky='w',pady=(15,5))
        ttk.Label(frame,textvariable=self.now,style='Card.TLabel',wraplength=820).grid(row=5,column=0,columnspan=2,sticky='w')
        ttk.Label(frame,text='EDIT WITHOUT THE KNOBS',style='CardHeading.TLabel').grid(row=6,column=0,columnspan=2,sticky='w',pady=(15,5))
        fields=ttk.Frame(frame,style='Card.TFrame');fields.grid(row=7,column=0,columnspan=2,sticky='ew')
        from .ui import CONTROL_ROWS
        from .effects_panel import ROWS
        from .presets import BOUNDS
        for name,title,hint,low,high in CONTROL_ROWS:
            low,high=BOUNDS[name]
            self.bindings['Instrument / '+title]=(self.app.values[name],low,high,lambda value,name=name:self.app.control_changed(name))
        for name,title,low,high in ROWS:
            self.bindings['FX / '+title]=(self.app.effects.values[name],low,high,lambda value:self.app.effects.changed())
        ttk.Label(fields,text='Parameter',style='Card.TLabel').pack(side='left',padx=(0,6))
        self.choice=ttk.Combobox(fields,textvariable=self.selection,values=tuple(self.bindings),state='readonly',width=32)
        self.choice.pack(side='left',padx=(0,10));self.choice.bind('<<ComboboxSelected>>',lambda event:self.select())
        ttk.Label(fields,text='Value',style='Card.TLabel').pack(side='left',padx=(0,6))
        self.entry=ttk.Entry(fields,textvariable=self.value,width=10,name='parameter_value');self.entry.pack(side='left',padx=(0,8))
        self.entry.bind('<Return>',lambda event:self.commit())
        ttk.Button(fields,text='Apply value',command=self.commit).pack(side='left')
        ttk.Label(frame,textvariable=self.range_text,style='Hint.TLabel',wraplength=820).grid(row=8,column=0,columnspan=2,sticky='w',pady=6)
        ttk.Label(frame,text='Select a field, type a value, then Apply or Enter. FX must be enabled to hear its changes. Sequence and Drums also have text step editors below their grids.',style='Hint.TLabel',wraplength=820).grid(row=9,column=0,columnspan=2,sticky='w')
        recovery=ttk.Frame(frame,style='Card.TFrame');recovery.grid(row=10,column=0,columnspan=2,sticky='w',pady=(15,5))
        ttk.Button(recovery,text='Keep restore point',command=self.app.keep_restore_point).pack(side='left',padx=(0,8))
        self.restore_button=ttk.Button(recovery,text='Restore previous sound',command=self.app.restore_previous_sound,state='disabled');self.restore_button.pack(side='left')
        ttk.Label(frame,textvariable=self.recovery,style='Hint.TLabel',wraplength=820).grid(row=11,column=0,columnspan=2,sticky='w',pady=5)
        ttk.Label(frame,text='SAVE THE RIGHT THING',style='CardHeading.TLabel').grid(row=12,column=0,columnspan=2,sticky='w',pady=(12,5))
        ttk.Label(frame,text='Save sound: instrument + all FX + arp + drums + sequence + Duet + learned model.\nSave instrument: one voice only. Save FX: effects only. WAV/MIDI export music, not an editable MESI setup.',style='Card.TLabel',wraplength=820).grid(row=13,column=0,columnspan=2,sticky='w')
        ttk.Button(frame,text='Save complete sound...',command=self.app.save_pipeline).grid(row=14,column=0,columnspan=2,sticky='w',pady=8)
        ttk.Label(frame,text='KEYBOARD GUIDE',style='CardHeading.TLabel').grid(row=15,column=0,columnspan=2,sticky='w',pady=(12,5))
        ttk.Label(frame,text='Tab / Shift+Tab move focus. F1 opens this guide. Ctrl+1..9 jump to Pedal, Start, Sound, FX, Drums, Sequence, Duet, Generative and MIDI. Ctrl+Shift+S saves a complete sound; Ctrl+O loads one. Escape stops all parts.\nPiano: Left/Right select silently; Enter/Space plays. Knobs: arrows adjust; Home/End choose limits. Step grids: arrows select; their text editors provide direct values. Undo/Redo in each grid restores its edits. Restore previous sound recovers a loaded/replaced complete setup.',style='Hint.TLabel',wraplength=820).grid(row=16,column=0,columnspan=2,sticky='w')
        self.selection.set(next(iter(self.bindings)));self.select()

    def select(self):
        if self._watched is not None:self._watched.trace_remove('write',self._trace)
        variable,low,high,_=self.bindings[self.selection.get()]
        self._watched=variable;self._trace=variable.trace_add('write',lambda *args:self.refresh())
        self.range_text.set(f'Allowed range: {low:g} to {high:g}. Changes apply only when you press Apply or Enter.')
        self.refresh()

    def refresh(self):self.value.set(f'{self._watched.get():g}')

    def commit(self):
        try:
            variable,low,high,callback=self.bindings[self.selection.get()];value=float(self.value.get())
            if not math.isfinite(value) or not low<=value<=high:raise ValueError(f'Use a value from {low:g} to {high:g}.')
            variable.set(value);callback(value);self.app.status.set(self.selection.get()+f' set to {value:g}.')
        except (ValueError,tk.TclError) as error:self.app.status.set(str(error))
        return 'break'
