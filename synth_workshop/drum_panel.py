"""A silent graphical editor plus explicit audition/transport actions."""
from dataclasses import replace
import tkinter as tk
from .lore_ui import panel_heading
from tkinter import ttk
from .drums import DrumPattern,VOICES,drum_patterns,kit_voices,KITS
from .time_signatures import METERS,checked_meter
from .piano_roll import DEFAULT_COLORS


class DrumPanel:
    LEFT=190;TOP=28;ROW=42
    def __init__(self,root,on_change,on_play,on_hit,on_stop,on_export,on_status):
        self.root=root;self.on_change=on_change;self.on_play=on_play;self.on_hit=on_hit
        self.on_stop=on_stop;self.on_export=on_export;self.on_status=on_status
        self.pattern=DrumPattern();self.library=drum_patterns();self.history=[];self.redo_stack=[]
        self.choice=tk.StringVar(root,next(iter(self.library)));self.meter=tk.StringVar(root,'4/4')
        self.kit=tk.StringVar(root,self.pattern.kit);self.lane_choice=None
        self.swing=tk.DoubleVar(root,0);self.level=tk.DoubleVar(root,-18)
        self.status=tk.StringVar(root,'Stopped. Load/edit is silent; click a named pad to hear it.')
        self.mix_text=tk.StringVar(root,'Drum level -18.0 dB')
        self.colors=dict(DEFAULT_COLORS);self.canvas=None;self.playhead=-1;self.selected=(0,0)
        self.loading=False;self._shown=None
        self.lane_names=tuple(kind+' / '+name for name,kind,_ in VOICES)
        self.edit_lane=tk.StringVar(root,self.lane_names[0]);self.edit_step=tk.StringVar(root,'1');self.edit_velocity=tk.StringVar(root,'85')
        self.selection_text=tk.StringVar(root,'Kick, step 1, velocity 85. Lane active.');self.step_choice=None

    def build(self,parent):
        frame=ttk.Frame(parent,padding=14,style='Card.TFrame');frame.grid(row=0,column=0,sticky='ew');frame.columnconfigure(0,weight=1)
        panel_heading(frame, 'Drums').grid(row=0,column=0,sticky='w')
        ttk.Label(frame,text='From the scattered cays and Fallen Chime: shakers, shells or the original drums, one shared pulse.',style='Hint.TLabel').grid(row=1,column=0,sticky='w',pady=5)
        library=ttk.Frame(frame,style='Card.TFrame');library.grid(row=2,column=0,sticky='w',pady=5)
        ttk.Combobox(library,textvariable=self.choice,values=tuple(self.library),state='readonly',width=27).pack(side='left')
        ttk.Button(library,text='Load rhythm',command=self.load).pack(side='left',padx=6)
        ttk.Label(library,text='Meter',style='Card.TLabel').pack(side='left',padx=(12,4))
        meter=ttk.Combobox(library,textvariable=self.meter,values=tuple(METERS),state='readonly',width=5);meter.pack(side='left')
        meter.bind('<<ComboboxSelected>>',lambda event:self.change_meter())
        for title,command in (('Undo',self.undo),('Redo',self.redo),('Clear',self.clear)):
            ttk.Button(library,text=title,command=command).pack(side='left',padx=3)
        kits=ttk.Frame(frame,style='Card.TFrame');kits.grid(row=3,column=0,sticky='w',pady=5)
        ttk.Label(kits,text='Percussion kit',style='Card.TLabel').pack(side='left',padx=(0,8))
        kit=ttk.Combobox(kits,textvariable=self.kit,values=KITS,state='readonly',width=22)
        kit.pack(side='left');kit.bind('<<ComboboxSelected>>',lambda event:self.change(replace(self.pattern,kit=self.kit.get())))
        ttk.Label(kits,text='Same groove, different hands.',style='Hint.TLabel').pack(side='left',padx=10)
        self.canvas=tk.Canvas(frame,width=840,height=330,highlightthickness=1,takefocus=True)
        self.canvas.grid(row=4,column=0,sticky='ew',pady=5)
        self.canvas.bind('<Configure>',lambda event:self.draw())
        self.canvas.bind('<Button-1>',lambda event:self.click(event,False))
        self.canvas.bind('<Button-3>',lambda event:self.click(event,True))
        for key in ('Left','Right','Up','Down','space','Delete'):
            self.canvas.bind('<'+key+'>',lambda event,key=key:self.key(key))
        self.canvas.bind('<FocusIn>',lambda event:self.canvas.configure(highlightthickness=2))
        self.canvas.bind('<FocusOut>',lambda event:self.canvas.configure(highlightthickness=1))
        self.canvas.bind('<Control-z>',lambda event:self.undo());self.canvas.bind('<Control-y>',lambda event:self.redo())
        ttk.Label(frame,text='Click a step to toggle it. Right-click cycles soft / normal / accent / off. Click a pad name to play; M mutes its lane. Arrow keys + Space also edit.',style='Hint.TLabel',wraplength=870).grid(row=5,column=0,sticky='w')
        mix=ttk.Frame(frame,style='Card.TFrame');mix.grid(row=6,column=0,sticky='ew',pady=8);mix.columnconfigure(1,weight=1)
        ttk.Label(mix,textvariable=self.mix_text,style='CardAccent.TLabel',width=24).grid(row=0,column=0)
        ttk.Scale(mix,from_=-36,to=-6,variable=self.level,command=lambda value:self.controls_changed()).grid(row=0,column=1,sticky='ew')
        ttk.Label(mix,text='Swing',style='Card.TLabel').grid(row=0,column=2,padx=(15,5))
        swing=ttk.Spinbox(mix,from_=0,to=.45,increment=.05,textvariable=self.swing,width=5,command=self.controls_changed)
        swing.grid(row=0,column=3);swing.bind('<KeyRelease>',lambda event:self.controls_changed())
        transport=ttk.Frame(frame,style='Card.TFrame');transport.grid(row=7,column=0,sticky='w',pady=6)
        for title,command in (('Play drums',lambda:self.on_play(False)),('Play Together',lambda:self.on_play(True)),('STOP / fade',self.on_stop),
                              ('Drums WAV',lambda:self.on_export('wav',False)),('Together WAV',lambda:self.on_export('wav',True)),('Drums MIDI',lambda:self.on_export('midi',False))):
            ttk.Button(transport,text=title,command=command).pack(side='left',padx=3)
        ttk.Label(frame,textvariable=self.status,style='CardAccent.TLabel',wraplength=870).grid(row=8,column=0,sticky='w',pady=5)
        ttk.Label(frame,text='Main BPM drives both. Play Together restarts drums + sequence on a shared downbeat; tempo changes restart that pair. Different meters can make overlapping rhythms. Save Sound keeps this kit.',style='Hint.TLabel',wraplength=870).grid(row=9,column=0,sticky='w')
        inspector=ttk.Frame(frame,style='Card.TFrame');inspector.grid(row=10,column=0,sticky='w',pady=(12,5))
        ttk.Label(inspector,text='Text step editor',style='CardHeading.TLabel').pack(side='left',padx=(0,8))
        lane=ttk.Combobox(inspector,textvariable=self.edit_lane,values=self.lane_names,state='readonly',width=25);self.lane_choice=lane;lane.pack(side='left',padx=(0,8));lane.bind('<<ComboboxSelected>>',lambda event:self.select_text())
        ttk.Label(inspector,text='Step',style='Card.TLabel').pack(side='left',padx=(0,5))
        self.step_choice=ttk.Combobox(inspector,textvariable=self.edit_step,values=tuple(str(i) for i in range(1,17)),state='readonly',width=4);self.step_choice.pack(side='left');self.step_choice.bind('<<ComboboxSelected>>',lambda event:self.select_text())
        values=ttk.Frame(frame,style='Card.TFrame');values.grid(row=11,column=0,sticky='w',pady=5)
        ttk.Label(values,text='Velocity (0 = off)',style='Card.TLabel').pack(side='left',padx=(0,8))
        value=ttk.Entry(values,textvariable=self.edit_velocity,width=5,name='drum_velocity');value.pack(side='left',padx=(0,8));value.bind('<Return>',lambda event:self.commit_text())
        for label,command in (('Apply step',self.commit_text),('Mute / unmute lane',self.toggle_selected_mute),('Audition pad',lambda:self.on_hit(self.selected[0]))):
            ttk.Button(values,text=label,command=command).pack(side='left',padx=(0,8))
        ttk.Label(frame,textvariable=self.selection_text,style='CardAccent.TLabel',wraplength=820).grid(row=12,column=0,sticky='w',pady=5)
        self._sync_inspector();self.draw()

    def current(self):return self.pattern

    def apply(self,pattern,notify=True,*,clear_history=True):
        if not isinstance(pattern,DrumPattern):raise ValueError('Expected a drum pattern.')
        if clear_history:self.history.clear();self.redo_stack.clear()
        self.loading=True;self.pattern=pattern
        self.kit.set(pattern.kit)
        self.lane_names=tuple(kind+' / '+name for name,kind,_ in kit_voices(pattern.kit))
        if self.lane_choice is not None:self.lane_choice.configure(values=self.lane_names)
        self.meter.set(pattern.meter);self.level.set(pattern.level_db);self.swing.set(pattern.swing)
        self.mix_text.set(f'Drum level {pattern.level_db:.1f} dB');self.loading=False
        self.selected=(self.selected[0],min(self.selected[1],len(pattern.tracks[0])-1));self._sync_inspector();self.draw()
        if notify:self.on_change(pattern)

    def change(self,pattern):
        if pattern==self.pattern:return
        self.history=(self.history+[self.pattern])[-32:];self.redo_stack.clear();self.apply(pattern,clear_history=False)

    def load(self):self.change(replace(self.library[self.choice.get()],grow=self.pattern.grow))
    def clear(self):self.change(replace(self.pattern,tracks=tuple((0,)*len(row) for row in self.pattern.tracks)))

    def change_meter(self):
        size=checked_meter(self.meter.get()).steps
        self.change(replace(self.pattern,meter=self.meter.get(),tracks=tuple((row+(0,)*size)[:size] for row in self.pattern.tracks)))

    def controls_changed(self):
        if self.loading:return
        try:self.change(replace(self.pattern,level_db=self.level.get(),swing=self.swing.get()))
        except (ValueError,tk.TclError) as error:self.on_status(str(error))

    def undo(self):
        if self.history:self.redo_stack.append(self.pattern);self.apply(self.history.pop(),clear_history=False)
        return 'break'

    def redo(self):
        if self.redo_stack:self.history.append(self.pattern);self.apply(self.redo_stack.pop(),clear_history=False)
        return 'break'

    def geometry(self):
        width=self.canvas.winfo_width() if self.canvas else 840
        width=max(700,width if type(width) is int else 840)
        return width,(width-self.LEFT-8)/len(self.pattern.tracks[0])

    def edit(self,lane,step,cycle=False,erase=False):
        rows=[list(row) for row in self.pattern.tracks];old=rows[lane][step]
        rows[lane][step]=0 if erase else ((48 if old==0 else 84 if old<84 else 115 if old<115 else 0) if cycle else (0 if old else 84))
        self.selected=(lane,step);self.change(replace(self.pattern,tracks=tuple(tuple(row) for row in rows)))

    def click(self,event,cycle):
        if not self.TOP<=event.y<self.TOP+len(VOICES)*self.ROW:return
        lane=int((event.y-self.TOP)/self.ROW);width,cw=self.geometry()
        self.canvas.focus_set()
        if event.x<150:self.on_hit(lane)
        elif event.x<self.LEFT:
            muted=list(self.pattern.muted);muted[lane]=not muted[lane];self.change(replace(self.pattern,muted=tuple(muted)))
        elif event.x<width-8:self.edit(lane,int((event.x-self.LEFT)/cw),cycle)
        return 'break'

    def key(self,key):
        lane,step=self.selected
        if key in ('space','Delete'):self.edit(lane,step,erase=key=='Delete')
        else:
            lane=max(0,min(len(VOICES)-1,lane+{'Up':-1,'Down':1}.get(key,0)))
            step=max(0,min(len(self.pattern.tracks[0])-1,step+{'Left':-1,'Right':1}.get(key,0)))
            self.selected=(lane,step);self._sync_inspector();self.draw()
        return 'break'

    def _sync_inspector(self):
        lane,step=self.selected
        self.edit_lane.set(self.lane_names[lane]);self.edit_step.set(str(step+1));self.edit_velocity.set(str(self.pattern.tracks[lane][step]))
        if self.step_choice is not None:self.step_choice.configure(values=tuple(str(i) for i in range(1,len(self.pattern.tracks[0])+1)))
        self.selection_text.set(f'{self.lane_names[lane]}, step {step+1}, velocity {self.pattern.tracks[lane][step]}. Lane '+('muted.' if self.pattern.muted[lane] else 'active.'))

    def select_text(self):
        lane=self.lane_names.index(self.edit_lane.get());step=int(self.edit_step.get())-1
        self.selected=(lane,max(0,min(len(self.pattern.tracks[0])-1,step)));self._sync_inspector();self.draw()

    def commit_text(self):
        try:
            value=int(self.edit_velocity.get())
            if not 0<=value<=127:raise ValueError('Drum velocity must be 0 (off) through 127.')
            lane,step=self.selected;rows=[list(row) for row in self.pattern.tracks];rows[lane][step]=value
            self.change(replace(self.pattern,tracks=tuple(tuple(row) for row in rows)));self._sync_inspector()
        except (ValueError,tk.TclError) as error:self.on_status(str(error))
        return 'break'

    def toggle_selected_mute(self):
        lane=self.selected[0];muted=list(self.pattern.muted);muted[lane]=not muted[lane]
        self.change(replace(self.pattern,muted=tuple(muted)))

    def set_theme(self,colors):self.colors=dict(colors);self.draw()

    def update_status(self,snapshot,count=None,together=False):
        count=count or len(self.pattern.tracks[0]);shown=(snapshot,count,together)
        if shown==self._shown:return
        self._shown=shown;running,step,pending=snapshot
        self.playhead=step if running and count==len(self.pattern.tracks[0]) else -1;self.draw()
        self.status.set((f'{"Together" if together else "Drums"}: step {step+1}/{count}'+(' / edit queued for next bar' if pending else '')) if running else 'Stopped. Click a pad, Play drums or Play Together. Loading never starts playback.')

    def draw(self):
        if self.canvas is None:return
        c=self.canvas;p=self.colors;c.configure(bg=p['inset'],highlightbackground=p['border'],highlightcolor=p['accent']);c.delete('all')
        width,cw=self.geometry()
        for step in range(len(self.pattern.tracks[0])):
            c.create_text(self.LEFT+(step+.5)*cw,14,text=str(step+1),fill=p['muted'],font=('Segoe UI',9))
        for lane,(name,kind,_) in enumerate(kit_voices(self.pattern.kit)):
            y=self.TOP+lane*self.ROW
            c.create_rectangle(2,y+2,146,y+self.ROW-2,fill=p['hover'],outline=p['border'])
            c.create_text(10,y+13,text=name,anchor='w',fill=p['accent'],font=('Segoe UI',9,'bold'))
            c.create_text(10,y+29,text=kind,anchor='w',fill=p['text'],font=('Segoe UI',8))
            c.create_rectangle(152,y+5,183,y+self.ROW-5,fill=p['accent'] if self.pattern.muted[lane] else p['panel'],outline=p['border'])
            c.create_text(167,y+self.ROW/2,text='M',fill=p['inset'] if self.pattern.muted[lane] else p['text'])
            for step,value in enumerate(self.pattern.tracks[lane]):
                x=self.LEFT+step*cw
                c.create_rectangle(x+2,y+3,x+cw-2,y+self.ROW-3,fill=p['accent'] if value and not self.pattern.muted[lane] else p['panel'],outline=p['text'] if (lane,step)==self.selected else p['border'],width=2 if (lane,step)==self.selected else 1,tags=('step',))
                if value:c.create_text(x+cw/2,y+self.ROW/2,text=str(value),fill=p['inset'] if not self.pattern.muted[lane] else p['muted'],font=('Consolas',9))
        for position,is_bar,_ in self.pattern.clock_pattern().grid_lines():
            x=self.LEFT+position*cw;c.create_line(x,self.TOP,x,self.TOP+len(VOICES)*self.ROW,fill=p['muted'],width=2 if is_bar else 1)
        if self.playhead>=0:
            x=self.LEFT+self.playhead*cw;c.create_rectangle(x+1,self.TOP,x+cw-1,self.TOP+len(VOICES)*self.ROW,outline=p['text'],width=2,tags=('playhead',))
