"""Duet controls; no device or synthesis work in this panel."""
from dataclasses import replace
import tkinter as tk
from tkinter import ttk
from .duet import DuetSettings, SCALES, KEYS
from .presets import INSTRUMENTS


class DuetPanel:
    def __init__(self,root,on_change,on_status):
        self.on_change,self.on_status=on_change,on_status
        self.loading=False
        self.settings=DuetSettings()
        self.enabled=tk.StringVar(root,'Off')
        self.instrument=tk.StringVar(root,INSTRUMENTS['key'])
        self.key=tk.StringVar(root,'C')
        self.scale=tk.StringVar(root,self.settings.scale)
        self.register=tk.StringVar(root,'Below')
        self.values={k:tk.DoubleVar(root,getattr(self.settings,k)) for k in ('density','adventure','output_db')}
        self.status=tk.StringVar(root,'Duet off. Your melody plays directly when Duet is on.')
        self.labels={}

    def build(self,parent):
        frame=ttk.Frame(parent,padding=16,style='Card.TFrame')
        frame.grid(row=0,column=0,sticky='ew');frame.columnconfigure(1,weight=1)
        ttk.Label(frame,text='DUET / A PARTNER FOR YOUR MELODY',style='CardHeading.TLabel').grid(row=0,column=0,columnspan=3,sticky='w')
        ttk.Label(frame,text='Your notes stay intact. A separate instrument improvises in your chosen key and scale.',
                  style='Hint.TLabel',wraplength=760).grid(row=1,column=0,columnspan=3,sticky='w',pady=(6,14))
        for row,(label,var,choices) in enumerate((('Duet',self.enabled,('Off','On')),
            ('Partner voice',self.instrument,tuple(INSTRUMENTS.values())),('Key',self.key,KEYS),
            ('Scale',self.scale,tuple(SCALES)),('Partner register',self.register,('Below','Above'))),2):
            ttk.Label(frame,text=label,style='Card.TLabel').grid(row=row,column=0,sticky='w',pady=5)
            control=ttk.Combobox(frame,textvariable=var,values=choices,state='readonly',width=24)
            control.grid(row=row,column=1,sticky='w',padx=14)
            control.bind('<<ComboboxSelected>>',lambda event:self.changed())
        for row,(name,label,low,high) in enumerate((('density','How busy',0,1),('adventure','Adventure',0,1),
                                                   ('output_db','Partner level',-48,-18)),7):
            ttk.Label(frame,text=label,style='Card.TLabel').grid(row=row,column=0,sticky='w',pady=8)
            ttk.Scale(frame,variable=self.values[name],from_=low,to=high,command=lambda value:self.changed()).grid(row=row,column=1,sticky='ew',padx=14)
            self.labels[name]=ttk.Label(frame,style='CardAccent.TLabel',width=9)
            self.labels[name].grid(row=row,column=2,sticky='e')
        ttk.Label(frame,textvariable=self.status,style='CardAccent.TLabel',wraplength=760).grid(row=10,column=0,columnspan=3,sticky='w',pady=12)
        ttk.Label(frame,text='Uses the main BPM. Play a melody to start; the partner leaves space during busy phrases.\n'
                  'After release it finishes within two beats, then lets its tails fade. Stop / Esc clears both parts.\n'
                  'Turning Duet on enables Prediction and turns Arp off. Save sound includes the duet setup.',
                  style='Hint.TLabel',wraplength=760).grid(row=11,column=0,columnspan=3,sticky='w')
        self._labels()

    def _labels(self):
        for name,label in self.labels.items():
            value=self.values[name].get()
            label.configure(text=f'{value:.1f} dB' if name=='output_db' else f'{value:.0%}')

    def current(self):
        return replace(self.settings,enabled=self.enabled.get()=='On',
                       instrument=next(k for k,v in INSTRUMENTS.items() if v==self.instrument.get()),
                       key=KEYS.index(self.key.get()),scale=self.scale.get(),register=self.register.get(),
                       **{k:v.get() for k,v in self.values.items()})

    def changed(self):
        if self.loading:return
        try:
            settings=self.current()
            self._labels()
            self.on_change(settings)
        except (ValueError,tk.TclError) as error:self.on_status(str(error))

    def apply(self,settings):
        self.loading=True
        try:
            self.settings=settings
            self.enabled.set('On' if settings.enabled else 'Off')
            self.instrument.set(INSTRUMENTS[settings.instrument]);self.key.set(KEYS[settings.key])
            self.scale.set(settings.scale);self.register.set(settings.register)
            for k,v in self.values.items():v.set(getattr(settings,k))
            self._labels()
        finally:self.loading=False

    def update_status(self,snapshot):
        active,note=snapshot
        text='Duet off. Your melody plays directly when Duet is on.'
        if self.settings.enabled:
            text='Listening for your next note.' if not active else 'Partner improvising alongside your melody.'
            if note is not None:text+=f' Partner note: {KEYS[note%12]}{note//12-1}.'
        if self.status.get()!=text:self.status.set(text)
