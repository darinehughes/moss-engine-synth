"""The Playroom's musical controls. Uses existing controllers and shared state."""
import tkinter as tk
from .jam_styles import GROWING_BEHAVIORS
from .horizon_voice import HORIZONS
from tkinter import ttk
from dataclasses import replace
import math
from .performance_scenes import performance_scenes, MACROS, macro_values
from .duet import BEHAVIORS, KEYS, SCALES
from .pedal_ui import RotaryDial


class PerformancePanel:
    def __init__(self, root, room):
        self.room, self.app = room, room.app
        from .first_light import first_light_presets
        from .song_garden_presets import song_garden_presets
        from .ambient_presets import ambient_presets
        from .opening_collection import opening_presets
        from .far_out_presets import far_out_presets
        from .character_presets import character_presets
        from .loafian_presets import loafian_presets
        from .new_instrument_presets import new_instrument_presets
        from .jam_circles import jam_circle_presets
        from .travelling_presets import travelling_presets
        from .horizon_presets import horizon_presets
        skies = horizon_presets()
        self.waiting=False
        self.current_name='Choose a scene...'
        self.scenes = song_garden_presets() + skies + travelling_presets() + jam_circle_presets() + new_instrument_presets() + loafian_presets() + character_presets() + opening_presets() + far_out_presets() + ambient_presets() + first_light_presets() + performance_scenes()
        self.collections = {
            'All presets': self.scenes, 'Horizons': skies, 'Travelling players': travelling_presets(), 'Jam Circles': jam_circle_presets(), 'New instruments': new_instrument_presets(), 'Loafian Bible': loafian_presets(), 'Song Gardens': song_garden_presets(),
            'Character voices': character_presets(), 'Opening collection': opening_presets(),
            'Far out': far_out_presets(), 'Ambient': ambient_presets(),
            'First Light': first_light_presets(), 'Performances': performance_scenes(),
        }
        self.collection = tk.StringVar(root, 'All presets')
        self.choice = tk.StringVar(root, 'Choose a scene...')
        self.description = tk.StringVar(root, 'Choose a preset. Play a key.')
        self.status = tk.StringVar(root, '')
        self.values = {key: tk.DoubleVar(root, 0.) for key in MACROS}
        self.dials = []
        self._editing = set()
        from .mesi_panel import MesiControl
        self.journey = MesiControl(root,self.app)
        self.app.mesi_journey = self.journey

    def build(self, parent, colors):
        self.frame=ttk.Frame(parent,style='Card.TFrame',padding=(0,8))
        self.frame.grid(row=1,column=0,sticky='ew')
        self.frame.columnconfigure(0,weight=1)
        # Presets stay in reach while the pedalboard scrolls underneath.
        self.preset_bar=ttk.Frame(self.room.frame,style='Card.TFrame',padding=(12,8))
        self.preset_bar.grid(row=0,column=0,columnspan=2,sticky='ew',pady=(0,6))
        heading=ttk.Frame(self.preset_bar,style='Card.TFrame');heading.pack(fill='x',pady=(0,6))
        ttk.Label(heading,text='CHOOSE YOUR SOUND',style='CardHeading.TLabel').pack(side='left')
        ttk.Button(heading,text='Load sound...',command=self.room.load).pack(side='right')
        ttk.Button(heading,text='Save my sound...',command=self.app.save_pipeline).pack(side='right',padx=8)
        top=ttk.Frame(self.preset_bar,style='Card.TFrame');top.pack(fill='x')
        self.collection_combo=ttk.Combobox(top,values=tuple(self.collections),textvariable=self.collection,state='readonly',width=18)
        self.collection_combo.pack(side='left',padx=(0,8))
        self.collection_combo.bind('<<ComboboxSelected>>',self.filter_collection)
        ttk.Button(top,text='<',width=3,command=lambda:self.browse(-1)).pack(side='left',padx=(0,6))
        self.combo=ttk.Combobox(top,values=tuple(s.name for s in self.scenes),textvariable=self.choice,state='readonly',width=28,font=('Segoe UI',12))
        self.combo.pack(side='left',fill='x',expand=True)
        ttk.Button(top,text='>',width=3,command=lambda:self.browse(1)).pack(side='left',padx=6)
        self.combo.bind('<<ComboboxSelected>>',self.load)
        ttk.Button(top,text='Hear preset',command=self.hear).pack(side='left',padx=8)
        ttk.Label(self.preset_bar,textvariable=self.description,style='Hint.TLabel',wraplength=850).pack(anchor='w',pady=(5,0))
        self.blend = ttk.Frame(self.preset_bar,style='Card.TFrame')
        ttk.Button(self.blend,text='Acoustic',command=lambda:self.set_blend(0)).pack(side='left')
        self.blend_scale = ttk.Scale(self.blend,from_=0,to=2,variable=self.app.values['mallet'],
            command=self.set_blend,takefocus=True)
        self.blend_scale.pack(side='left',fill='x',expand=True,padx=10)
        ttk.Button(self.blend,text='Dream',command=lambda:self.set_blend(2)).pack(side='left')
        self.blend_text=tk.StringVar(self.preset_bar,'')
        ttk.Label(self.blend,textvariable=self.blend_text,style='CardAccent.TLabel',width=12).pack(side='left',padx=10)
        ttk.Button(self.blend,text='Reset blend',command=lambda:self.set_blend(self.app.base_preset.mallet)).pack(side='right')
        self.journey.build(self.preset_bar)
        from .band_panel import BandPanel
        self.mixer=BandPanel(self,heading)
        self.horizons=ttk.Button(heading,text='Try Horizons',command=self.try_horizons,style='Nav.TButton')
        self.horizons.pack(side='left')
        board=ttk.Frame(self.frame,style='Card.TFrame');board.grid(row=6,column=0,sticky='ew')
        details=('Dark / clear','Dry / surrounding','Still / moving','Solo / together')
        for col,(name,detail) in enumerate(zip(MACROS,details)):
            board.columnconfigure(col,weight=1,uniform='musical')
            dial=RotaryDial(board,name,detail,self.values[name],0,100,0 if name=='Companion' else 50,
                            lambda value,name=name:self.change(name,value),colors,lambda v:f'{v:.0f}%')
            dial.grid(row=0,column=col,sticky='ew');self.dials.append(dial)
            entry=ttk.Spinbox(board,from_=0,to=100,increment=1,width=7,textvariable=self.values[name],
                              command=lambda name=name:self.commit(name))
            entry.grid(row=1,column=col,pady=(0,5))
            entry.bind('<FocusIn>',lambda e,name=name:self._editing.add(name))
            entry.bind('<FocusOut>',lambda e,name=name:self.finish(name))
            entry.bind('<Return>',lambda e,name=name:self.commit(name))
        self.macros=board
        board.grid_remove()
        self.macros_visible=False
        self.macro_button=ttk.Button(self.frame,text='Shape sound +',command=self.toggle_macros)
        self.macro_button.grid(row=3,column=0,pady=4)
        from .front_pedals import FrontPedals
        self.pedals=FrontPedals(self.frame,self.app)
        role=ttk.Frame(self.frame,style='Card.TFrame');role.grid(row=3,column=0,sticky='w',pady=4)
        panel=self.app.duet_panel
        for label,var,options,width in (
            ('Play alongside me',panel.behavior,BEHAVIORS,15),
            ('Key',panel.key,KEYS,3),('Scale',panel.scale,tuple(SCALES),16)):
            ttk.Label(role,text=label,style='Card.TLabel').pack(side='left',padx=(0,4))
            select=ttk.Combobox(role,textvariable=var,values=options,state='readonly',width=width)
            select.pack(side='left',padx=(0,10));select.bind('<<ComboboxSelected>>',lambda e:panel.changed())
        listen=ttk.Frame(self.frame,style='Card.TFrame');listen.grid(row=4,column=0,sticky='w',pady=4)
        ttk.Label(listen,text='Listen to',style='Card.TLabel').pack(side='left',padx=(0,8))
        for mode in ('Together','Lead only','Partner only'):
            ttk.Radiobutton(listen,text=mode,value=mode,variable=panel.audition,
                            command=lambda:self.app.duet_audition(panel.audition.get())).pack(side='left',padx=(0,8))
        ttk.Label(self.frame,textvariable=self.status,style='CardAccent.TLabel',wraplength=740).grid(row=5,column=0,sticky='w',pady=5)
        self._details=(role,listen)
        self.details_visible=False
        for widget in self._details:widget.grid_remove()
        self.detail_button=ttk.Button(self.frame,text='Atmosphere & companion +',command=self.toggle_details)
        self.detail_button.grid(row=3,column=0,sticky='e',pady=4)
        role.grid_configure(row=7);role.grid_remove()
        listen.grid_configure(row=8);listen.grid_remove()
        self.growth=ttk.Frame(self.frame,style='Card.TFrame')
        self.growth.grid(row=4,column=0,sticky='ew',pady=4)
        from .song_garden import STAGES
        self.stage_labels=[]
        for title in STAGES:
            label=ttk.Label(self.growth,text=title.upper(),style='CardMuted.TLabel',padding=(8,4))
            label.pack(side='left',padx=(0,8));self.stage_labels.append(label)
        self.growth_button=ttk.Button(self.growth,text='Until Stop',command=self.toggle_growth)
        self.growth_button.pack(side='right')
        self.drums_button=ttk.Button(self.growth,text='Drums grow / Off',command=self.toggle_drums)
        self.drums_button.pack(side='right',padx=8)
        # Live status is concise; longer advice appears only in the disclosure.
        self.refresh()

    def attach_atmosphere(self,frame):
        self._details=(*self._details,frame);frame.grid_remove()

    def toggle_details(self):
        self.details_visible=not self.details_visible
        for widget in self._details:
            widget.grid() if self.details_visible else widget.grid_remove()
        self.detail_button.configure(text='Atmosphere & companion -' if self.details_visible else 'Atmosphere & companion +')
        self.app._fit_window()

    def toggle_macros(self):
        self.macros_visible=not self.macros_visible
        self.macros.grid() if self.macros_visible else self.macros.grid_remove()
        self.macro_button.configure(text='Shape sound -' if self.macros_visible else 'Shape sound +')
        self.app._fit_window()

    def try_horizons(self):
        self.collection.set('Horizons')
        self.filter_collection()
        self.choice.set(self.collections['Horizons'][0].name)
        self.load()

    def set_blend(self,value):
        if self.app.loading or self.app.base_preset.instrument not in HORIZONS:
            return
        self.app.values['mallet'].set(float(value))
        self.app.control_changed('mallet')
        self.refresh_blend()
        self.app.status.set('Hold a chord and slide from the recorded instrument into the dream layer.')

    def refresh_blend(self):
        if not hasattr(self,'blend'):return
        if self.app.base_preset.instrument in HORIZONS:
            if not self.blend.winfo_manager():
                self.blend.pack(fill='x',pady=(6,0),before=self.journey.frame)
            self.blend_text.set(f"{self.app.values['mallet'].get()*50:.0f}% dream")
        elif self.blend.winfo_manager():
            self.blend.pack_forget()

    def filter_collection(self,event=None):
        names=tuple(scene.name for scene in self.collections[self.collection.get()])
        self.combo.configure(values=names)
        # Filtering is navigation, not a sound change. Preserve the current rack.

    def browse(self,direction):
        names=[scene.name for scene in self.collections[self.collection.get()]]
        if self.choice.get() in names:
            index=(names.index(self.choice.get())+direction)%len(names)
        else:index=0 if direction>0 else len(names)-1
        self.choice.set(names[index]);self.load()

    def toggle_growth(self):
        settings=self.app.live.duet_settings
        self.app.duet_changed(replace(settings,continuation='4 bars' if settings.continuation=='Until Stop' else 'Until Stop'))
        self.refresh()

    def toggle_drums(self):
        panel=self.app.drum_panel
        panel.change(replace(panel.current(),grow=not panel.current().grow))
        self.refresh()

    def show_queued(self,scene):
        self.waiting=True
        self.choice.set(scene.name)
        self.description.set('Next bar  /  '+scene.name+'  /  Keep playing to carry the groove across.')

    def load(self,event=None,*,seamless=False,scene=None):
        scene=scene or next((s for s in self.scenes if s.name==self.choice.get()),None)
        if scene is None:return
        try:
            if not seamless and self.app.live.queue_scene(scene):
                self.show_queued(scene)
                return
            self.waiting=False
            self.choice.set(scene.name)
            self.current_name=scene.name
            live=self.app.live
            if seamless:self.app.apply_pipeline(scene.pipeline,seamless=True)
            elif (live.output is not None and not live.sequencer.snapshot[0] and not live.drums.snapshot[0]
                  and not live._cleanup_failed and not live._stop_fade.stopping):
                live.cancel_scene()
                live.changed_scene()
                live.set_band(scene.pipeline.band)
                self.app.apply_pipeline(scene.pipeline,seamless=True)
                if hasattr(self,'mixer'):self.mixer.recall()
            else:self.app.apply_pipeline(scene.pipeline)
            self.room.mode='scene';self.room.describe()
            self.app.shape.set('Single note')
            from .ui import note_name
            self.app.root_note=(48 if scene.pipeline.instrument.instrument=='bass' else 60)+scene.pipeline.duet.key
            if scene.preview_note is not None:
                self.app.root_note=scene.preview_note
            self.app.octave.set('C3-C4' if self.app.root_note<60 else 'C4-C5' if self.app.root_note<72 else 'C5-C6')
            self.app.note_text.set('Root: '+note_name(self.app.root_note))
            self.app.draw_keyboard()
            self.description.set(scene.mood+'. Play a key, or Hear preset.')
            self.app.status.set(scene.name+' ready. Play a key, or Hear preset for an example. Undo setup change restores your sound.')
            if seamless:self.app.status.set('Now playing '+scene.name+'. Your band mix stays with you.')
            self.refresh()
        except (ValueError,RuntimeError,OSError,tk.TclError) as error:self.app.show_error(error)

    def hear(self):
        if self.waiting:
            self.app.status.set('The next preset is queued. Keep playing or wait for the next bar.')
            return
        if self.choice.get()=='Choose a scene...':
            self.choice.set(self.scenes[0].name);self.load()
        if self.app.base_preset.instrument in HORIZONS:
            self.app.shape.set('Single note')
            self.app.play()
            return
        if self.app.live.duet_settings.behavior in GROWING_BEHAVIORS:
            self.app.duet_changed(replace(self.app.live.duet_settings,follow='My playing'))
            self.app.shape.set('Single note');self.app.play();return
        self.app.duet_changed(replace(self.app.live.duet_settings,follow='Sequencer'))
        self.room.mode='scene_demo';self.room.describe()
        self.app.play_sequence()

    def change(self,name,value):
        if not math.isfinite(value) or not 0<=value<=100:
            raise ValueError('Enter a value from 0 to 100.')
        self.app.set_performance_control(name,float(value)/100)
        self.refresh()

    def commit(self,name):
        try:self.change(name,float(self.values[name].get()))
        except (ValueError,tk.TclError):
            self.app.status.set('Enter a musical control value from 0 to 100.')
            self._editing.discard(name);self.refresh()

    def finish(self,name):
        self.commit(name);self._editing.discard(name);self.refresh()

    def refresh(self):
        app=self.app;duet=app.live.duet_settings
        self.refresh_blend()
        self.journey.refresh()
        if hasattr(self, 'pedals'):
            self.pedals.improv.refresh()
        for key,value in macro_values(app.current(),app.effects.current(),duet).items():
            if key not in self._editing:
                try:current=float(self.values[key].get())
                except (ValueError,tk.TclError):current=float('nan')
                shown=round(value*100,1)
                if not math.isfinite(current) or abs(current-shown)>.001:self.values[key].set(shown)
        runtime=app.live.runtime.duet
        source=' / following the scene example' if duet.follow=='Sequencer' else ' / following your keys'
        activity='Ready for your phrase' if runtime.activity=='Companion off' else runtime.activity
        text=activity+source+' / '+duet.meter if duet.enabled else 'Solo. Turn Companion up to invite a partner.'
        if duet.enabled and duet.behavior in GROWING_BEHAVIORS and runtime.snapshot[0]:
            text=activity+' / '+duet.meter+' / '+runtime.backing.rhythm.performance.label
        if self.status.get()!=text:self.status.set(text)
        if hasattr(self,'growth'):
            growing=duet.enabled and duet.behavior in GROWING_BEHAVIORS
            self.growth.grid() if growing else self.growth.grid_remove()
            for label in self.stage_labels:
                active=growing and runtime.snapshot[0] and label.cget('text').casefold()==runtime.backing.song_stage.casefold()
                label.configure(style='CardAccent.TLabel' if active else 'CardMuted.TLabel')
            self.growth_button.configure(text='Keeps growing / until Stop' if duet.continuation=='Until Stop' else 'Replies for 4 bars')
            self.drums_button.configure(text='Drums grow / '+('On' if app.drum_panel.current().grow else 'Off'))

    def set_theme(self,colors):
        for dial in self.dials:dial.set_theme(colors)
        self.pedals.set_theme(colors)
        if hasattr(self,'mixer'):
            for art in self.mixer.art:art.set_contrast(colors['bg']=='#000000')
