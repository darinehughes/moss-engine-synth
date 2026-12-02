"""Four original percussion families, prepared in memory before playing."""
from functools import lru_cache
import numpy as np
from .engine import SR

VOICES={
    "Bram's Hand Drums": (
        ("Bram's Palm",'Low hand drum',64),('PitGoat Slap','Skin slap',62),
        ('Hearth Fingers','Finger clap',39),('Pip Seeds','Seed shake',70),
        ('Moss Weave','Basket swish',69),('Voyager Thumb','High hand drum',60),('Hearth Claves','Wood pair',75)),
    'Moss Brushwork': (
        ('Moss Footfall','Soft kick',36),('Hearth Rim','Rim tap',37),
        ('Pip Whisk','Brush tap',39),('Moss Dust','Dust hat',42),
        ('Voyager Silk','Brush sweep',46),("Bram's Cushion",'Muted tom',45),('Fallen Leaf','Paper click',75)),
    'Unlit Crown Ritual': (
        ('Unlit Heart','Deep frame',36),('Crown Timber','Wood thud',76),
        ('Cay Stones','Stone pair',75),('Angler Seeds','Seed chain',69),
        ('Drowned Rain','Rain rattle',54),('PitGoat Earth','Low skin',64),('Fallen Crown','Dark gong',56)),
    'Night Lens Circuit': (
        ('Lens Pulse','Round kick',36),('Broken Spark','Electric snare',38),
        ('Pip Voltage','Zap clap',39),('Lens Tick','Digital tick',42),
        ('Voyager Static','Air burst',46),('Unlit Signal','Falling tom',45),('Fallen Pixel','Short bleep',53)),
}


@lru_cache(maxsize=4)
def samples(kit):
    family=tuple(VOICES).index(kit);result=[]
    lengths=((.4,.22,.19,.14,.38,.32,.13),(.4,.15,.22,.12,.65,.4,.11),
             (.85,.28,.24,.22,.7,.65,1.2),(.55,.25,.18,.09,.42,.4,.20))[family]
    for lane,duration in enumerate(lengths):
        variants=[]
        for variant in range(4):
            rng=np.random.default_rng(43000+family*1000+lane*20+variant)
            t=np.arange(round(SR*duration))/SR;noise=rng.normal(0,1,len(t));pitch=rng.uniform(.97,1.03)
            smooth=np.convolve(noise,np.full(9,1/9),mode='same')
            bright=np.r_[0,np.diff(noise)]*.4
            if family==0:
                if lane in (0,1,5):
                    hz=(115,230,0,0,0,285,0)[lane]*pitch
                    x=sum(a*np.sin(2*np.pi*hz*r*t)*np.exp(-t/d) for r,a,d in ((1,1,.075),(1.59,.44,.026),(2.14,.2,.012)))
                    x+=smooth*(.45 if lane==1 else .12)*np.exp(-t/.009)
                elif lane==6:x=(np.sin(2*np.pi*870*pitch*t)+.4*np.sin(2*np.pi*1410*pitch*t))*np.exp(-t/.006)
                else:
                    envelope=np.zeros_like(t)
                    for onset in np.sort(rng.uniform(.001,duration*.7,6 if lane==2 else 18)):
                        envelope+=(t>=onset)*np.exp(-np.maximum(t-onset,0)/.003)
                    x=smooth*envelope
            elif family==1:
                if lane in (0,5):
                    hz=(58 if lane==0 else 125)*pitch
                    x=np.sin(2*np.pi*(hz*t+1.2*(1-np.exp(-t/.012))))*np.exp(-t/.11)+.08*smooth*np.exp(-t/.015)
                elif lane in (1,6):
                    x=(np.sin(2*np.pi*590*pitch*t)+.3*np.sin(2*np.pi*1270*pitch*t))*np.exp(-t/.008)+.18*smooth*np.exp(-t/.004)
                elif lane==4:x=smooth*np.sin(np.pi*t/duration)**.7*(.7+.3*np.sin(2*np.pi*9*t))
                else:x=smooth*np.exp(-t/(.045 if lane==2 else .025))*(1+.22*np.sin(2*np.pi*65*t))
            elif family==2:
                if lane in (0,5,6):
                    hz=(57 if lane==0 else 88 if lane==5 else 154)*pitch
                    decay=.28 if lane!=6 else .38
                    x=sum(a*np.sin(2*np.pi*hz*r*t)*np.exp(-t/(decay/(1+j))) for j,(r,a) in enumerate(((1,1),(1.43,.36),(2.17,.22))))
                    x+=.08*smooth*np.exp(-t/.018)
                elif lane in (1,2):
                    x=np.zeros_like(t)
                    for onset in (0,rng.uniform(.012,.028)):
                        age=np.maximum(t-onset,0)
                        x+=(t>=onset)*(np.sin(2*np.pi*740*pitch*age)+.4*np.sin(2*np.pi*1110*age))*np.exp(-age/.009)
                else:
                    x=np.zeros_like(t)
                    for onset in np.sort(rng.uniform(.001,duration*.8,13 if lane==3 else 32)):
                        x+=(t>=onset)*smooth*np.exp(-np.maximum(t-onset,0)/.005)*rng.uniform(.3,1)
            else:
                if lane in (0,5):
                    hz=(48 if lane==0 else 95)*pitch
                    x=np.sin(2*np.pi*(hz*t+2.8*(1-np.exp(-t/.022))))*np.exp(-t/.13)+.04*bright*np.exp(-t/.002)
                elif lane==1:x=.7*bright*np.exp(-t/.045)+.35*np.sin(2*np.pi*190*pitch*t)*np.exp(-t/.035)
                elif lane==2:x=np.sin(2*np.pi*(350*t+12*(1-np.exp(-t/.012)))*pitch)*np.exp(-t/.027)+.25*bright*np.exp(-t/.022)
                elif lane in (3,4):x=bright*np.exp(-t/(.012 if lane==3 else .10))*(.65+.35*np.sin(2*np.pi*950*pitch*t))
                else:x=np.sin(2*np.pi*920*pitch*t+1.5*np.sin(2*np.pi*1370*t))*np.exp(-t/.032)
            x*=np.minimum(t/.0008,1);x[-240:]*=np.linspace(1,0,240)
            x*=((.40,.35,.31,.32,.28,.38,.27)[lane]/max(float(abs(x).max()),1e-12))
            value=x.astype(np.float32);value.flags.writeable=False;variants.append(value)
        result.append(tuple(variants))
    return tuple(result)
