"""One song lane and a waveform trim surface. File work belongs to MomentsPanel."""
from dataclasses import replace
import math
import tkinter as tk
from tkinter import ttk
from .engine import SR
from .moments import split_part


def time_text(frames):
    minutes,remainder=divmod(round(frames*1000/SR),60000)
    seconds,millis=divmod(remainder,1000)
    return f'{minutes}:{seconds:02d}.{millis:03d}'


def time_frames(text):
    try:
        pieces=text.strip().split(':')
        if len(pieces)==1:seconds=float(pieces[0])
        elif len(pieces)==2:
            minutes=int(pieces[0]);part=float(pieces[1])
            if minutes<0 or not 0<=part<60:raise ValueError()
            seconds=minutes*60+part
        else:raise ValueError()
        if not math.isfinite(seconds) or not 0<=seconds<=600:raise ValueError()
        return round(seconds*SR)
    except (TypeError,ValueError,AttributeError):
        raise ValueError('Enter a time such as 0:12.500, or 12.5 seconds.') from None


def song_layout(sketch, rows):
    result=[];position=0
    for clip in sketch.clips:
        row=rows.get(clip.identifier)
        try:length=clip.length(row.frames) if row is not None else 0
        except ValueError:length=0
        result.append((position,position+length));position+=length
    return tuple(result)


class SongTimeline:
    def __init__(self,parent,panel):
        self.panel=panel;self.selected=-1;self.cursor=0;self.zoom=1.
        self.waveforms={};self._wave_levels={};self.enabled=True;self._drag=None;self._trim=None
        self.colors=dict(panel='#20372b',inset='#0e1914',text='#f2eedc',muted='#b7c7b3',accent='#c2d98c',border='#455e43')
        self.frame=ttk.Frame(parent,style='Card.TFrame');self.frame.columnconfigure(0,weight=1)
        ttk.Label(self.frame,text='Drag parts into song order. Click a part to keep its best bit.',style='Hint.TLabel').grid(row=0,column=0,sticky='w')
        tools=ttk.Frame(self.frame,style='Card.TFrame');tools.grid(row=1,column=0,sticky='ew',pady=5)
        self.undo=ttk.Button(tools,text='Undo edit',command=panel.undo_song);self.undo.pack(side='left',padx=(0,6))
        self.redo=ttk.Button(tools,text='Redo',command=panel.redo_song);self.redo.pack(side='left')
        for text,factor in (('Zoom in',2),('Fit song',0),('Zoom out',.5)):
            ttk.Button(tools,text=text,command=lambda f=factor:self.set_zoom(f)).pack(side='right',padx=(6,0))
        self.canvas=tk.Canvas(self.frame,height=144,highlightthickness=1,takefocus=True)
        self.canvas.grid(row=2,column=0,sticky='ew')
        scroll=ttk.Scrollbar(self.frame,orient='horizontal',command=self.xview);scroll.grid(row=3,column=0,sticky='ew')
        self.canvas.configure(xscrollcommand=scroll.set)
        self.canvas.bind('<Configure>',lambda event:self.draw())
        self.canvas.bind('<ButtonPress-1>',self.press);self.canvas.bind('<B1-Motion>',self.motion);self.canvas.bind('<ButtonRelease-1>',self.release)
        self.canvas.bind('<Left>',lambda event:self.select_adjacent(-1));self.canvas.bind('<Right>',lambda event:self.select_adjacent(1))
        self.canvas.bind('<Return>',lambda event:self._key(panel.play_part))
        self.canvas.bind('<Delete>',lambda event:self._key(panel.remove))
        self.canvas.bind('<Control-z>',lambda event:self._key(panel.undo_song));self.canvas.bind('<Control-y>',lambda event:self._key(panel.redo_song))
        self.canvas.bind('<Shift-MouseWheel>',self.scroll)
        self.caption=tk.StringVar(panel.root,'Add a moment to your song, then choose the bit you love.')
        ttk.Label(self.frame,textvariable=self.caption,style='CardAccent.TLabel',wraplength=710).grid(row=4,column=0,sticky='w',pady=(8,3))
        self.source=tk.Canvas(self.frame,height=100,highlightthickness=1,takefocus=True)
        self.source.grid(row=5,column=0,sticky='ew');self.source.bind('<Configure>',lambda event:self.draw_source())
        self.source.bind('<ButtonPress-1>',self.trim_press);self.source.bind('<B1-Motion>',self.trim_motion);self.source.bind('<ButtonRelease-1>',self.trim_release)
        actions=ttk.Frame(self.frame,style='Card.TFrame');actions.grid(row=6,column=0,sticky='w',pady=6)
        self.part_buttons=[]
        for label,callback in (('Play this part',panel.play_part),('Repeat',self.repeat),('Split here',self.split)):
            button=ttk.Button(actions,text=label,command=callback);button.pack(side='left',padx=(0,6));self.part_buttons.append(button)
        ttk.Button(actions,text='Timing details',command=self.toggle_details).pack(side='left')
        self.details=ttk.Frame(self.frame,style='Card.TFrame');self.details.columnconfigure(1,weight=1)
        self.start=tk.StringVar(panel.root,'0:00.000');self.end=tk.StringVar(panel.root,'0:00.000')
        self.time_controls=[]
        self.repeats=tk.StringVar(panel.root,'1');self.bpm=tk.StringVar(panel.root,'96');self.snap=tk.StringVar(panel.root,'Off')
        timing=ttk.Frame(self.details,style='Card.TFrame');timing.grid(row=0,column=0,sticky='w')
        for label,var in (('Start',self.start),('End',self.end)):
            ttk.Label(timing,text=label,style='Card.TLabel').pack(side='left',padx=(0,6))
            entry=ttk.Entry(timing,textvariable=var,width=11);entry.pack(side='left',padx=(0,10));self.time_controls.append(entry)
        ttk.Label(timing,text='Play this many times',style='Card.TLabel').pack(side='left',padx=(0,6))
        times=ttk.Spinbox(timing,from_=1,to=16,textvariable=self.repeats,width=4);times.pack(side='left');self.time_controls.append(times)
        apply=ttk.Button(timing,text='Use this bit',command=self.apply_times);apply.pack(side='left',padx=8);self.time_controls.append(apply)
        grid=ttk.Frame(self.details,style='Card.TFrame');grid.grid(row=1,column=0,sticky='w',pady=5)
        snap=ttk.Checkbutton(grid,text='Snap trims to the beat',variable=self.snap,onvalue='On',offvalue='Off',command=self.apply_grid);snap.pack(side='left')
        ttk.Label(grid,text='Tempo (BPM)',style='Card.TLabel').pack(side='left',padx=(12,6))
        tempo=ttk.Spinbox(grid,from_=60,to=160,textvariable=self.bpm,width=5,command=self.apply_grid);tempo.pack(side='left');tempo.bind('<Return>',lambda event:self._key(self.apply_grid))
        self.grid_controls=(snap,tempo)
        ttk.Label(self.details,text='Beat markers help place cuts; they do not change the speed of a recording.',style='Hint.TLabel',wraplength=710).grid(row=2,column=0,sticky='w')
        self.set_theme(self.colors)

    def _key(self,callback):callback();return 'break'

    def scroll(self,event):
        self.xview('scroll',-int(event.delta/120),'units');return 'break'

    def xview(self,*args):
        self.canvas.xview(*args);self.draw()

    def set_theme(self,colors):
        self.colors=colors
        for canvas in (self.canvas,self.source):canvas.configure(bg=colors['inset'],highlightbackground=colors['border'])
        self.draw()

    def set_zoom(self,factor):
        self.zoom=1. if factor==0 else max(1.,min(64.,self.zoom*factor))
        self.draw()
        if factor==0:self.xview('moveto',0)

    def update(self,selected=None):
        if selected is not None:self.selected=selected
        if not 0<=self.selected<len(self.panel.sketch.clips):self.selected=-1
        clip=self.part()
        if clip is not None:
            row=self.panel.rows.get(clip.identifier)
            self.start.set(time_text(clip.start));self.end.set(time_text(clip.end if clip.end is not None else row.frames if row else 0));self.repeats.set(str(clip.repeats))
            self._displayed_times=(self.start.get(),self.end.get())
        self.bpm.set(f'{self.panel.sketch.bpm:g}');self.snap.set('On' if self.panel.sketch.snap else 'Off')
        self.draw()

    def part(self):
        return self.panel.sketch.clips[self.selected] if 0<=self.selected<len(self.panel.sketch.clips) else None

    def state(self,enabled):
        self.enabled=enabled;valid=enabled and self.part() is not None
        for b in self.part_buttons:b.state(['!disabled'] if valid else ['disabled'])
        for b in self.time_controls:b.state(['!disabled'] if valid else ['disabled'])
        for b in self.grid_controls:b.state(['!disabled'] if enabled else ['disabled'])
        self.undo.state(['!disabled'] if enabled and self.panel._undo_song else ['disabled'])
        self.redo.state(['!disabled'] if enabled and self.panel._redo_song else ['disabled'])

    def _width(self,canvas):
        value=canvas.winfo_width()
        return max(100,value) if type(value) is int else 700

    def _wave(self,canvas,identifier,start,end,x1,x2,y,height):
        entry=self.waveforms.get(identifier)
        if not entry:return
        frames,peaks=entry
        a=max(0,int(start/frames*len(peaks)));b=min(len(peaks),max(a+1,math.ceil(end/frames*len(peaks))))
        old=self._wave_levels.get(identifier)
        if old is None or old[0] is not peaks:
            old=(peaks,max(.01,max(max(abs(low),abs(high)) for low,high in peaks)))
            self._wave_levels[identifier]=old
        maximum=old[1]
        stride=max(1,math.ceil((b-a)/max(1,abs(x2-x1))))
        for index in range(a,b,stride):
            group=peaks[index:min(b,index+stride)];low=min(p[0] for p in group);high=max(p[1] for p in group)
            x=x1+(index-a+.5*stride)/max(1,b-a)*(x2-x1)
            canvas.create_line(x,y-high/maximum*height,x,y-low/maximum*height,fill=self.colors['accent'])

    def draw(self):
        canvas=self.canvas;c=self.colors;canvas.delete('all')
        layout=song_layout(self.panel.sketch,self.panel.rows);self.layout=layout
        total=layout[-1][1] if layout else 0;self.total=total
        viewport=self._width(canvas);width=max(viewport,viewport*self.zoom)
        self.pixels=(width-32)/max(SR,total);self.width=width
        canvas.configure(scrollregion=(0,0,width,144))
        # Cap ruler density for long songs/high zoom, drawing only the visible span.
        first=canvas.canvasx(0);first=first if isinstance(first,(int,float)) else 0
        last=first+viewport
        spacing=next((step for step in (1,2,5,10,15,30,60,120,300,600) if step*SR*self.pixels>=65),600)
        first_second=max(0,int((first-16)/self.pixels/SR//spacing)*spacing)
        for second in range(first_second,min(601,int((last-16)/self.pixels/SR)+spacing+1),spacing):
            x=16+second*SR*self.pixels
            canvas.create_line(x,23,x,130,fill=c['border']);canvas.create_text(x,12,text=f'{second//60}:{second%60:02d}',fill=c['muted'],anchor='w')
        self.boxes=[]
        for index,(clip,(start,end)) in enumerate(zip(self.panel.sketch.clips,layout)):
            x1,x2=16+start*self.pixels,16+end*self.pixels;self.boxes.append((x1,max(x1+3,x2)))
            if x2<first or x1>last:continue
            row=self.panel.rows.get(clip.identifier);selected=index==self.selected
            canvas.create_rectangle(x1,33,max(x1+3,x2),121,fill=c['panel'],outline=c['accent'] if selected else c['border'],width=3 if selected else 1)
            if row and end>start:
                try:
                    a,b=clip.bounds(row.frames);each=(x2-x1)/clip.repeats
                    for repeat in range(clip.repeats):
                        left=x1+repeat*each;right=left+each
                        if right>=first and left<=last:self._wave(canvas,clip.identifier,a,b,left+2,right-2,86,23)
                        if repeat:canvas.create_line(left,55,left,120,fill=c['muted'],dash=(3,3))
                except ValueError:pass
            label=(row.name if row else 'Missing moment')+(f'  ×{clip.repeats}' if clip.repeats>1 else '')
            available=max(0,int((x2-x1-12)/8))
            if available>2:canvas.create_text(x1+6,45,text=label[:available],fill=c['text'],anchor='w')
        if not layout:canvas.create_text(viewport/2,76,text='Choose a moment above and press Add to song.',fill=c['muted'])
        self.playhead(self.cursor);self.draw_source()

    def playhead(self,frame):
        self.cursor=max(0,int(frame));self.canvas.delete('playhead')
        x=16+self.cursor*getattr(self,'pixels',1/SR)
        self.canvas.create_line(x,24,x,132,fill=self.colors['text'],width=2,tags='playhead')

    def _frame(self,x):return max(0,min(self.total,round((x-16)/self.pixels)))

    def press(self,event):
        if not self.enabled:return
        self.canvas.focus_set();x=self.canvas.canvasx(event.x)
        self.playhead(self._frame(x))
        if event.y<28:return
        index=next((i for i,(a,b) in enumerate(self.boxes) if a<=x<=b),None)
        if index is not None:self.panel.select_part(index);self._drag=(index,x,False)

    def motion(self,event):
        if not self._drag:return
        index,start,moved=self._drag;x=self.canvas.canvasx(event.x)
        self._drag=(index,start,moved or abs(x-start)>6)
        if self._drag[2]:
            self.canvas.delete('drop');self.canvas.create_line(x,28,x,132,fill=self.colors['accent'],width=4,tags='drop')

    def release(self,event):
        drag,self._drag=self._drag,None;self.canvas.delete('drop')
        if drag and drag[2] and self.enabled:
            x=self.canvas.canvasx(event.x);index=drag[0]
            target=sum(x>(a+b)/2 for i,(a,b) in enumerate(self.boxes) if i!=index)
            self.panel.reorder_part(index,target)

    def select_adjacent(self,direction):
        if self.enabled and self.panel.sketch.clips:
            self.panel.select_part(max(0,min(len(self.panel.sketch.clips)-1,self.selected+direction)))
        return 'break'

    def draw_source(self):
        canvas=self.source;c=self.colors;canvas.delete('all');clip=self.part();self.handles=None
        if clip is None:
            self.caption.set('Add a moment to your song, then choose the bit you love.');return
        row=self.panel.rows.get(clip.identifier)
        if not row:self.caption.set('This moment is missing. Restore its Keep folder to hear or trim it.');return
        if self._trim:clip=self._trim[2]
        try:start,end=clip.bounds(row.frames)
        except ValueError:self.caption.set('This part needs a restored recording or a new trim.');return
        width=self._width(canvas);self.source_width=width;self.source_frames=row.frames
        x1=16+start/row.frames*(width-32);x2=16+end/row.frames*(width-32)
        canvas.create_rectangle(x1,20,x2,92,fill=c['panel'],outline='')
        if self.panel.sketch.snap:
            beat=60*SR/self.panel.sketch.bpm
            for number in range(1,math.ceil(row.frames/beat)):
                x=16+number*beat/row.frames*(width-32)
                canvas.create_line(x,20,x,92,fill=c['border'],dash=(2,3))
        self._wave(canvas,clip.identifier,0,row.frames,16,width-16,58,28)
        for x,label in ((x1,'START'),(x2,'END')):
            canvas.create_line(x,18,x,94,fill=c['text'],width=3);canvas.create_rectangle(x-5,36,x+5,78,fill=c['accent'],outline=c['accent'])
            canvas.create_text(max(30,min(width-30,x)),10,text=label,fill=c['text'])
        self.handles=(x1,x2)
        self.caption.set(f'{row.name} · {time_text(start)} to {time_text(end)} · plays {clip.repeats} '+('time' if clip.repeats==1 else 'times')+'\nTrim this part: drag START or END. Original recording stays safe.')

    def trim_press(self,event):
        if not self.enabled or self.part() is None or not self.handles:return
        left,right=self.handles
        handle='start' if abs(event.x-left)<=10 else 'end' if abs(event.x-right)<=10 else None
        if handle:self._trim=(self.selected,handle,self.part());self.panel.stop_song_replay()
        else:
            frame=round((event.x-16)/(self.source_width-32)*self.source_frames);clip=self.part()
            start,end=clip.bounds(self.source_frames)
            self.playhead(self.layout[self.selected][0]+max(0,min(end-start,frame-start)))

    def trim_motion(self,event):
        if not self._trim:return
        index,handle,clip=self._trim;start,end=clip.bounds(self.source_frames)
        frame=round((event.x-16)/(self.source_width-32)*self.source_frames)
        if self.panel.sketch.snap:
            beat=SR*60/self.panel.sketch.bpm
            origin=start if handle=='end' else 0
            frame=origin+round((frame-origin)/beat)*round(beat)
        if handle=='start':clip=replace(clip,start=max(0,min(end-1,frame)))
        else:clip=replace(clip,end=max(start+1,min(self.source_frames,frame)))
        self._trim=(index,handle,clip);self.draw_source()

    def trim_release(self,event):
        if not self._trim:return
        self.trim_motion(event);index,handle,clip=self._trim;self._trim=None
        self.panel.change_part(index,clip)

    def repeat(self):
        clip=self.part()
        if clip:
            if clip.repeats==16:self.panel.status.set('This part already plays 16 times.');return
            self.panel.change_part(self.selected,replace(clip,repeats=clip.repeats+1))

    def split(self):
        clip=self.part();row=self.panel.rows.get(clip.identifier) if clip else None
        if row:
            try:
                pieces=split_part(clip,self.cursor-self.layout[self.selected][0],row.frames)
                clips=self.panel.sketch.clips[:self.selected]+pieces+self.panel.sketch.clips[self.selected+1:]
                self.panel.save_timeline(self.panel.sketch.with_clips(clips))
            except ValueError as error:self.panel.status.set(str(error))

    def toggle_details(self):
        if self.details.winfo_manager():self.details.grid_remove()
        else:self.details.grid(row=7,column=0,sticky='ew',pady=5)

    def apply_times(self):
        clip=self.part()
        if clip:
            try:
                original=getattr(self,'_displayed_times',(None,None))
                # Display rounding must not move a cut when only Repeat changed.
                start=clip.start if self.start.get()==original[0] else time_frames(self.start.get())
                end=clip.end if self.end.get()==original[1] else time_frames(self.end.get())
                self.panel.change_part(self.selected,replace(clip,start=start,end=end,repeats=int(self.repeats.get())))
            except ValueError as error:self.panel.status.set(str(error))

    def apply_grid(self):
        try:self.panel.save_timeline(replace(self.panel.sketch,bpm=float(self.bpm.get()),snap=self.snap.get()=='On'))
        except ValueError as error:self.panel.status.set(str(error))
