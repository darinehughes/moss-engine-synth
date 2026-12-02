"""Original shaken grains, hollow shells and wood; no recordings or devices.

Four deterministic articulations per lane are prepared before audio starts.
MIDI names are approximate General MIDI substitutes; WAV retains our timbres.
"""
from functools import lru_cache
import numpy as np
from .engine import SR
from .percussion_palette import VOICES as EXTRA_VOICES,samples as extra_samples

CLASSIC='Broken Choir'
KITS=(CLASSIC,'Hearth Shakers','Voyager Shells',*EXTRA_VOICES)
ORGANIC_VOICES={
    'Hearth Shakers': (
        ("Bram's Bowl",'Low wood',77),('Hearth Knock','Wood tap',76),
        ("Pip's Seeds",'Seed rattle',69),('Moss Shaker','Soft shaker',70),
        ('Hearth Brush','Long shaker',54),('PitGoat Hide','Hand drum',64),
        ('Fallen Twig','Wood click',75)),
    'Voyager Shells': (
        ('Voyager Hull','Low wood',77),("Angler's Clack",'Shell knock',76),
        ('Cay Shells','Shell cluster',75),('Tide Seeds','Sand shaker',70),
        ('Voyager Shore','Shell cascade',54),('Unlit Hollow','Hand drum',64),
        ('Fallen Shell','Shell click',37)),
}
ORGANIC_VOICES.update(EXTRA_VOICES)


@lru_cache(maxsize=6)
def organic_samples(kit):
    if kit not in ORGANIC_VOICES:raise ValueError('Choose an organic percussion kit.')
    if kit in EXTRA_VOICES:return extra_samples(kit)
    shells=kit=='Voyager Shells';result=[]
    for lane,duration in enumerate((.32,.15,.24,.16,.44,.38,.20)):
        variants=[]
        for variant in range(4):
            rng=np.random.default_rng(42000+int(shells)*1000+lane*20+variant)
            t=np.arange(round(duration*SR),dtype=np.float64)/SR
            x=np.zeros_like(t)
            if lane in (0,5):
                hz=(105 if lane==0 else 185)*(1+rng.uniform(-.035,.035))
                phase=2*np.pi*(hz*t+hz*.32*.009*(1-np.exp(-t/.009)))
                x=np.sin(phase)*np.exp(-t/.065)+.25*np.sin(phase*1.63)*np.exp(-t/.018)
                x+=rng.normal(0,.12,len(t))*np.exp(-t/.003)
            elif lane in (1,6) or shells and lane in (2,4):
                hits=1 if lane in (1,6) else 5 if lane==2 else 10
                onsets=np.r_[0,np.sort(rng.uniform(.008,duration*.65,hits-1))]
                for onset in onsets:
                    age=np.maximum(t-onset,0);gate=t>=onset
                    hz=rng.uniform(850,1850) if shells else rng.uniform(500,1100)
                    grain=(np.sin(2*np.pi*hz*age)+.5*np.sin(2*np.pi*hz*1.47*age))*np.exp(-age/.007)
                    grain+=rng.normal(0,.3,len(t))*np.exp(-age/.002)
                    x+=gate*grain*rng.uniform(.45,1)
            else:
                # A hand stroke is a cloud of uneven short collisions, not a
                # hat's single exponential noise burst. Variations keep its pulse.
                count=13 if lane==3 else 24
                for onset in np.sort(rng.uniform(.001,duration*.65,count)):
                    age=np.maximum(t-onset,0)
                    x+=(t>=onset)*rng.normal(0,1,len(t))*np.exp(-age/.0018)*rng.uniform(.2,1)
                x=np.convolve(x,np.array([.22,.56,.22]),mode='same')
            x*=np.minimum(t/.0006,1);x[-240:]*=np.linspace(1,0,240)
            peak=(.40,.33,.30,.32,.28,.38,.28)[lane]
            x*=peak/max(float(abs(x).max()),1e-12)
            sample=x.astype(np.float32);sample.flags.writeable=False;variants.append(sample)
        result.append(tuple(variants))
    return tuple(result)
