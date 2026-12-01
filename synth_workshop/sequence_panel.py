"""Graphical 16-step editor; no audio or MIDI device access."""
from dataclasses import replace
import tkinter as tk
from tkinter import ttk
from .sequencer import SequencePattern, Step, DIVISIONS
from .piano_roll import PianoRoll, note_label

NOTES={'Rest':None, **{note_label(n):n for n in range(36,97)}}
LABELS={value:key for key,value in NOTES.items()}


class SequencePanel:
    def __init__(self, root, bpm, on_change, on_status, on_play, on_stop, on_export):
        self.root,self.bpm=root,bpm
        self.on_change,self.on_status=on_change,on_status
        self.on_play,self.on_stop,self.on_export=on_play,on_stop,on_export
        pattern=SequencePattern()
        self.notes=[tk.StringVar(root,LABELS[s.note]) for s in pattern.steps]
        self.velocities=[tk.StringVar(root,str(s.velocity)) for s in pattern.steps]
        self.division=tk.StringVar(root,pattern.division)
        self.gate=tk.DoubleVar(root,pattern.gate);self.swing=tk.DoubleVar(root,pattern.swing)
        self.status=tk.StringVar(root,'Stopped. Play Sequence starts the pattern; MIDI can play alongside it.')
        self.range_label=tk.StringVar(root,'');self.selected_label=tk.StringVar(root,'Step 1')
        self.selected_note=tk.StringVar(root,LABELS[pattern.steps[0].note])
        self.selected_velocity=tk.StringVar(root,str(pattern.steps[0].velocity))
        self.loading=False;self.roll=None;self.selected=0;self._shown=None
        self._committed=pattern;self._undo=[];self._redo=[];self._gesture_before=None

    def build(self,parent):
        frame=ttk.Frame(parent,padding=14,style='Card.TFrame')
        frame.grid(row=0,column=0,sticky='ew');frame.columnconfigure(0,weight=1)
        ttk.Label(frame,text='SEQUENCER / DRAW YOUR PHRASE',style='CardHeading.TLabel').grid(row=0,column=0,sticky='w')
        toolbar=ttk.Frame(frame,style='Card.TFrame');toolbar.grid(row=1,column=0,sticky='w',pady=8)
        for label,action in (('Play Sequence',self.on_play),('Stop / Esc',self.on_stop),
                             ('Undo',self.undo),('Redo',self.redo),('Fit notes',lambda:self.roll.fit()),
                             ('Octave -',lambda:self.roll.shift(-12)),('Octave +',lambda:self.roll.shift(12))):
            ttk.Button(toolbar,text=label,command=action).pack(side='left',padx=2)
        ttk.Label(toolbar,textvariable=self.range_label,style='Hint.TLabel').pack(side='left',padx=8)
        self.roll=PianoRoll(frame,self.edit,self.select,self.begin,self.end,self.undo,self.redo,self.range_label.set)
        self.roll.canvas.grid(row=2,column=0,sticky='ew')
        self.roll.set_pattern(self._committed);self.roll.fit()
        ttk.Label(frame,text='Click to add. Drag to move. Right-click / Delete to erase. Drag the velocity bars below. Scroll for pitches.',
                  style='Hint.TLabel',wraplength=850).grid(row=3,column=0,sticky='w',pady=5)
        controls=ttk.Frame(frame,style='Card.TFrame');controls.grid(row=4,column=0,sticky='w',pady=5)
        ttk.Label(controls,textvariable=self.selected_label,style='CardAccent.TLabel').pack(side='left',padx=4)
        note=ttk.Combobox(controls,textvariable=self.selected_note,values=tuple(NOTES),state='readonly',width=6)
        note.pack(side='left');note.bind('<<ComboboxSelected>>',lambda event:self.inspector_changed())
        ttk.Label(controls,text='Velocity',style='Card.TLabel').pack(side='left',padx=4)
        velocity=ttk.Spinbox(controls,textvariable=self.selected_velocity,from_=1,to=127,width=5,command=self.inspector_changed)
        velocity.pack(side='left');velocity.bind('<KeyRelease>',lambda event:self.inspector_changed())
        ttk.Label(controls,text='Step',style='Card.TLabel').pack(side='left',padx=(12,4))
        choice=ttk.Combobox(controls,textvariable=self.division,values=tuple(DIVISIONS),state='readonly',width=5)
        choice.pack(side='left');choice.bind('<<ComboboxSelected>>',lambda event:self.changed())
        for text,variable,low,high,increment in (('Gate',self.gate,.1,.95,.05),('Swing',self.swing,0,.45,.05)):
            ttk.Label(controls,text=text,style='Card.TLabel').pack(side='left',padx=(12,4))
            entry=ttk.Spinbox(controls,textvariable=variable,from_=low,to=high,increment=increment,width=5,command=self.changed)
            entry.pack(side='left');entry.bind('<KeyRelease>',lambda event:self.changed())
        ttk.Label(controls,text='Main BPM',style='Hint.TLabel').pack(side='left',padx=8)
        actions=ttk.Frame(frame,style='Card.TFrame');actions.grid(row=5,column=0,sticky='w',pady=6)
        for label,action in (('Demo pattern',lambda:self.replace_pattern(SequencePattern())),
                             ('Clear steps',lambda:self.replace_pattern(replace(self._committed,steps=(Step(),)*16))),
                             ('Export WAV',lambda:self.on_export('wav')),('Export MIDI',lambda:self.on_export('midi'))):
            ttk.Button(actions,text=label,command=action).pack(side='left',padx=3)
        ttk.Label(frame,textvariable=self.status,style='CardAccent.TLabel',wraplength=850).grid(row=6,column=0,sticky='w')
        ttk.Label(frame,text='One note per step. Edits play next loop. To add Duet, set its Follow control to Sequencer. Loading and editing are silent.',
                  style='Hint.TLabel',wraplength=850).grid(row=7,column=0,sticky='w',pady=6)

    def current(self):
        try:
            steps=tuple(Step(NOTES[n.get()],int(v.get())) for n,v in zip(self.notes,self.velocities))
            return SequencePattern(steps,self.division.get(),self.gate.get(),self.swing.get())
        except (KeyError,ValueError,tk.TclError) as error:
            raise ValueError('Choose valid notes, velocities 1-127, gate 0.1-0.95 and swing 0-0.45.') from error

    def _record(self,before):
        self._undo.append(before);self._undo=self._undo[-32:];self._redo.clear()

    def changed(self):
        if self.loading:return
        try:
            pattern=self.current();self.on_change(pattern)
            if pattern!=self._committed and self._gesture_before is None:self._record(self._committed)
            self._committed=pattern
            if self.roll:self.roll.set_pattern(pattern)
            self.select(self.selected)
        except (ValueError,tk.TclError) as error:self.on_status(str(error))

    def _set(self,pattern):
        self.loading=True
        try:
            for i,step in enumerate(pattern.steps):
                self.notes[i].set(LABELS[step.note]);self.velocities[i].set(str(step.velocity))
            self.division.set(pattern.division);self.gate.set(pattern.gate);self.swing.set(pattern.swing)
        finally:self.loading=False

    def apply(self,pattern,notify=True):
        self._set(pattern);self._committed=pattern
        self._undo.clear();self._redo.clear();self._gesture_before=None
        if self.roll:self.roll.set_pattern(pattern);self.roll.fit()
        self.select(self.selected)
        if notify:self.on_change(pattern)

    def replace_pattern(self,pattern):
        self.end();self._set(pattern);self.changed()

    def select(self,index):
        self.selected=index;step=self._committed.steps[index]
        self.selected_label.set(f'Step {index+1}')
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
        self._set(pattern);self._committed=pattern
        if self.roll:self.roll.set_pattern(pattern)
        self.select(self.selected);self.on_change(pattern)

    def undo(self):self._history(self._undo,self._redo)
    def redo(self):self._history(self._redo,self._undo)

    def set_theme(self,colors):
        if self.roll:self.roll.set_theme(colors)

    def update_status(self,snapshot):
        if snapshot==self._shown:return
        self._shown=snapshot;running,step,pending=snapshot
        if self.roll:self.roll.set_playhead(step if running else -1)
        self.status.set(f'Playing step {step+1}/16'+(' - edits queued for next loop' if pending else '')
                        if running else 'Stopped. Play Sequence starts the pattern; MIDI remains available.')
