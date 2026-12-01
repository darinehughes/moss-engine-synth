"""A small, silent-by-default front door to the existing workshop engines."""
from dataclasses import replace
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from .presets import INSTRUMENTS, atomic_write
from .getting_started import starter_pipeline
from .duet_examples import duet_examples
from .continuation import CONTINUATIONS
from .duet import KEYS

VIEWS = ('Playroom', 'Workshop')
CHORDS = (('C major', 60, 'Major chord'), ('F major', 65, 'Major chord'),
          ('A minor', 69, 'Minor chord'), ('G major', 67, 'Major chord'))


def load_view(path):
    try:
        with Path(path).open('rb') as stream:
            payload = stream.read(4097)
        if len(payload) > 4096:
            return 'Playroom'
        data = json.loads(payload.decode('utf-8'))
        if (isinstance(data, dict) and type(data.get('version')) is int
                and data['version'] == 1 and data.get('view') in VIEWS):
            return data['view']
    except (OSError, UnicodeError, ValueError, RecursionError):
        pass
    return 'Playroom'


def save_view(path, view):
    if view not in VIEWS:
        raise ValueError('Choose Playroom or Workshop.')
    atomic_write(Path(path), (json.dumps({'version': 1, 'view': view})+'\n').encode('utf-8'))


class PlayRoom:
    def __init__(self, root, app):
        self.root, self.app = root, app
        self.mode = 'instrument'
        self.title = tk.StringVar(root, '1. Choose a sound. 2. Press Play.')
        self.tip = tk.StringVar(root, 'Your warm marimba is ready. No MIDI keyboard needed: click the piano below or try a chord.')
        self.action_text = tk.StringVar(root, 'Play a phrase')
        self.connection = tk.StringVar(root, '')
        self.follow_text = tk.StringVar(root, 'Your turn: follow my playing')
        self.carry_status=tk.StringVar(root,'Waiting for your first note.')
        self._carry_visible=None
        self.level_text = tk.StringVar(root, '')
        from .performance_panel import PerformancePanel
        self.performance=PerformancePanel(root,self)
        from .soundscape_panel import SoundscapePanel
        self.soundscapes=SoundscapePanel(root,app)

    def build(self, colors):
        self.frame = ttk.Frame(self.root)
        self.frame.grid(row=1, column=0, sticky='nsew', padx=12)
        self.frame.columnconfigure(0, weight=1); self.frame.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(self.frame, highlightthickness=0, yscrollincrement=24)
        self.canvas.grid(row=0, column=0, sticky='nsew')
        scroll = ttk.Scrollbar(self.frame, orient='vertical', command=self.canvas.yview)
        scroll.grid(row=0, column=1, sticky='ns'); self.canvas.configure(yscrollcommand=scroll.set)
        self.content = ttk.Frame(self.canvas, padding=18, style='Card.TFrame', relief='ridge', borderwidth=3)
        self.content.columnconfigure(0, weight=1)
        self.window = self.canvas.create_window(0, 0, window=self.content, anchor='nw')
        self.canvas.bind('<Configure>', lambda e:self.canvas.itemconfigure(self.window, width=e.width))
        self.content.bind('<Configure>', lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        card = self.content
        heading = ttk.Frame(card, style='Card.TFrame'); heading.grid(row=0, column=0, sticky='ew')
        heading.columnconfigure(0, weight=1)
        ttk.Label(heading, text='HEARTH PLAYROOM', style='LoreTitle.TLabel').grid(row=0, column=0, sticky='w')
        ttk.Label(heading, text='Make your first little musical mess.', style='Card.TLabel').grid(row=1, column=0, sticky='w')
        self.art = ttk.Label(heading, style='Card.TLabel')
        self.art.grid(row=0, column=1, rowspan=2, padx=(10,0))
        try:
            from PIL import Image,ImageTk
            from .paths import app_root
            with Image.open(app_root()/'art/pantheon-companions.png') as source:
                picture=source.copy(); picture.thumbnail((176,99))
            self._art_image=ImageTk.PhotoImage(picture,master=self.root); self.art.configure(image=self._art_image)
        except (ImportError,OSError,tk.TclError):
            self.art.configure(text='POWERED BY MOSS')
        choices = ttk.Frame(card, style='Card.TFrame'); choices.grid(row=1, column=0, sticky='ew', pady=(8,10))
        self.path_buttons = {}
        for i,(key,label) in enumerate((('instrument','Play an instrument'),('groove','Build a groove'),('duet','Meet your duet'))):
            choices.columnconfigure(i,weight=1)
            button=ttk.Button(choices,text=label,command=lambda key=key:self.prepare(key))
            button.grid(row=0,column=i,sticky='ew',padx=3); self.path_buttons[key]=button
        ttk.Label(card,textvariable=self.title,style='CardHeading.TLabel').grid(row=2,column=0,sticky='w')
        ttk.Label(card,textvariable=self.tip,style='Hint.TLabel',wraplength=740).grid(row=3,column=0,sticky='w',pady=(4,8))
        voice = ttk.Frame(card,style='Card.TFrame'); voice.grid(row=4,column=0,sticky='ew')
        ttk.Label(voice,text='Your instrument',style='Card.TLabel').pack(side='left',padx=(0,8))
        self.voices=ttk.Combobox(voice,textvariable=self.app.instrument,values=tuple(INSTRUMENTS.values()),state='readonly',width=22)
        self.voices.pack(side='left'); self.voices.bind('<<ComboboxSelected>>',self.app.select_instrument)
        ttk.Label(voice,textvariable=self.app.sound_choice,style='Hint.TLabel',wraplength=330).pack(side='left',padx=12)
        actions=ttk.Frame(card,style='Card.TFrame'); actions.grid(row=5,column=0,sticky='w',pady=10)
        self.play_button=ttk.Button(actions,text='',textvariable=self.action_text,style='Play.TButton',command=self.play)
        self.play_button.pack(side='left',padx=(0,8))
        ttk.Button(actions,text='STOP / Esc',style='Stop.TButton',command=self.app.stop).pack(side='left',padx=(0,8))
        self.follow_button=ttk.Button(actions,text='',textvariable=self.follow_text,command=self.follow_me)
        self.follow_button.pack(side='left'); self.follow_button.pack_forget()
        self.carry=ttk.Frame(card,style='Card.TFrame')
        ttk.Label(self.carry,text='After input stops',style='Card.TLabel').pack(side='left',padx=(0,8))
        self.carry_choice=ttk.Combobox(self.carry,textvariable=self.app.duet_panel.continuation,values=CONTINUATIONS,state='readonly',width=13)
        self.carry_choice.pack(side='left',padx=(0,10));self.carry_choice.bind('<<ComboboxSelected>>',lambda event:self.app.duet_panel.changed())
        ttk.Label(self.carry,textvariable=self.carry_status,style='Hint.TLabel',wraplength=370).pack(side='left')
        chords=ttk.Frame(card,style='Card.TFrame'); chords.grid(row=7,column=0,sticky='w',pady=(0,10))
        ttk.Label(chords,text='Try a chord',style='Card.TLabel').pack(side='left',padx=(0,8))
        self.chord_buttons=[]
        for label,note,shape in CHORDS:
            button=ttk.Button(chords,text=label,command=lambda note=note,shape=shape:self.chord(note,shape))
            button.pack(side='left',padx=3); self.chord_buttons.append(button)
        shape=ttk.Frame(card,style='Card.TFrame'); shape.grid(row=8,column=0,sticky='ew',pady=4); shape.columnconfigure(1,weight=1)
        ttk.Label(shape,text='Volume',style='Card.TLabel').grid(row=0,column=0,sticky='w',padx=(0,8))
        ttk.Scale(shape,from_=-48,to=-6,variable=self.app.values['output_db'],command=lambda value:self.app.control_changed('output_db')).grid(row=0,column=1,sticky='ew')
        ttk.Label(shape,textvariable=self.level_text,style='Card.TLabel',width=9).grid(row=0,column=2,padx=(8,0))
        from .pedal_ui import PedalSwitch
        self.awesome=PedalSwitch(shape,'MAKE AWESOME',self.app.make_awesome,colors,primary=True,width=230)
        self.awesome.grid(row=1,column=0,columnspan=2,sticky='w',pady=5)
        self.undo=ttk.Button(shape,text='Undo Awesome',command=self.app.undo_awesome)
        self.undo.grid(row=1,column=2)
        awesome_controls=ttk.Frame(card,style='Card.TFrame')
        awesome_controls.grid(row=9,column=0,sticky='ew');awesome_controls.columnconfigure(1,weight=1)
        directions=ttk.Frame(awesome_controls,style='Card.TFrame');directions.grid(row=0,column=0,columnspan=3,sticky='w')
        for index,title in enumerate(('Moss Bloom','Fallen Chime Pulse','Drowned Horizon','Night Lens Orbit')):
            ttk.Button(directions,text=title,command=lambda i=index:self.app.make_awesome(i)).pack(side='left',padx=(0,6))
        self.compare=ttk.Button(awesome_controls,text='Compare original',command=self.app.compare_awesome)
        self.compare.grid(row=1,column=0,pady=5,padx=(0,8))
        self.awesome_mix=ttk.Scale(awesome_controls,from_=0,to=100,variable=self.app.awesome_amount,
                                  command=lambda value:self.app.set_awesome_amount(float(value)))
        self.awesome_mix.grid(row=1,column=1,sticky='ew')
        ttk.Label(awesome_controls,textvariable=self.app.awesome_amount_label,style='Card.TLabel').grid(row=1,column=2,padx=8)
        ttk.Label(awesome_controls,textvariable=self.app.awesome_take,style='CardAccent.TLabel').grid(row=2,column=0,columnspan=3,sticky='w')
        ttk.Label(awesome_controls,text='Bloom, grit, pulse and space. Compare, adjust the mix, then KEEP THAT! below the piano.',style='Hint.TLabel',wraplength=740).grid(row=3,column=0,columnspan=3,sticky='w')
        keep=ttk.Frame(card,style='Card.TFrame'); keep.grid(row=10,column=0,sticky='w',pady=(12,8))
        for title,command in (('Save my sound...',self.app.save_pipeline),('Load sound...',self.load),('Undo setup change',self.restore),('More sound controls',lambda:self.app.set_workspace('Workshop'))):
            button=ttk.Button(keep,text=title,command=command)
            button.pack(side='left',padx=(0,8))
            if title=='Undo setup change':self.restore_button=button
        ttk.Label(card,text='Save my sound remembers the sound. KEEP THAT! remembers your playing. Find it in Songs & moments.',style='Hint.TLabel',wraplength=740).grid(row=11,column=0,sticky='w',pady=4)
        ttk.Label(card,textvariable=self.connection,style='Hint.TLabel',wraplength=740).grid(row=12,column=0,sticky='w',pady=4)
        ttk.Button(card,text='No sound? / Connect a keyboard',command=self.toggle_help).grid(row=13,column=0,sticky='w')
        self.help=ttk.Frame(card,style='Card.TFrame')
        ttk.Label(self.help,text='1. Press a Play button or a piano key. Setup buttons are silent.\n2. Check your speakers/headphones and the instrument level.\n3. Open Sound & MIDI settings to choose an output or reconnect your USB controller.\nNo controller is required. STOP clears notes and leaves MIDI ready.',style='Hint.TLabel',wraplength=740).pack(anchor='w')
        ttk.Button(self.help,text='Open Sound & MIDI settings',command=lambda:self.app.show_page('midi')).pack(anchor='w',pady=6)
        self.help_visible=False
        # Insert the performance surface above the existing guided tools.
        for child in card.winfo_children():
            info=child.grid_info()
            if info and int(info['row'])>=1:child.grid_configure(row=int(info['row'])+1)
        self.tools_visible=False
        self._tool_widgets=[]
        for child in card.winfo_children():
            info=child.grid_info()
            if info and int(info['row'])!=0 and child is not shape:
                self._tool_widgets.append((child,dict(info)));child.grid_remove()
        heading.grid_remove()
        from .atlas_skin import AtlasBanner
        self.banner=AtlasBanner(card)
        shape.grid_configure(row=2)
        self._shape=shape
        self.performance.build(card,colors)
        self.tools_button=ttk.Button(self.performance.frame,text='Playing tools +',command=self.toggle_tools,style='Nav.TButton')
        self.tools_button.grid(row=3,column=0,sticky='w',pady=4)
        self.soundscapes.build(self.performance.frame)
        self.performance.attach_atmosphere(self.soundscapes.frame)
        self.refresh()

    def toggle_tools(self):
        self.tools_visible=not self.tools_visible
        if not self.tools_visible:
            self.help.grid_remove();self.help_visible=False
        for widget,info in self._tool_widgets:
            if self.tools_visible:
                options={k:v for k,v in info.items() if k!='in'}
                options['row']=int(info['row'])+4
                widget.grid(**options)
            else:widget.grid_remove()
        self.tools_button.configure(text='Playing tools -' if self.tools_visible else 'Playing tools +')
        self._carry_visible=None;self.refresh()
        self.app._fit_window()

    def set_theme(self, colors):
        self.banner.set_theme(colors)
        self.canvas.configure(bg=colors['bg']); self.awesome.set_theme(colors);self.performance.set_theme(colors)

    def prepare(self, mode):
        try:
            if mode not in ('instrument','groove','duet'):raise ValueError('Choose a Playroom setup.')
            pipeline=duet_examples()[1].pipeline if mode=='duet' else starter_pipeline(mode)
            self.app.apply_pipeline(pipeline)
            self.mode=mode
            self.app.shape.set('Single note'); self.app.root_note=60; self.app.octave.set('C4-C5'); self.app.note_text.set('Root: C4'); self.app.draw_keyboard()
            self.describe()
            self.app.status.set('Setup ready. Press '+self.action_text.get()+' to listen. Undo setup change restores your previous sound.')
        except (ValueError,RuntimeError,OSError,tk.TclError) as error:self.app.show_error(error)

    def describe(self):
        descriptions={
            'instrument':('Your instrument is ready.','Click the piano, try the chord buttons, or play a phrase. Change Your instrument to explore seven voices.','Play a phrase'),
            'groove':('Your first groove: Hearth waltz / 3/4','Press Start groove for melody + drums. Play along on the piano; open Workshop > Sequence or Drums to change the pattern.','Start groove'),
            'duet':('Meet your duet: melody + chords + bass','Hear a high glass melody with generated keys and bass below it. Then choose Your turn and play your own melody.','Hear the duet'),
            'follow':('Your turn: the companion follows you.','Play in the displayed key and scale, then leave a gap. Change Companion role to choose its response.','Play a phrase'),
            'scene':('Your scene is ready.','Play your own notes. Hear this scene plays an example; Your turn hands the companion back to you.','Hear this scene'),
            'scene_demo':('Hear the scene, then make it yours.','The companion follows the example. Choose Your turn to play your own melody.','Hear this scene'),
            'current':('Your current sound is ready.','Your workshop settings are preserved. Play this sound, or choose a starting setup above.','Play a phrase'),
        }
        title,tip,action=descriptions[self.mode]
        self.title.set(title); self.tip.set(tip); self.action_text.set(action)
        if hasattr(self,'follow_button'):
            self.follow_button.pack(side='left') if self.mode in ('duet','scene_demo') else self.follow_button.pack_forget()
        if hasattr(self,'path_buttons'):
            for key,button in self.path_buttons.items():
                button.configure(style='Selected.Nav.TButton' if key==self.mode or (key=='duet' and self.mode=='follow') else 'TButton')

    def use_current(self):
        self.mode='current'; self.describe()

    def play(self):
        if self.mode=='scene_demo':self.performance.hear()
        elif self.mode=='scene':self.performance.hear()
        elif self.mode=='groove':self.app.play_drums(True)
        elif self.mode=='duet':self.app.play_sequence()
        else:
            previous=self.app.shape.get()
            try:
                self.app.shape.set('Little coastal phrase'); self.app.play()
            finally:self.app.shape.set(previous)

    def chord(self, note, shape):
        # Keep the ordinary piano in single-note mode after this explicit audition.
        previous=self.app.shape.get()
        try:
            self.app.root_note=note; self.app.note_text.set('Root: '+KEYS[note%12])
            self.app.shape.set(shape); self.app.draw_keyboard(); self.app.play()
        finally:self.app.shape.set(previous)

    def follow_me(self):
        try:
            self.app.stop(announce=False)
            settings=replace(self.app.live.duet_settings,enabled=self.app.live.duet_settings.enabled if self.mode=='scene_demo' else True,follow='My playing')
            self.app.duet_changed(settings); self.mode='follow'; self.describe()
            self.app.status.set('Ready for your melody. Click piano keys, play MIDI, or press Play a phrase.')
        except (ValueError,RuntimeError,OSError,tk.TclError) as error:self.app.show_error(error)

    def restore(self):
        self.app.restore_previous_sound(); self.use_current()

    def load(self):
        self.app.load_pipeline(); self.use_current()

    def toggle_help(self):
        self.help_visible=not self.help_visible
        if self.help_visible:
            self.help.grid(row=22,column=0,sticky='ew',pady=8)
            self.root.after_idle(lambda:self.canvas.yview_moveto(1))
        else:self.help.grid_remove()

    def refresh(self):
        if hasattr(self,'compare'):
            available=self.app._awesome_undo is not None
            self.compare.configure(text='Return to Awesome' if self.app._awesome_original_active else 'Compare original',state='normal' if available else 'disabled')
            self.awesome_mix.state(['!disabled'] if available else ['disabled'])
        if not hasattr(self,'undo'):return
        self.undo.configure(state='normal' if self.app._awesome_undo is not None else 'disabled')
        self.restore_button.configure(state='normal' if getattr(self.app,'_recovery_sound',None) is not None else 'disabled')
        self.performance.refresh()
        self.soundscapes.refresh()
        self.level_text.set(f"{10**((self.app.values['output_db'].get()+6)/20)*100:.0f}%")
        live=self.app.live
        visible=live.duet_settings.enabled and getattr(self,'tools_visible',True)
        if visible!=self._carry_visible:
            self.carry.grid(row=11,column=0,sticky='w',pady=(0,8)) if visible else self.carry.grid_remove()
            self._carry_visible=visible
        active=live.runtime.duet.snapshot[0]
        carry=('Continuing / '+live.duet_settings.continuation+'. STOP ends it.' if live.runtime.duet.continuing else 'Following your notes.' if active else 'Waiting for notes. Choosing a reply never starts playback.')
        if self.carry_status.get()!=carry:self.carry_status.set(carry)
        midi=('Keyboard: '+live.input_name.get()) if live.input is not None else 'No MIDI keyboard connected; the on-screen piano is ready.'
        text=midi+' Output: '+live.output_name.get()+'.'
        if self.connection.get()!=text:self.connection.set(text)
        signature=(live.duet_settings.key,live.duet_settings.scale)
        if signature!=getattr(self,'_chord_signature',None):
            self._chord_signature=signature
            key,scale=signature;minor=scale.startswith('Minor') or scale=='Dorian'
            degrees=(0,5,3,7) if minor else (0,5,9,7)
            qualities=(True,scale!='Dorian',False,True) if minor else (False,False,True,False)
            from .duet import KEYS
            for button,degree,is_minor in zip(self.chord_buttons,degrees,qualities):
                note=60+(key+degree)%12;shape='Minor chord' if is_minor else 'Major chord'
                button.configure(text=KEYS[note%12]+(' minor' if is_minor else ' major'),
                                 command=lambda note=note,shape=shape:self.chord(note,shape))
