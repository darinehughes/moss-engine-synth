"""A collapsible live mixer above the illustrated pedalboard."""
import tkinter as tk
from tkinter import ttk
from .band_mix import BandSettings, PARTS
from .player_memory import PROFILES
from .pedal_art import PedalArt
from .jam_styles import GROWING_BEHAVIORS

FACES = ((0,'moss-and-muse'),(6,None),(5,None),(2,None),(4,None),(3,None))
ACCENTS = ('#ffda8a','#c2dcff','#b5edd4','#ffe99c','#ffbf91','#a9ddff')


class BandPanel:
    def __init__(self,stage,heading):
        self.stage=stage
        self.app=stage.app
        self.live=self.app.live
        self.app.band_panel=self
        self.button=ttk.Button(heading,text='Band mixer +',command=self.toggle,style='Nav.TButton')
        self.button.pack(side='left',padx=12)
        self.frame=ttk.Frame(stage.frame,style='Card.TFrame',padding=(2,0,2,10))
        self.frame.grid(row=0,column=0,sticky='ew')
        self.frame.grid_remove()
        self.open=False
        top=ttk.Frame(self.frame,style='Card.TFrame')
        top.pack(fill='x',pady=(0,6))
        self.follow=tk.BooleanVar(self.frame,False)
        self.pulse=ttk.Button(top,text='Tempo fixed',command=self.tempo)
        self.pulse.pack(side='left')
        self.caption=tk.StringVar(self.frame,'')
        ttk.Label(top,textvariable=self.caption,style='CardAccent.TLabel').pack(side='left',padx=10)
        ttk.Button(top,text='Reset mix',command=self.reset).pack(side='right')
        ttk.Button(top,text='Export VST preset...',command=self.export_vst).pack(side='right',padx=8)
        strips=ttk.Frame(self.frame,style='Card.TFrame')
        strips.pack(fill='x')
        self.levels=[];self.mutes=[];self.solos=[];self.meters=[];self.art=[];self.readouts=[]
        self.muted=set()
        self.solo=None
        for i,label in enumerate(PARTS):
            strips.columnconfigure(i,weight=1,uniform='channel')
            strip=ttk.Frame(strips,padding=3,style='Card.TFrame',relief='ridge',borderwidth=2)
            strip.grid(row=0,column=i,sticky='nsew',padx=2)
            index,art_name=FACES[i]
            art=PedalArt(index,'#102331',ACCENTS[i],total=170,art_name=art_name)
            self.art.append(art)
            cap=art.panel(strip,49,65,width=96,title=label,subtitle=('LEAD','LOOP','CHORDS','LOW END','GROOVE','ECHOES')[i])
            cap.pack(fill='x')
            meter=ttk.Progressbar(strip,maximum=1,length=42)
            meter.pack(fill='x',pady=(3,0));self.meters.append(meter)
            value=tk.DoubleVar(strip,100)
            self.levels.append(value)
            readout=tk.StringVar(strip,'100%')
            self.readouts.append(readout)
            ttk.Label(strip,textvariable=readout,style='CardAccent.TLabel').pack()
            ttk.Scale(strip,length=62,from_=0,to=100,variable=value,command=self.adjust).pack(fill='x',padx=2)
            buttons=ttk.Frame(strip,style='Card.TFrame')
            buttons.pack(fill='x',pady=4)
            mute=ttk.Button(buttons,text='Mute',width=4,command=lambda n=i:self.mute(n))
            mute.pack(side='left',fill='x',expand=True)
            self.mutes.append(mute)
            if i<5:
                solo=ttk.Button(buttons,text='Solo',width=4,command=lambda n=i:self.isolate(n))
                solo.pack(side='left',fill='x',expand=True)
                self.solos.append(solo)
        memory=ttk.Frame(self.frame,style='Card.TFrame')
        memory.pack(fill='x',pady=6)
        ttk.Label(memory,text='Player memory',style='CardHeading.TLabel').pack(side='left')
        self.profile=ttk.Combobox(memory,state='readonly',width=19,values=PROFILES)
        self.profile.current(self.live.memory.index)
        self.profile.bind('<<ComboboxSelected>>',self.choose)
        self.profile.pack(side='left',padx=8)
        self.forget=ttk.Button(memory,text='Forget player',command=self.forget_player)
        self.forget.pack(side='right')
        self.info=tk.StringVar(memory,'')
        ttk.Label(memory,textvariable=self.info,style='Hint.TLabel',wraplength=320).pack(side='left')
        self.confirm=False
        self.recall()

    def export_vst(self):
        from tkinter import filedialog
        from .vst_preset import export_vst_preset
        name=''.join(c for c in self.stage.current_name if c.isalnum() or c in " -_'")
        path=filedialog.asksaveasfilename(parent=self.app.root,
            title='MES Native Preview - compatible controls only',
            defaultextension='.vstpreset',filetypes=[('VST3 preset','*.vstpreset')],
            initialfile=(name.strip() or 'MESI')+'.vstpreset')
        if path:
            try:
                export_vst_preset(path,self.app.pipeline_snapshot())
                self.app.status.set('VST preset exported with compatible controls. Use Save sound for all pedals and patterns.')
            except (OSError,ValueError,tk.TclError) as error:
                self.app.show_error(error)

    def toggle(self):
        self.open=not self.open
        self.frame.grid() if self.open else self.frame.grid_remove()
        self.button.configure(text='Band mixer -' if self.open else 'Band mixer +')
        self.stage.room.canvas.yview_moveto(0)

    def choose(self,event=None):
        try:self.live.memory.select(self.profile.current())
        except (OSError,ValueError) as error:
            self.profile.current(self.live.memory.index)
            self.live.memory.problem=str(error)
        self.confirm=False
        self.forget.configure(text='Forget player')

    def forget_player(self):
        if not self.confirm:
            self.confirm=True
            self.forget.configure(text='Confirm forget')
            return
        self.confirm=False
        self.forget.configure(text='Forget player')
        try:self.live.memory.reset()
        except (OSError,ValueError) as error:self.live.memory.problem=str(error)

    def recall(self,clear=True):
        if clear:
            self.muted.clear()
            self.solo=None
        for value,level in zip(self.levels,self.live.band.levels):value.set(100*level)
        self.follow.set(self.live.band.follow_tempo)
        self.adjust()

    def reset(self):
        for value in self.levels:value.set(100)
        self.muted.clear()
        self.solo=None
        self.adjust()

    def tempo(self):
        self.follow.set(not self.follow.get())
        self.adjust()

    def mute(self,n):
        self.muted.symmetric_difference_update({n})
        if self.solo==n:self.solo=None
        self.adjust()

    def isolate(self,n):
        self.solo=None if self.solo==n else n
        self.muted.discard(n)
        self.adjust()

    def adjust(self,value=None):
        levels=tuple(round(min(1.,max(0.,v.get()/100)),4) for v in self.levels)
        settings=BandSettings(levels,self.follow.get())
        if settings!=self.live.band:self.live.set_band(settings)
        self.live.mix.target=tuple(0. if i in self.muted or (self.solo is not None and i not in (self.solo,5))
                                   else level for i,level in enumerate(levels))
        for i,level in enumerate(levels):
            self.mutes[i].configure(text='On' if i in self.muted else 'Mute')
            if i<5:self.solos[i].configure(text='All' if self.solo==i else 'Solo')
            self.readouts[i].set('Muted' if i in self.muted else 'Solo' if i==self.solo else f'{level:.0%}')
        self.pulse.configure(text='Tempo follows you' if self.follow.get() else 'Tempo fixed')

    def poll(self):
        self.live.memory.poll()
        changed=self.live.changed_scene()
        if changed is not None:
            self.stage.load(seamless=True,scene=changed)
            # Another selection can arrive between the downbeat and this UI poll.
            pending=self.live._queued_scene
            if pending is not None:self.stage.show_queued(pending)
        elif self.stage.waiting and self.live._queued_scene is None:
            self.stage.choice.set(self.stage.current_name)
            self.stage.waiting=False
            self.stage.description.set('Change cancelled. Play a key to start again.')
        if not self.open:return
        r=self.live.runtime
        band=r.duet.backing
        section,cue=band.form.snapshot
        mode='Locked' if r.following_pulse and r.pulse.locked else 'Listening' if r.following_pulse else 'Fixed'
        if r.duet.settings.behavior not in GROWING_BEHAVIORS or not r.duet.snapshot[0]:
            section=cue=''
        self.caption.set('  /  '.join(s for s in (f'{mode}  {r.duet._bpm:.0f} BPM',section,cue) if s))
        mem=self.live.memory
        self.forget.state(['!disabled'] if mem.index else ['disabled'])
        self.info.set(mem.problem or ('Local memory across sounds  /  '+str(mem.stats[8])+' notes' if mem.index else 'Choose a player to remember across sessions.'))
        for meter,peak in zip(self.meters,self.live.mix.peaks):
            meter.configure(value=min(1.,(peak*4)**.5))
