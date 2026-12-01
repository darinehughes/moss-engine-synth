"""Duet routing, audible comparisons and guided examples; no device work here."""
from dataclasses import replace
import tkinter as tk
from .lore_ui import panel_heading
from tkinter import ttk
from .duet import DuetSettings, SCALES, KEYS, BEHAVIORS
from .continuation import CONTINUATIONS
from .presets import INSTRUMENTS
from .duet_examples import duet_examples
from .piano_roll import note_label


class DuetPanel:
    def __init__(self,root,on_change,on_status,*,on_example=None,on_restore=None,on_audition=None,on_prediction=None,on_stop=None):
        self.on_change,self.on_status=on_change,on_status
        self.on_example=on_example or (lambda index:None);self.on_restore=on_restore or (lambda:None)
        self.on_audition=on_audition or (lambda mode:None);self.on_prediction=on_prediction or (lambda enabled:None)
        self.on_stop=on_stop or (lambda:None)
        self.loading=False;self.settings=DuetSettings()
        self.enabled=tk.StringVar(root,'Off');self.follow=tk.StringVar(root,'My playing')
        self.continuation=tk.StringVar(root,'Short reply')
        self.behavior=tk.StringVar(root,'Together');self.meter=tk.StringVar(root,'4/4')
        self.instrument=tk.StringVar(root,INSTRUMENTS['key']);self.mode=tk.StringVar(root,self.settings.mode)
        self.key=tk.StringVar(root,'C');self.scale=tk.StringVar(root,self.settings.scale);self.register=tk.StringVar(root,'Below')
        self.values={k:tk.DoubleVar(root,getattr(self.settings,k)) for k in ('density','adventure','output_db','bass_db')}
        self.status=tk.StringVar(root,'Duet off. Choose a source or play an example below.')
        self.notes=tk.StringVar(root,'Source note: --    Partner: --    Bass: --')
        self.audition=tk.StringVar(root,'Together');self.prediction=tk.StringVar(root,'Off')
        self.examples=duet_examples();self.example=tk.StringVar(root,self.examples[0].title)
        self.example_hint=tk.StringVar(root,self.examples[0].hint)
        self.help=tk.StringVar(root,'');self.labels={};self.value_widgets={}
        self.restore_button=None

    def choice(self,parent,label,var,choices,width=18):
        ttk.Label(parent,text=label,style='Card.TLabel').pack(side='left',padx=(0,5))
        widget=ttk.Combobox(parent,textvariable=var,values=choices,state='readonly',width=width)
        widget.pack(side='left',padx=(0,12));widget.bind('<<ComboboxSelected>>',lambda event:self.changed())
        return widget

    def build(self,parent):
        frame=ttk.Frame(parent,padding=16,style='Card.TFrame')
        frame.grid(row=0,column=0,sticky='ew');frame.columnconfigure(0,weight=1)
        panel_heading(frame, 'Duet').grid(row=0,column=0,sticky='w')
        route=ttk.Frame(frame,style='Card.TFrame');route.grid(row=1,column=0,sticky='w',pady=10)
        self.choice(route,'Duet',self.enabled,('Off','On'),4)
        self.choice(route,'Follow',self.follow,('My playing','Sequencer'),12)
        self.choice(route,'Mode',self.mode,('Countermelody','Chords & bass'),18)
        role=ttk.Frame(frame,style='Card.TFrame');role.grid(row=9,column=0,sticky='w',pady=8)
        self.choice(role,'Musical role',self.behavior,BEHAVIORS,18)
        self.choice(role,'Live meter',self.meter,('4/4','3/4','6/8','5/4','7/8'),4)
        ttk.Label(role,text='Answer leaves gaps. Support follows you. Build adds activity. Grow a song develops an arrangement.',style='Hint.TLabel',wraplength=460).pack(side='left')
        carry=ttk.Frame(frame,style='Card.TFrame');carry.grid(row=8,column=0,sticky='w',pady=8)
        self.continuation_choice=self.choice(carry,'After input stops',self.continuation,CONTINUATIONS,13)
        ttk.Label(carry,text='Long replies begin after release. Until Stop needs your first note; STOP always ends it.',style='Hint.TLabel',wraplength=470).pack(side='left')
        ttk.Label(frame,textvariable=self.status,style='CardAccent.TLabel',wraplength=820).grid(row=2,column=0,sticky='w',pady=4)
        ttk.Label(frame,textvariable=self.notes,style='Card.TLabel',wraplength=820).grid(row=3,column=0,sticky='w',pady=4)
        monitor=ttk.Frame(frame,style='Card.TFrame');monitor.grid(row=4,column=0,sticky='w',pady=8)
        ttk.Label(monitor,text='Listen',style='Card.TLabel').pack(side='left',padx=(0,8))
        for mode in ('Lead only','Partner only','Together'):
            ttk.Radiobutton(monitor,text=mode,value=mode,variable=self.audition,
                            command=lambda:self.on_audition(self.audition.get())).pack(side='left',padx=(0,12))
        pred=self.choice(monitor,'Prediction',self.prediction,('Off','On'),4)
        pred.bind('<<ComboboxSelected>>',lambda event:self.on_prediction(self.prediction.get()=='On'))
        ttk.Button(monitor,text='Stop / fade',command=self.on_stop).pack(side='left')
        lesson=ttk.Frame(frame,style='Card.TFrame',padding=(0,8));lesson.grid(row=5,column=0,sticky='ew')
        lesson.columnconfigure(0,weight=1)
        actions=ttk.Frame(lesson,style='Card.TFrame');actions.grid(row=0,column=0,sticky='w')
        ttk.Label(actions,text='Try an example',style='CardHeading.TLabel').pack(side='left',padx=(0,8))
        select=ttk.Combobox(actions,textvariable=self.example,values=tuple(e.title for e in self.examples),state='readonly',width=34)
        select.pack(side='left',padx=(0,8));select.bind('<<ComboboxSelected>>',self.example_changed)
        ttk.Button(actions,text='Play this example',command=self.play_example).pack(side='left',padx=3)
        self.restore_button=ttk.Button(actions,text='Restore my sound',command=self.on_restore,state='disabled')
        self.restore_button.pack(side='left',padx=3)
        ttk.Label(lesson,textvariable=self.example_hint,style='Hint.TLabel',wraplength=820).grid(row=1,column=0,sticky='w',pady=6)
        ttk.Label(lesson,text='Play loads a clear, dry example and loops its sequence. Change controls while it runs. Restore brings your setup back.',
                  style='Hint.TLabel',wraplength=820).grid(row=2,column=0,sticky='w')
        detail=ttk.Frame(frame,style='Card.TFrame');detail.grid(row=6,column=0,sticky='ew',pady=8);detail.columnconfigure(1,weight=1)
        voices=ttk.Frame(detail,style='Card.TFrame');voices.grid(row=0,column=0,columnspan=3,sticky='w',pady=5)
        self.choice(voices,'Partner voice',self.instrument,tuple(INSTRUMENTS.values()),19)
        self.choice(voices,'Register',self.register,('Below','Above'),8)
        harmony=ttk.Frame(detail,style='Card.TFrame');harmony.grid(row=1,column=0,columnspan=3,sticky='w',pady=5)
        self.choice(harmony,'Key',self.key,KEYS,4);self.choice(harmony,'Scale',self.scale,tuple(SCALES),18)
        for row,(name,label,low,high) in enumerate((('density','Activity',0,1),('adventure','Variation / forecast influence',0,1),
                                                   ('output_db','Partner / chord level',-48,-18),('bass_db','Bass level',-48,-18)),2):
            ttk.Label(detail,text=label,style='Card.TLabel').grid(row=row,column=0,sticky='w',pady=7)
            control=ttk.Scale(detail,variable=self.values[name],from_=low,to=high,command=lambda value:self.changed())
            control.grid(row=row,column=1,sticky='ew',padx=14);self.value_widgets[name]=control
            self.labels[name]=ttk.Label(detail,style='CardAccent.TLabel',width=9);self.labels[name].grid(row=row,column=2,sticky='e')
        ttk.Label(frame,textvariable=self.help,style='Hint.TLabel',wraplength=820).grid(row=7,column=0,sticky='w')
        self._labels()

    def example_changed(self,event=None):
        self.example_hint.set(self.examples[self.example_index()].hint)

    def example_index(self):return next(i for i,e in enumerate(self.examples) if e.title==self.example.get())
    def play_example(self):self.on_example(self.example_index())

    def set_restore(self,enabled):
        if self.restore_button:self.restore_button.configure(state='normal' if enabled else 'disabled')

    def _labels(self):
        for name,label in self.labels.items():
            value=self.values[name].get();label.configure(text=f'{value:.1f} dB' if name.endswith('_db') else f'{value:.0%}')
        backing=self.mode.get()=='Chords & bass'
        if 'bass_db' in self.value_widgets:self.value_widgets['bass_db'].configure(state='normal' if backing else 'disabled')
        self.help.set(('Activity adds bass pickups; Variation lets the forecast influence chord choices. Levels ramp immediately; '
                       'key / voice edits resume the active part. New chords follow the sequencer meter, or the Live meter for My playing.' if backing else
                       'Activity changes how often the partner plays. Variation changes its melodic movement. '
                       'Levels ramp immediately; key / voice edits resume the active part.')+
                      '\nMy playing = MIDI and screen keys. Sequencer = the drawn pattern; it never trains your predictor. '
                      'Pattern edits take effect next loop. Listen is temporary; Stop returns to Together. '
                      'Long replies use the sequencer meter, or Live meter for My playing. Generated notes never train the learner.')

    def current(self):
        return replace(self.settings,enabled=self.enabled.get()=='On',mode=self.mode.get(),follow=self.follow.get(),continuation=self.continuation.get(),behavior=self.behavior.get(),meter=self.meter.get(),
                       instrument=next(k for k,v in INSTRUMENTS.items() if v==self.instrument.get()),
                       key=KEYS.index(self.key.get()),scale=self.scale.get(),register=self.register.get(),
                       **{k:v.get() for k,v in self.values.items()})

    def changed(self):
        if self.loading:return
        try:
            settings=self.current()
            if settings.behavior!='Together':
                settings=replace(settings,mode='Countermelody' if settings.behavior=='Answer me' else 'Chords & bass')
                self.mode.set(settings.mode)
            self._labels();self.on_change(settings)
        except (ValueError,tk.TclError) as error:self.on_status(str(error))

    def apply(self,settings):
        self.loading=True
        try:
            self.settings=settings;self.enabled.set('On' if settings.enabled else 'Off')
            self.mode.set(settings.mode);self.follow.set(settings.follow)
            self.continuation.set(settings.continuation);self.behavior.set(settings.behavior);self.meter.set(settings.meter)
            self.instrument.set(INSTRUMENTS[settings.instrument]);self.key.set(KEYS[settings.key])
            self.scale.set(settings.scale);self.register.set(settings.register)
            for k,v in self.values.items():v.set(getattr(settings,k))
            self._labels()
        finally:self.loading=False

    def update_status(self,snapshot,harmony='',feedback=None,sequence_running=False,continuing=False,activity=None):
        active,note=snapshot
        text='Duet off. Play an example, or turn it on and choose what to follow.'
        if self.settings.enabled:
            if self.settings.density==0:text='Activity is zero: the partner is silent.'
            elif active:
                text=('Continuing after input / '+self.settings.continuation if continuing else 'Following '+self.settings.follow.lower())+': '+('chord '+harmony if self.settings.mode=='Chords & bass' and harmony else 'second melody')+'.'
            elif self.settings.follow=='Sequencer':text='Waiting for sequencer notes.' if sequence_running else 'Waiting for Play Sequence. Duet does not start it automatically.'
            else:text='Waiting for MIDI / screen keys.'+(' Sequencer is playing, but Follow is set to My playing.' if sequence_running else '')
        if activity and self.settings.enabled and active:text=activity+'.'
        if self.status.get()!=text:self.status.set(text)
        source,partner,bass,chord,forecast=feedback or (None,(),None,'',None)
        label=lambda n:'--' if n is None else note_label(n)
        detail=f'Last source note: {label(source)}    Partner: '+(' '.join(note_label(n) for n in partner) or '--')+f'    Bass: {label(bass)}'
        if active and forecast is not None:detail+='    Forecast: '+label(forecast)+' (estimate)'
        if self.notes.get()!=detail:self.notes.set(detail)
