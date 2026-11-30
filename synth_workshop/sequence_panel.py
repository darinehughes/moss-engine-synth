"""Compact 16-step editor; this module never touches audio or MIDI devices."""
import tkinter as tk
from tkinter import ttk
from .sequencer import SequencePattern, Step, DIVISIONS

NAMES=('C','C#','D','D#','E','F','F#','G','G#','A','A#','B')
NOTES={'Rest':None, **{f'{NAMES[n%12]}{n//12-1}':n for n in range(36,97)}}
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
        self.gate=tk.DoubleVar(root,pattern.gate)
        self.swing=tk.DoubleVar(root,pattern.swing)
        self.status=tk.StringVar(root,'Stopped. Play Sequence starts the pattern; MIDI can play alongside it.')
        self.loading=False
        self.headers=[]
        self._shown=None

    def build(self,parent):
        frame=ttk.Frame(parent,padding=14,style='Card.TFrame')
        frame.grid(row=0,column=0,sticky='ew')
        ttk.Label(frame,text='16-STEP SEQUENCER',style='CardHeading.TLabel').grid(row=0,column=0,columnspan=8,sticky='w')
        controls=ttk.Frame(frame,style='Card.TFrame')
        controls.grid(row=1,column=0,columnspan=8,sticky='w',pady=10)
        for text,variable,values in (('Step',self.division,tuple(DIVISIONS)),):
            ttk.Label(controls,text=text,style='Card.TLabel').pack(side='left',padx=(0,4))
            choice=ttk.Combobox(controls,textvariable=variable,values=values,state='readonly',width=5)
            choice.pack(side='left',padx=(0,12));choice.bind('<<ComboboxSelected>>',lambda event:self.changed())
        for text,variable,low,high,increment in (('Gate',self.gate,.1,.95,.05),('Swing',self.swing,0,.45,.05)):
            ttk.Label(controls,text=text,style='Card.TLabel').pack(side='left',padx=(0,4))
            entry=ttk.Spinbox(controls,textvariable=variable,from_=low,to=high,increment=increment,width=5,command=self.changed)
            entry.pack(side='left',padx=(0,12));entry.bind('<KeyRelease>',lambda event:self.changed())
        ttk.Label(controls,text='Uses the main BPM. Edits take effect next loop.',style='Hint.TLabel').pack(side='left')
        for i in range(16):
            column=i%8;frame.columnconfigure(column,weight=1)
            cell=ttk.Frame(frame,padding=4,style='Card.TFrame')
            cell.grid(row=2+i//8,column=column,sticky='ew',pady=8)
            header=ttk.Label(cell,text=f'{i+1:02}',style='CardMuted.TLabel')
            header.pack();self.headers.append(header)
            note=ttk.Combobox(cell,textvariable=self.notes[i],values=tuple(NOTES),state='readonly',width=6)
            note.pack(pady=4);note.bind('<<ComboboxSelected>>',lambda event:self.changed())
            ttk.Label(cell,text='Velocity',style='Hint.TLabel').pack()
            velocity=ttk.Spinbox(cell,textvariable=self.velocities[i],from_=1,to=127,width=5,command=self.changed)
            velocity.pack();velocity.bind('<KeyRelease>',lambda event:self.changed())
        actions=ttk.Frame(frame,style='Card.TFrame');actions.grid(row=4,column=0,columnspan=8,sticky='w',pady=10)
        for label,action in (('Play Sequence',self.on_play),('Stop / Esc',self.on_stop),
                             ('Demo pattern',lambda:self.apply(SequencePattern())),
                             ('Clear steps',lambda:self.apply(SequencePattern(steps=(Step(),)*16))),
                             ('Export sequence WAV',lambda:self.on_export('wav')),
                             ('Export sequence MIDI',lambda:self.on_export('midi'))):
            ttk.Button(actions,text=label,command=action).pack(side='left',padx=3)
        ttk.Label(frame,textvariable=self.status,style='CardAccent.TLabel',wraplength=850).grid(row=5,column=0,columnspan=8,sticky='w')
        ttk.Label(frame,text='Save Sound includes these steps. Loading never starts playback. Sequence notes do not train the predictor.',
                  style='Hint.TLabel',wraplength=850).grid(row=6,column=0,columnspan=8,sticky='w',pady=8)

    def current(self):
        try:
            steps=tuple(Step(NOTES[n.get()],int(v.get())) for n,v in zip(self.notes,self.velocities))
            return SequencePattern(steps,self.division.get(),self.gate.get(),self.swing.get())
        except (KeyError,ValueError,tk.TclError) as error:
            raise ValueError('Choose valid notes, velocities 1–127, gate 0.1–0.95 and swing 0–0.45.') from error

    def changed(self):
        if self.loading:return
        try:self.on_change(self.current())
        except (ValueError,tk.TclError) as error:self.on_status(str(error))

    def apply(self,pattern,notify=True):
        self.loading=True
        try:
            for i,step in enumerate(pattern.steps):
                self.notes[i].set(LABELS[step.note]);self.velocities[i].set(str(step.velocity))
            self.division.set(pattern.division);self.gate.set(pattern.gate);self.swing.set(pattern.swing)
        finally:self.loading=False
        if notify:self.changed()

    def update_status(self,snapshot):
        if snapshot==self._shown:return
        self._shown=snapshot
        running,step,pending=snapshot
        for i,label in enumerate(self.headers):
            label.configure(style='CardAccent.TLabel' if running and i==step else 'CardMuted.TLabel')
        self.status.set(f'Playing step {step+1}/16'+(' — edits queued for next loop' if pending else '')
                        if running else 'Stopped. Play Sequence starts the pattern; MIDI remains available.')
