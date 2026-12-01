"""Graphical metered phrase editor; no audio or MIDI device access."""
from dataclasses import replace
import tkinter as tk
from .lore_ui import panel_heading, PATTERN_NAMES
from tkinter import ttk
from .sequencer import SequencePattern, Step, DIVISIONS
from .piano_roll import PianoRoll, note_label
from .time_signatures import METERS, checked_meter
from .pattern_library import factory_patterns

NOTES={'Rest':None, **{note_label(n):n for n in range(36,97)}}
LABELS={value:key for key,value in NOTES.items()}


class SequencePanel:
    def __init__(self, root, bpm, on_change, on_status, on_play, on_stop, on_export):
        self.root,self.bpm=root,bpm
        self.on_change,self.on_status=on_change,on_status
        self.on_play,self.on_stop,self.on_export=on_play,on_stop,on_export
        pattern=SequencePattern()
        bank=pattern.steps+(Step(),)*4
        self.notes=[tk.StringVar(root,LABELS[s.note]) for s in bank]
        self.velocities=[tk.StringVar(root,str(s.velocity)) for s in bank]
        self.meter=tk.StringVar(root,pattern.meter)
        self.library={entry.label:entry for entry in factory_patterns()}
        self.pattern_choice=tk.StringVar(root,next(iter(self.library)))
        self.pattern_hint=tk.StringVar(root,self.library[self.pattern_choice.get()].hint)
        self.pattern_name=tk.StringVar(root,next(iter(self.library)))
        self.division=tk.StringVar(root,pattern.division)
        self.gate=tk.DoubleVar(root,pattern.gate);self.swing=tk.DoubleVar(root,pattern.swing)
        self.status=tk.StringVar(root,'Stopped. Play Sequence starts the pattern; MIDI can play alongside it.')
        self.range_label=tk.StringVar(root,'');self.selected_label=tk.StringVar(root,'Step 1')
        self.selected_note=tk.StringVar(root,LABELS[pattern.steps[0].note])
        self.selected_velocity=tk.StringVar(root,str(pattern.steps[0].velocity))
        self.step_number=tk.StringVar(root,'1');self.step_choice=None
        self.loading=False;self.roll=None;self.selected=0;self._shown=None
        self._committed=pattern;self._undo=[];self._redo=[];self._gesture_before=None

    def build(self,parent):
        frame=ttk.Frame(parent,padding=14,style='Card.TFrame')
        frame.grid(row=0,column=0,sticky='ew');frame.columnconfigure(0,weight=1)
        panel_heading(frame, 'Sequencer').grid(row=0,column=0,sticky='w')
        toolbar=ttk.Frame(frame,style='Card.TFrame');toolbar.grid(row=1,column=0,sticky='w',pady=8)
        for label,action in (('Play Sequence',self.on_play),('Stop / fade',self.on_stop),
                             ('Undo',self.undo),('Redo',self.redo),('Fit notes',lambda:self.roll.fit()),
                             ('Octave -',lambda:self.roll.shift(-12)),('Octave +',lambda:self.roll.shift(12))):
            ttk.Button(toolbar,text=label,command=action).pack(side='left',padx=2)
        ttk.Label(toolbar,textvariable=self.range_label,style='Hint.TLabel').pack(side='left',padx=8)
        library=ttk.Frame(frame,style='Card.TFrame');library.grid(row=2,column=0,sticky='ew',pady=(0,8))
        ttk.Label(library,text='CHARTED PHRASES',style='CardHeading.TLabel').pack(side='left',padx=(0,8))
        choices=ttk.Combobox(library,textvariable=self.pattern_choice,values=tuple(self.library),state='readonly',width=30)
        choices.pack(side='left');choices.bind('<<ComboboxSelected>>',lambda event:self.browse_pattern())
        ttk.Button(library,text='Load pattern',command=self.load_pattern).pack(side='left',padx=8)
        ttk.Label(library,textvariable=self.pattern_name,style='Hint.TLabel').pack(side='left',padx=6)
        ttk.Label(frame,textvariable=self.pattern_hint,style='Hint.TLabel',wraplength=850).grid(row=3,column=0,sticky='w',pady=(0,8))
        self.roll=PianoRoll(frame,self.edit,self.select,self.begin,self.end,self.undo,self.redo,self.range_label.set)
        self.roll.canvas.grid(row=4,column=0,sticky='ew')
        self.roll.set_pattern(self._committed);self.roll.fit()
        ttk.Label(frame,text='Click to add. Drag to move. Right-click / Delete to erase. Drag the velocity bars below. Scroll for pitches.',
                  style='Hint.TLabel',wraplength=850).grid(row=5,column=0,sticky='w',pady=5)
        controls=ttk.Frame(frame,style='Card.TFrame');controls.grid(row=6,column=0,sticky='w',pady=5)
        ttk.Label(controls,text='Step',style='CardAccent.TLabel').pack(side='left',padx=4)
        self.step_choice=ttk.Combobox(controls,textvariable=self.step_number,values=tuple(str(i) for i in range(1,17)),state='readonly',width=4)
        self.step_choice.pack(side='left',padx=(0,8));self.step_choice.bind('<<ComboboxSelected>>',lambda event:self.select(int(self.step_number.get())-1))
        ttk.Label(controls,text='Note / rest',style='Card.TLabel').pack(side='left',padx=(0,5))
        note=ttk.Combobox(controls,textvariable=self.selected_note,values=tuple(NOTES),state='readonly',width=6)
        note.pack(side='left');note.bind('<<ComboboxSelected>>',lambda event:self.inspector_changed())
        ttk.Label(controls,text='Velocity',style='Card.TLabel').pack(side='left',padx=4)
        velocity=ttk.Spinbox(controls,textvariable=self.selected_velocity,from_=1,to=127,width=5,command=self.inspector_changed)
        velocity.pack(side='left');velocity.bind('<KeyRelease>',lambda event:self.inspector_changed())
        timing=ttk.Frame(frame,style='Card.TFrame');timing.grid(row=7,column=0,sticky='w',pady=5)
        ttk.Label(timing,text='Meter',style='Card.TLabel').pack(side='left',padx=(12,4))
        meter=ttk.Combobox(timing,textvariable=self.meter,values=tuple(METERS),state='readonly',width=4)
        meter.pack(side='left');meter.bind('<<ComboboxSelected>>',lambda event:self.change_meter())
        ttk.Label(timing,text='Step',style='Card.TLabel').pack(side='left',padx=(12,4))
        choice=ttk.Combobox(timing,textvariable=self.division,values=tuple(DIVISIONS),state='readonly',width=5)
        choice.pack(side='left');choice.bind('<<ComboboxSelected>>',lambda event:self.changed())
        for text,variable,low,high,increment in (('Gate',self.gate,.1,.95,.05),('Swing',self.swing,0,.45,.05)):
            ttk.Label(timing,text=text,style='Card.TLabel').pack(side='left',padx=(12,4))
            entry=ttk.Spinbox(timing,textvariable=variable,from_=low,to=high,increment=increment,width=5,command=self.changed)
            entry.pack(side='left');entry.bind('<KeyRelease>',lambda event:self.changed())
        ttk.Label(timing,text='Main BPM',style='Hint.TLabel').pack(side='left',padx=8)
        actions=ttk.Frame(frame,style='Card.TFrame');actions.grid(row=8,column=0,sticky='w',pady=6)
        for label,action in (('Clear steps',lambda:self.replace_pattern(replace(self._committed,steps=(Step(),)*len(self._committed.steps)))),
                             ('Export WAV',lambda:self.on_export('wav')),('Export MIDI',lambda:self.on_export('midi'))):
            ttk.Button(actions,text=label,command=action).pack(side='left',padx=3)
        ttk.Label(frame,textvariable=self.status,style='CardAccent.TLabel',wraplength=850).grid(row=9,column=0,sticky='w')
        ttk.Label(frame,text='One note per step. Edits play next loop. To add Duet, set its Follow control to Sequencer. Loading and editing are silent.',
                  style='Hint.TLabel',wraplength=850).grid(row=10,column=0,sticky='w',pady=6)

    def current(self):
        try:
            count=checked_meter(self.meter.get()).steps
            steps=tuple(Step(NOTES[n.get()],int(v.get())) for n,v in zip(self.notes[:count],self.velocities[:count]))
            return SequencePattern(steps,self.division.get(),self.gate.get(),self.swing.get(),self.meter.get())
        except (KeyError,ValueError,tk.TclError) as error:
            raise ValueError('Choose valid notes, velocities 1-127, gate 0.1-0.95 and swing 0-0.45.') from error

    def browse_pattern(self):
        self.pattern_hint.set(self.library[self.pattern_choice.get()].hint)

    def load_pattern(self):
        entry=self.library[self.pattern_choice.get()]
        self.replace_pattern(entry.pattern)
        if self.roll:self.roll.fit()
        self.on_status(f'Loaded {entry.label}. Play Sequence to hear it. Undo restores your phrase. Tempo, voice and Duet key stay as set.')

    def change_meter(self):
        count=checked_meter(self.meter.get()).steps
        steps=(self._committed.steps+(Step(),)*count)[:count]
        self.replace_pattern(replace(self._committed,steps=steps,meter=self.meter.get()))

    def _describe_pattern(self):
        entry=next((e for e in self.library.values() if e.pattern==self._committed),None)
        self.pattern_name.set('Current: '+(PATTERN_NAMES[entry.name] if entry else 'Custom')+' / '+self._committed.meter)

    def _record(self,before):
        self._undo.append(before);self._undo=self._undo[-32:];self._redo.clear()

    def changed(self):
        if self.loading:return
        try:
            pattern=self.current();self.on_change(pattern)
            if pattern!=self._committed and self._gesture_before is None:self._record(self._committed)
            self._committed=pattern
            self._describe_pattern()
            if self.roll:self.roll.set_pattern(pattern)
            self.select(self.selected)
        except (ValueError,tk.TclError) as error:self.on_status(str(error))

    def _set(self,pattern):
        self.loading=True
        try:
            for i,step in enumerate(pattern.steps+(Step(),)*(20-len(pattern.steps))):
                self.notes[i].set(LABELS[step.note]);self.velocities[i].set(str(step.velocity))
            self.meter.set(pattern.meter)
            self.division.set(pattern.division);self.gate.set(pattern.gate);self.swing.set(pattern.swing)
        finally:self.loading=False

    def apply(self,pattern,notify=True):
        self._set(pattern);self._committed=pattern;self._describe_pattern()
        self._undo.clear();self._redo.clear();self._gesture_before=None
        if self.roll:self.roll.set_pattern(pattern);self.roll.fit()
        self.select(self.selected)
        if notify:self.on_change(pattern)

    def replace_pattern(self,pattern):
        self.end();self._set(pattern);self.changed()

    def select(self,index):
        index=max(0,min(len(self._committed.steps)-1,index))
        self.selected=index;step=self._committed.steps[index]
        self.selected_label.set(f'Step {index+1}');self.step_number.set(str(index+1))
        if self.step_choice is not None:self.step_choice.configure(values=tuple(str(i) for i in range(1,len(self._committed.steps)+1)))
        self.selected_note.set(LABELS[step.note]);self.selected_velocity.set(str(step.velocity))
        if self.roll:self.roll.set_selected(index)

    def inspector_changed(self):
        if self.loading:return
        self.notes[self.selected].set(self.selected_note.get())
        self.velocities[self.selected].set(self.selected_velocity.get());self.changed()

    def begin(self):
        self.end();self._gesture_before=self._committed

    def end(self):
        if self._gesture_before is not None and self._gesture_before!=self._committed:self._record(self._gesture_before)
        self._gesture_before=None

    def edit(self,kind,index,value,source=None):
        steps=list(self._committed.steps);old=steps[index]
        if kind=='velocity':steps[index]=replace(old,velocity=value)
        elif kind=='erase':steps[index]=replace(old,note=None)
        else:
            velocity=steps[source].velocity if source is not None else old.velocity
            if source is not None and source!=index:steps[source]=replace(steps[source],note=None)
            steps[index]=Step(value,velocity)
        self._set(replace(self._committed,steps=tuple(steps)));self.changed()

    def _history(self,source,destination):
        self.end()
        if not source:return
        destination.append(self._committed);pattern=source.pop()
        self._set(pattern);self._committed=pattern;self._describe_pattern()
        if self.roll:self.roll.set_pattern(pattern)
        self.select(self.selected);self.on_change(pattern)

    def undo(self):self._history(self._undo,self._redo)
    def redo(self):self._history(self._redo,self._undo)

    def set_theme(self,colors):
        if self.roll:self.roll.set_theme(colors)

    def update_status(self,snapshot,playing_steps=None):
        count=playing_steps or len(self._committed.steps)
        shown=(snapshot,count)
        if shown==self._shown:return
        self._shown=shown;running,step,pending=snapshot
        if self.roll:self.roll.set_playhead(step if running and count==len(self._committed.steps) else -1)
        self.status.set(f'Playing step {step+1}/{count}'+(' - edits queued for next loop' if pending else '')
                        if running else 'Stopped. Play Sequence starts the pattern; MIDI remains available.')
