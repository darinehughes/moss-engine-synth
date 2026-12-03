"""Branded pedal enclosures around the existing FX variables and controls."""
import tkinter as tk
from tkinter import ttk
from .pedal_ui import RotaryDial, PedalSwitch
from .pedal_art import PedalArt, titles

BRANDS=(
    ('Moss Fuzz','FUZZ / GROW SOME GRIT','#07251c','#e2da8b',('fuzz_drive','fuzz_mix'),('Drive','Mix')),
    ("Bram's Breakfast",'TREMOLO / CHOP & PULSE','#2b130a','#ffd59b',('tremolo_hz','tremolo_depth'),('Rate','Depth')),
    ("Angler's Delay",'STEREO DELAY / CAST AN ECHO','#032b30','#83e5dd',('delay_ms','delay'),('Time','Mix')),
    ('Drowned Horizon','REVERB / DRIFT INTO THE DEEP','#100e28','#c5baf3',('decay_seconds','reverb'),('Decay','Depth')),
    ("Mamajuloosa's Pressure Cooker",'STEREO COMPRESSOR / THE DREAM BEFORE NAMES','#310608','#f1ca89',('comp_threshold_db','comp_ratio'),('Threshold','Ratio')),
)
BRANDS += (('Spanish Moss','CHORUS / SWAY IN THE MOONLIGHT','#08232b','#d0dfbe',('chorus_hz','chorus_mix'),('Sway','Double')),
           ('Night Lens Radio','RING MOD / TUNE THE STRANGE','#1e0b20','#edb8ef',('ring_hz','ring_mix'),('Tune','Strange')))
BRANDS += (('Moss Cathedral','REVERB / ROOM FOR A DREAM','#08231f','#cbe9af',('cathedral_seconds','cathedral_mix'),('Length','Dream')),
           ("Angler's Lanterns",'DISTANT ECHOES / LIGHT THE DEEP','#031727','#a8def3',('lantern_ms','lantern_mix'),('Spacing','Glow')))
BRANDS += (('Great Bloodclatt','WAVEFOLDER / GLORIOUS DISORDER','#2d0c05','#ffd596',('fold_drive','fold_mix'),('Fold','Mix')),
           ('Seven Crumbs','BITCRUSHER / BREAD BEFORE RULES','#251606','#f9dfa3',('crumb_bits','crumb_mix'),('Bits','Crumbs')),
           ('Free Willies','AUTO PAN / LET IT WANDER','#062c2e','#95eee0',('willies_hz','willies_mix'),('Rate','Wander')))
WET_FIELDS=(('fuzz_mix',),('tremolo_depth',),('delay',),('reverb','bloom','drift','mist','reverse','prism'),('comp_mix',))
WET_DEFAULTS=({'fuzz_mix':.45},{'tremolo_depth':.55},{'delay':.2},{'reverb':.3,'bloom':0.,'drift':0.,'mist':0.,'reverse':0.,'prism':0.},{'comp_mix':1.})

WET_FIELDS += (('chorus_mix',),('ring_mix',))
WET_DEFAULTS += ({'chorus_mix':.6},{'ring_mix':.35})
WET_FIELDS += (('cathedral_mix',),('lantern_mix',))
WET_DEFAULTS += ({'cathedral_mix':.7},{'lantern_mix':.65})

WET_FIELDS += (('fold_mix',),('crumb_mix',),('willies_mix',))
WET_DEFAULTS += ({'fold_mix':.5},{'crumb_mix':.6},{'willies_mix':.65})


def format_value(name,value):
    if name=='crumb_bits':return f'{value:.1f} bits'
    if name=='willies_hz':return f'{value:.2f} Hz'
    if name=='comp_ratio':return f'{value:.1f}:1'
    if name in ('comp_attack_ms','comp_release_ms'):return f'{value:.1f} ms'
    if name in ('comp_threshold_db','comp_knee_db','comp_makeup_db'):return f'{value:.1f} dB'
    if name in ('decay_seconds','cathedral_seconds'):return f'{value:.1f} s'
    if name in ('delay_ms','lantern_ms'):return f'{value:.0f} ms'
    if name in ('tone_hz','fuzz_tone_hz'):return f'{value:.0f} Hz'
    if name in ('tremolo_hz','chorus_hz','ring_hz'):return f'{value:.1f} Hz'
    if name=='delay_right_ratio':return f'{value:.2f}x'
    if name in ('noise_cut_db','fuzz_level_db'):return f'{value:.0f} dB'
    return f'{value*100:.0f}%'


def build_box(panel,parent,index,rows):
    title,subtitle,finish,accent,primary,knob_names=BRANDS[index]
    colors=dict(bg=finish,panel=finish,inset='#101b1b',hover='#46544e',border='#82928a',
                accent=accent,text='#fff5de',muted='#d2d7c8')
    box=tk.Frame(parent,bg=finish,relief='raised',borderwidth=6,padx=12,pady=12)
    box.grid(row=2 if index==4 else 5+(index-5)//2 if index>=5 else 3+index//2,column=0 if index==4 else (index-5)%2 if index>=5 else index%2,
             columnspan=2 if index==4 else 1,sticky='nsew',padx=6,pady=8)
    box.columnconfigure(0,weight=1)
    face=tk.Frame(box,bg=finish)
    face.grid(row=0,column=0,sticky='ew')
    face.columnconfigure(0,weight=1)
    art=PedalArt(index,finish,accent,total=306)
    panel.art_surfaces[index]=art
    hero=art.panel(face,108,150,width=350)
    hero.grid(row=1,column=0,sticky='ew')
    printed_title,printed_type=titles(index,title,subtitle)
    heading=art.panel(face,258,48,title=printed_title,subtitle=printed_type,width=350)
    heading.grid(row=2,column=0,sticky='ew')
    knobs=tk.Frame(face,bg=finish);knobs.grid(row=0,column=0,sticky='ew')
    lookup={row[0]:row for row in rows}
    for col,(name,label) in enumerate(zip(primary,knob_names)):
        _,detail,low,high=lookup[name];knobs.columnconfigure(col,weight=1)
        dial=RotaryDial(knobs,label,detail,panel.values[name],low,high,panel.values[name].get(),
                        lambda value:panel.changed(),colors,lambda value,name=name:format_value(name,value),compact=True)
        dial.grid(row=0,column=col,sticky='ew');panel.dials[name]=dial
        dial.paint_background=lambda c,col=col:art.paint(c,0,108,columns=2,column=col,shade=.8)
    controls=tk.Frame(box,bg=finish);controls.grid(row=2,column=0,sticky='ew',pady=6)
    controls.columnconfigure(1,weight=1)
    for row,(name,label,low,high) in enumerate(r for r in rows if r[0] not in primary):
        tk.Label(controls,text=label,bg=finish,fg=colors['text'],font=('Segoe UI',9),anchor='w').grid(row=row,column=0,sticky='w',pady=5)
        ttk.Scale(controls,from_=low,to=high,variable=panel.values[name],command=lambda value:panel.changed()).grid(row=row,column=1,sticky='ew',padx=8)
        panel.labels[name]=tk.Label(controls,bg=finish,fg=accent,width=8,anchor='e',font=('Consolas',10))
        panel.labels[name].grid(row=row,column=2,sticky='e')
    extras=tk.Frame(box,bg=finish);extras.grid(row=3,column=0,sticky='ew',pady=4)
    if index==0:
        ttk.Button(extras,text='PitGoat Drive!',command=panel.pitgoat).pack(side='left')
        tk.Label(extras,text='A fiercer fuzz recipe',bg=finish,fg=colors['muted']).pack(side='left',padx=8)
    elif index==1:
        for label,hz,depth in (('Hearth simmer',2.5,.35),('Breakfast chop',6.,.9)):
            ttk.Button(extras,text=label,command=lambda hz=hz,depth=depth:panel.breakfast(hz,depth)).pack(side='left',padx=4)
    elif index==2:
        tk.Label(extras,text='Set time from BPM',bg=finish,fg=colors['muted']).pack(anchor='w')
        timing=tk.Frame(extras,bg=finish);timing.pack(anchor='w',pady=4)
        for label,beats in (('1/8',.5),('Dotted 1/8',.75),('1/4',1.),('1/2',2.)):
            ttk.Button(timing,text=label,command=lambda beats=beats:panel.set_delay_beats(beats)).pack(side='left',padx=2)
        pattern=tk.Frame(extras,bg=finish);pattern.pack(anchor='w',pady=4)
        tk.Label(pattern,text='Echo pattern',bg=finish,fg=colors['text']).pack(side='left',padx=(0,8))
        combo=ttk.Combobox(pattern,textvariable=panel.echo_pattern,values=('pingpong','cascade','orbit','scatter','dub'),state='readonly',width=12)
        combo.pack(side='left');combo.bind('<<ComboboxSelected>>',lambda event:panel.changed())
        tk.Label(extras,text='Pattern mix at zero uses the direct stereo delay.',bg=finish,fg=colors['muted'],wraplength=370,justify='left').pack(anchor='w')
    elif index==4:
        from .compressor import RECIPES
        for number,name in enumerate(RECIPES):
            ttk.Button(extras,text=name,command=lambda name=name:panel.compressor_recipe(name)).grid(row=number//2,column=number%2,sticky='ew',padx=4,pady=3)
        meter=tk.Label(box,textvariable=panel.meter_text,bg=finish,fg=accent,font=('Consolas',14,'bold'))
        meter.grid(row=4,column=0,pady=8)
        tk.Label(box,text='Lower Threshold catches more notes. Ratio sets the squeeze. Makeup restores level.\nThe live meter shows reduction before makeup and parallel mix; offline previews do not drive it.',
                 bg=finish,fg=colors['muted'],font=('Segoe UI',9),wraplength=780,justify='center').grid(row=6,column=0,pady=6)
    box.rowconfigure(4,weight=1)
    switch=PedalSwitch(box,'Engage',lambda:panel.toggle_box(index),colors,width=210)
    switch.grid(row=5,column=0,pady=(8,0));panel.switches[index]=switch
    return box
