"""Editable step piano roll. Canvas input only; never auditions or opens devices."""
import tkinter as tk
from .sequencer import SequencePattern

NAMES=('C','C#','D','D#','E','F','F#','G','G#','A','A#','B')
DEFAULT_COLORS=dict(panel='#20372b',inset='#0e1914',hover='#364e35',border='#455e43',
                    accent='#c2d98c',text='#f2eedc',muted='#b7c7b3')


def note_label(note):
    return f'{NAMES[note%12]}{note//12-1}'


class PianoRoll:
    LEFT=52
    TOP=25
    GRID=264
    ROWS=25
    VTOP=302
    VHEIGHT=48

    def __init__(self,parent,on_edit,on_select,on_begin,on_end,on_undo,on_redo,on_view):
        self.on_edit,self.on_select=on_edit,on_select
        self.on_begin,self.on_end=on_begin,on_end
        self.on_undo,self.on_redo,self.on_view=on_undo,on_redo,on_view
        self.pattern=SequencePattern();self.selected=0;self.base=48;self.playing=-1
        self.colors=dict(DEFAULT_COLORS);self._drag=None
        self.canvas=tk.Canvas(parent,height=362,width=760,highlightthickness=1,takefocus=True)
        self.canvas.bind('<Configure>',lambda event:self.draw())
        self.canvas.bind('<ButtonPress-1>',self.press)
        self.canvas.bind('<B1-Motion>',self.drag)
        self.canvas.bind('<ButtonRelease-1>',self.release)
        self.canvas.bind('<ButtonPress-3>',lambda event:self.press(event,erase=True))
        self.canvas.bind('<B3-Motion>',self.drag)
        self.canvas.bind('<ButtonRelease-3>',self.release)
        self.canvas.bind('<MouseWheel>',self.wheel)
        self.canvas.bind('<Delete>',lambda event:self.key('delete'))
        self.canvas.bind('<BackSpace>',lambda event:self.key('delete'))
        for name in ('Left','Right','Up','Down'):
            self.canvas.bind('<'+name+'>',lambda event,key=name:self.key(key))
        self.canvas.bind('<Control-z>',lambda event:self._history(self.on_undo))
        self.canvas.bind('<Control-y>',lambda event:self._history(self.on_redo))
        self.canvas.bind('<FocusOut>',self.release)
        self.draw()

    def _history(self,callback):
        self.release();callback();return 'break'

    def geometry(self):
        width=self.canvas.winfo_width()
        width=max(580,width if type(width) is int else 760)
        return width,(width-self.LEFT-8)/len(self.pattern.steps),self.GRID/self.ROWS

    def hit(self,x,y):
        width,column,row=self.geometry()
        if not self.LEFT<=x<width-8:return None
        step=int((x-self.LEFT)/column)
        if self.TOP<=y<self.TOP+self.GRID:
            return ('note',step,self.base+self.ROWS-1-int((y-self.TOP)/row))
        if self.VTOP<=y<=self.VTOP+self.VHEIGHT:
            return ('velocity',step,max(1,min(127,round((self.VTOP+self.VHEIGHT-y)/self.VHEIGHT*127))))
        return None

    def press(self,event,erase=False):
        self.release()
        hit=self.hit(event.x,event.y)
        if hit is None:return
        self.canvas.focus_set()
        kind,step,value=hit
        self.on_begin();self.on_select(step)
        if erase:
            self._drag=('erase',step)
            if kind=='note' and self.pattern.steps[step].note==value:self.on_edit('erase',step,None)
        elif kind=='velocity':
            self._drag=('velocity',step);self.on_edit('velocity',step,value)
        else:
            self._drag=('note',step)
            if self.pattern.steps[step].note!=value:self.on_edit('note',step,value)
        return 'break'

    def drag(self,event):
        if self._drag is None:return
        hit=self.hit(event.x,event.y)
        if hit is None:return
        kind,step,value=hit;mode,source=self._drag
        if mode=='erase' and kind=='note':
            if self.pattern.steps[step].note==value:self.on_edit('erase',step,None)
        elif mode==kind:
            self.on_edit(kind,step,value,source if mode=='note' else None)
            self.on_select(step);self._drag=(mode,step)
        return 'break'

    def release(self,event=None):
        if self._drag is not None:
            self._drag=None;self.on_end()
        return 'break'

    def key(self,key):
        self.release()
        if key in ('Left','Right'):
            self.on_select(max(0,min(len(self.pattern.steps)-1,self.selected+(-1 if key=='Left' else 1))))
        else:
            self.on_begin()
            if key=='delete':self.on_edit('erase',self.selected,None)
            elif self.pattern.steps[self.selected].note is not None:
                note=max(36,min(96,self.pattern.steps[self.selected].note+(1 if key=='Up' else -1)))
                self.on_edit('note',self.selected,note)
                if not self.base<=note<self.base+self.ROWS:self.shift(12 if key=='Up' else -12)
            self.on_end()
        return 'break'

    def wheel(self,event):
        if event.delta:self.shift(1 if event.delta>0 else -1)
        return 'break'

    def shift(self,semitones):
        self.base=max(36,min(96-self.ROWS+1,self.base+semitones))
        self.draw();self.on_view(note_label(self.base)+' - '+note_label(self.base+self.ROWS-1))

    def fit(self):
        notes=[step.note for step in self.pattern.steps if step.note is not None]
        if notes:self.base=max(36,min(72,round((min(notes)+max(notes))/2)-12))
        self.shift(0)

    def set_theme(self,colors):
        self.colors=dict(colors);self.draw()

    def set_pattern(self,pattern):
        self.pattern=pattern;self.selected=min(self.selected,len(pattern.steps)-1);self.draw()

    def set_selected(self,step):
        self.selected=step;self.draw()

    def set_playhead(self,step):
        self.playing=step;self._playhead()

    def _playhead(self):
        c=self.canvas;c.delete('playhead')
        if not 0<=self.playing<len(self.pattern.steps):return
        _,cw,_=self.geometry();x=self.LEFT+self.playing*cw
        c.create_rectangle(x+1,self.TOP,x+cw-1,self.VTOP+self.VHEIGHT,
                           outline=self.colors['accent'],width=2,tags=('playhead',))
        c.create_line(x,self.TOP,x,self.TOP+self.GRID,fill=self.colors['text'],width=2,tags=('playhead',))

    def draw(self):
        c=self.canvas;p=self.colors
        c.configure(bg=p['inset'],highlightbackground=p['border'],highlightcolor=p['accent'])
        c.delete('all');width,cw,rh=self.geometry()
        for row in range(self.ROWS):
            note=self.base+self.ROWS-1-row;y=self.TOP+row*rh
            black=note%12 in (1,3,6,8,10)
            c.create_rectangle(0,y,width-8,y+rh,fill=p['inset'] if black else p['panel'],outline='')
            c.create_rectangle(0,y,self.LEFT-2,y+rh,fill=p['inset'] if black else p['hover'],outline=p['border'])
            c.create_text(self.LEFT-6,y+rh/2,text=note_label(note),anchor='e',fill=p['muted'],font=('Segoe UI',7))
            c.create_line(self.LEFT,y,width-8,y,fill=p['border'] if note%12==0 else p['panel'])
        for step in range(len(self.pattern.steps)+1):
            x=self.LEFT+step*cw
            c.create_line(x,self.TOP,x,self.VTOP+self.VHEIGHT,fill=p['panel'],width=1)
            if step<len(self.pattern.steps):
                c.create_text(x+cw/2,12,text=str(step+1),fill=p['accent'] if step==self.selected else p['muted'],font=('Segoe UI',9,'bold' if step==self.selected else 'normal'))
        for position,is_bar,_ in self.pattern.grid_lines():
            x=self.LEFT+position*cw
            c.create_line(x,self.TOP,x,self.VTOP+self.VHEIGHT,fill=p['muted'] if is_bar else p['border'],width=2 if is_bar else 1,tags=('barline' if is_bar else 'beatline',))
        c.create_text(3,self.VTOP+22,text='VEL',anchor='w',fill=p['muted'],font=('Segoe UI',8))
        for i,step in enumerate(self.pattern.steps):
            x=self.LEFT+i*cw+3
            if step.note is not None:
                y=self.TOP+(self.base+self.ROWS-1-step.note)*rh
                if self.base<=step.note<self.base+self.ROWS:
                    c.create_rectangle(x,y+1,x+max(5,(cw-5)*self.pattern.gate),y+rh-1,
                        fill=p['accent'],outline=p['text'] if i==self.selected else p['border'],width=2 if i==self.selected else 1,tags=('note',f'step:{i}'))
                else:
                    edge=self.TOP+3 if step.note>self.base+self.ROWS-1 else self.TOP+self.GRID-3
                    c.create_text(x+cw/2,edge,text='^' if step.note>self.base else 'v',fill=p['accent'],tags=('offscreen',))
            bar=self.VHEIGHT*step.velocity/127
            c.create_rectangle(x,self.VTOP+self.VHEIGHT-bar,x+cw-6,self.VTOP+self.VHEIGHT,
                fill=p['accent'] if step.note is not None else p['hover'],outline=p['text'] if i==self.selected else '',tags=('velocity',))
        self._playhead()
