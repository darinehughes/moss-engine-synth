"""Static illustrated enamel surfaces. UI-thread only; no audio or state changes."""
from functools import lru_cache
import tkinter as tk
from tkinter import font
from .paths import app_root

FILES = ('moss-fuzz', 'brams-breakfast', 'anglers-delay', 'drowned-horizon',
         'pressure-cooker', 'spanish-moss', 'night-lens-radio', 'moss-cathedral',
         'anglers-lanterns', 'great-bloodclatt', 'seven-crumbs', 'free-willies')


@lru_cache(maxsize=16)
def source(index, art_name=None):
    from PIL import Image
    try:
        with Image.open(app_root()/'art/pedals'/((art_name or FILES[index])+'.png')) as image:
            result = image.convert('RGB')
            result.thumbnail((512,768),Image.Resampling.LANCZOS)
            return result
    except (OSError, ImportError):
        return None  # A missing decorative file must not disable the instrument.


class PedalArt:
    """One fitted surface shared by its controls, art window, and nameplate.

    Keep at most one fitted bitmap and one PhotoImage per canvas. Turning a knob
    reuses the cached image; it never reads files or resizes artwork. High contrast
    intentionally omits the illustration. The originals stay untouched on disk.
    """
    def __init__(self,index,finish,accent,total=312,*,art_name=None):
        self.index,self.finish,self.accent,self.total=index,finish,accent,total
        self.art_name=art_name
        self.contrast=False
        self._fit_key=self._fit=None
        self._panels=[]

    def paint(self,canvas,y,height,*,columns=1,column=0,shade=1.):
        from PIL import Image,ImageOps,ImageTk,ImageEnhance
        canvas.delete('pedal-art')
        if self.contrast:return
        w=canvas.winfo_width()
        if type(w) is not int or w<2:return
        picture=source(self.index,self.art_name)
        if picture is None:return
        width=w*columns
        key=(width,y,height,column,shade)
        if getattr(canvas,'_pedal_art_key',None)!=key:
            fit_key=(width,self.total)
            if fit_key!=self._fit_key:
                # The full-width compressor gets a centered illustration, not
                # a huge zoom into the pot. Knobs retain quiet space either side.
                art_width=round(self.total*1.8) if width>self.total*2.2 else width
                # Keep the conductor's face below the pair of live knobs.
                center=(.5,.3) if self.art_name=='moss-and-muse' else (.5,.5)
                fitted=ImageOps.fit(picture,(art_width,self.total),Image.Resampling.LANCZOS,centering=center)
                self._fit=Image.new('RGB',(width,self.total),self.finish)
                self._fit.paste(fitted,((width-art_width)//2,0))
                self._fit_key=fit_key
            band=self._fit.crop((column*w,y,(column+1)*w,y+height))
            if shade!=1.:band=ImageEnhance.Brightness(band).enhance(shade)
            try:canvas._pedal_art_photo=ImageTk.PhotoImage(band,master=canvas)
            except (tk.TclError,RuntimeError):return
            canvas._pedal_art_key=key
        canvas.create_image(0,0,anchor='nw',image=canvas._pedal_art_photo,tags='pedal-art')
        canvas.tag_lower('pedal-art')

    def panel(self,parent,y,height,*,title=None,subtitle='',width=220):
        canvas=tk.Canvas(parent,width=width,height=height,bg=self.finish,highlightthickness=0)
        def draw(event=None):
            canvas.delete('all')
            canvas.configure(bg='#000000' if self.contrast else self.finish)
            self.paint(canvas,y,height,shade=.42 if title else 1.)
            w=canvas.winfo_width()
            if type(w) is not int or w<2:return
            accent='#ffe66d' if self.contrast else self.accent
            if title:
                size=18
                try:
                    while size>11 and font.Font(family='Georgia',size=size,weight='bold').measure(title)>w-22:size-=1
                except (tk.TclError,RuntimeError):pass
                canvas.create_text(w/2+1,17,text=title,fill='#010508',font=('Georgia',size,'bold'))
                canvas.create_text(w/2,16,text=title,fill=accent,font=('Georgia',size,'bold'),tags='pedal-title')
                canvas.create_text(w/2,height-10,text=subtitle,fill='#fff3d9',font=('Segoe UI',8),tags='pedal-type')
            elif self.contrast:
                canvas.create_text(w/2,height/2,text='PANTHEON PEDALWORKS',fill=accent,font=('Segoe UI',9))
        canvas.bind('<Configure>',draw)
        self._panels.append(draw)
        draw()
        return canvas

    def set_contrast(self,value):
        self.contrast=bool(value)
        for draw in self._panels:draw()


def titles(index,title,subtitle):
    return ('Pressure Cooker', "MAMAJULOOSA'S / COMPRESSOR") if index==4 else (title,subtitle.split(' / ')[0])
