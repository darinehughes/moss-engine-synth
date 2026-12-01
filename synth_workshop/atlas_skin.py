"""Pantheon atlas ornament. Static drawing only; never touches audio or transport."""
import tkinter as tk
from .paths import app_root


class AtlasBanner:
    def __init__(self,parent):
        self.canvas=tk.Canvas(parent,height=182,highlightthickness=0,bg='#071525')
        self.canvas.grid(row=0,column=0,sticky='ew',pady=(0,10))
        self._size=None;self._image=None;self.source=None;self.contrast=False
        try:
            from PIL import Image
            with Image.open(app_root()/'art/hearth-to-depths.png') as image:self.source=image.copy()
        except (OSError,ImportError):pass
        self.canvas.bind('<Configure>',self.draw)
        self.draw()

    def draw(self,event=None):
        from PIL import ImageTk,Image
        c=self.canvas;w=c.winfo_width();w=w if type(w) is int and w>1 else 920
        c.delete('all');c.configure(bg='#000000' if self.contrast else '#071525')
        if self.source is not None and not self.contrast:
            # Preserve the entire illustration and its proportions. Quiet left
            # margin becomes the engraved nameplate, never text over busy art.
            width=min(w,round(182*self.source.width/self.source.height))
            if self._size!=width:
                picture=self.source.resize((width,182),Image.Resampling.LANCZOS)
                self._image=ImageTk.PhotoImage(picture,master=c);self._size=width
            c.create_image(w,0,image=self._image,anchor='ne')
        gold='#ffe66d' if self.contrast else '#d9b777'
        c.create_rectangle(1,1,w-2,180,outline=gold,width=1)
        for x,sign in ((10,1),(w-11,-1)):
            for y,sy in ((10,1),(171,-1)):
                c.create_line(x,y,x+sign*35,y,fill=gold)
                c.create_line(x,y,x,y+sy*25,fill=gold)
                c.create_polygon(x,y-4,x+4,y,x,y+4,x-4,y,fill=gold,outline='')
        for y,text,font in ((31,'P A N T H E O N  /  H U G H E S  V I R T U A L',('Segoe UI',8)),
                            (78,'M E S I',('Georgia',38,'bold')),
                            (123,'Moss Engine Synthetic Instrument',('Georgia',12)),
                            (150,'A little world of sound.  Powered by MOSS.',('Segoe UI',10))):
            c.create_text(31,y+1,text=text,anchor='w',fill='#01070d',font=font)
            c.create_text(30,y,text=text,anchor='w',fill=gold if y<100 else '#eee4d0',font=font)

    def set_theme(self,colors):
        self.contrast=colors['bg']=='#000000';self.draw()


def nameplate(canvas,title,subtitle,finish,accent):
    """Embossed enamel plate, etched type and captive screw heads."""
    from tkinter import font
    width=canvas.winfo_width();width=width if type(width) is int and width>1 else 350
    canvas.delete('all')
    canvas.create_rectangle(3,5,width-2,64,fill='#070d13',outline='')
    canvas.create_rectangle(1,1,width-5,60,fill=finish,outline=accent)
    canvas.create_line(3,2,width-7,2,fill='#eee3c4',width=2)
    canvas.create_line(2,3,2,58,fill='#b5a78c')
    canvas.create_line(5,59,width-5,59,width-5,5,fill='#080f16',width=3)
    size=21
    try:
        while size>12 and font.Font(family='Georgia',size=size,weight='bold').measure(title)>width-42:size-=1
    except (tk.TclError,RuntimeError):pass
    canvas.create_text(width/2+1,24,text=title,fill='#02070b',font=('Georgia',size,'bold'))
    canvas.create_text(width/2,22,text=title,fill=accent,font=('Georgia',size,'bold'))
    canvas.create_text(width/2,47,text=subtitle,fill='#eee4cf',font=('Segoe UI',8))
    for x in (12,width-16):
        for y in (10,51):
            canvas.create_oval(x-4,y-3,x+4,y+5,fill='#050b10',outline='')
            canvas.create_oval(x-4,y-4,x+4,y+4,fill='#a3a5a2',outline='#d5cbb4')
            canvas.create_line(x-2,y+2,x+2,y-2,fill='#27343c',width=2)
