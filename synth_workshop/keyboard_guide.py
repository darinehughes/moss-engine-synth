"""A visual guide to the sound's declared harmony; never remaps played notes."""
from .duet import SCALES,KEYS


def scale_notes(settings):
    return frozenset((settings.key+interval)%12 for interval in SCALES[settings.scale])


def legend(settings,locked=False):
    if locked:
        return f'{KEYS[settings.key]} {settings.scale.lower()}  |  Safe keys ON: bright keys play; gray keys rest  |  Diamond = home; cyan = MIDI'
    return f'{KEYS[settings.key]} {settings.scale.lower()}  |  Bright = in key; gray = outside; diamond = home  |  Gold = selected; cyan = MIDI'


def draw_keys(canvas,base,selected,active,settings,note_name,locked=False):
    canvas.delete('all')
    width=max(canvas.winfo_width(),400);height=max(canvas.winfo_height(),48);unit=width/8
    allowed=scale_notes(settings)
    def key(note,left,right,bottom,black):
        fit=note%12 in allowed;home=note%12==settings.key
        received=note in active and (fit or not locked)
        played=(note==selected or received) and (fit or not locked)
        fill='#65e4df' if received else '#efc875' if played else ('#48644f' if fit else '#393e3c') if black else ('#d4e5bf' if fit else '#929895')
        ink=('#263328' if played or not black else '#f3f1df') if fit or played else ('#b9bfbc' if black else '#39413c')
        tags=(f'note:{note}', 'in-scale' if fit else 'outside-scale')+ (('tonic',) if home else ())
        if received:tags+=('midi-active',)
        canvas.create_rectangle(left,0,right,bottom,fill=fill,outline='#ffffff' if received else '#708277' if black else '#9dafa0',width=2 if received else 1,tags=tags)
        center=(left+right)/2
        canvas.create_text(center,bottom-11,text=note_name(note),fill=ink,font=('Segoe UI',7 if black else 9),tags=tags)
        if fit:
            x=center-23;y=bottom-11
            if home:canvas.create_polygon(x,y-4,x+4,y,x,y+4,x-4,y,fill=ink,outline=ink,tags=tags)
            else:canvas.create_oval(x-2,y-2,x+2,y+2,fill=ink,outline=ink,tags=tags)
    for index,semitone in enumerate((0,2,4,5,7,9,11,12)):
        key(base+semitone,index*unit+1,(index+1)*unit-1,height-2,False)
    for boundary,semitone in ((1,1),(2,3),(4,6),(5,8),(6,10)):
        key(base+semitone,(boundary-.30)*unit,(boundary+.30)*unit,height*.6,True)
