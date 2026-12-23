"""The Broken Choir: original synthesized percussion and a bounded step clock.

Samples are generated once at 48 kHz, never loaded from Pantheon. The existing
Sequencer owns step timing, swing and loop changes. GUI commands enter one bounded
queue; only the audio owner changes voices. No devices, threads or file I/O here.
"""
from dataclasses import dataclass,replace
from collections import deque
import math,threading
from functools import lru_cache
import numpy as np
from .engine import SR,PEAK_CEILING
from .sequencer import Sequencer,SequencePattern,Step,checked_tempo
from .time_signatures import checked_meter
from .presets import factory

VOICES=(
    ('Bram\'s Stomp','Kick',36),('PitGoat Rattle','Snare',38),('Hearth Hands','Clap',39),
    ('Pip\'s Patter','Closed hat',42),('Voyager Spray','Open hat',46),
    ('Unlit Crown','Low tom',45),('Fallen Chime','Bell',53),
)
VOICE_COUNT=len(VOICES)
from .organic_percussion import CLASSIC,KITS,ORGANIC_VOICES,organic_samples

def kit_voices(kit):
    return VOICES if kit==CLASSIC else ORGANIC_VOICES[kit]


@dataclass(frozen=True)
class DrumPattern:
    tracks: tuple = tuple(tuple(85 if (lane==0 and i in (0,8)) or (lane==1 and i in (4,12)) or (lane==3 and i%2==0) else 0 for i in range(16)) for lane in range(VOICE_COUNT))
    meter: str = '4/4'
    swing: float = 0.
    level_db: float = -18.
    muted: tuple = (False,)*VOICE_COUNT
    grow: bool = False
    kit: str = CLASSIC

    def __post_init__(self):
        if type(self.kit) is not str or self.kit not in KITS:raise ValueError('Choose a percussion kit from the list.')
        if type(self.grow) is not bool:raise ValueError('Growing drums must be on or off.')
        size=checked_meter(self.meter).steps
        if type(self.tracks) is not tuple or len(self.tracks)!=VOICE_COUNT or any(type(row) is not tuple or len(row)!=size or any(type(v) is not int or not 0<=v<=127 for v in row) for row in self.tracks):
            raise ValueError('Drums need seven velocity rows matching the selected meter.')
        if type(self.muted) is not tuple or len(self.muted)!=VOICE_COUNT or any(type(v) is not bool for v in self.muted):raise ValueError('Choose one mute flag per drum.')
        for name,low,high in (('swing',0,.45),('level_db',-36,-6)):
            value=getattr(self,name)
            if type(value) not in (int,float) or not math.isfinite(value) or not low<=value<=high:raise ValueError('Invalid drum '+name)

    def clock_pattern(self):
        return SequencePattern(tuple(Step(36+i,127) for i in range(len(self.tracks[0]))),'1/16',.1,self.swing,self.meter)

    def to_dict(self):
        return dict(version=3,tracks=[list(row) for row in self.tracks],meter=self.meter,swing=self.swing,level_db=self.level_db,muted=list(self.muted),grow=self.grow,kit=self.kit)

    @classmethod
    def from_dict(cls,value):
        fields={'version','tracks','meter','swing','level_db','muted'}
        if type(value) is dict and type(value.get('version')) is int and value['version'] in (2,3):fields.add('grow')
        if type(value) is dict and type(value.get('version')) is int and value['version']==3:fields.add('kit')
        if type(value) is not dict or set(value)!=fields or type(value['version']) is not int or value['version'] not in (1,2,3):raise ValueError('Unknown drum pattern format.')
        if type(value['tracks']) is not list or any(type(row) is not list for row in value['tracks']) or type(value['muted']) is not list:raise ValueError('Invalid drum rows.')
        return cls(tuple(tuple(row) for row in value['tracks']),value['meter'],value['swing'],value['level_db'],tuple(value['muted']),value.get('grow',False),value.get('kit',CLASSIC))


def drum_patterns():
    def make(meter,hits,*,swing=0,kit=CLASSIC):
        rows=[[0]*checked_meter(meter).steps for _ in VOICES]
        for lane,steps in hits.items():
            for step in steps:rows[lane][step]=108 if step==0 else 84
        return DrumPattern(tuple(tuple(row) for row in rows),meter,swing,kit=kit)
    patterns = {
        'Hearth Footfall / 4/4':DrumPattern(),
        "Bram's Table / 3/4":make('3/4',{0:(0,),1:(4,8),2:(10,),3:(0,2,4,6,8,10)}),
        'Broken Choir / 6/8':make('6/8',{0:(0,6),1:(6,),3:(0,2,4,6,8,10),6:(0,8)}),
        'Voyager Wake / 4/4':make('4/4',{0:(0,6,10),1:(4,12),2:(14,),3:(0,2,4,6,8,10,12),4:(14,)},swing=.2),
        'Unlit Crown / 5/4':make('5/4',{0:(0,8,12),1:(4,16),3:tuple(range(0,20,2)),5:(10,18)}),
        'Night Lens / 7/8':make('7/8',{0:(0,8),1:(4,10),3:tuple(range(0,14,2)),6:(0,12)}),
        'Moss Seed Dance / 4/4':make('4/4',{0:(0,8),1:(4,12),2:(7,15),3:tuple(range(0,16,2)),6:(6,14)},swing=.08,kit='Hearth Shakers'),
        'Hearth Seed Waltz / 3/4':make('3/4',{0:(0,),1:(4,8),2:(10,),3:(0,2,4,6,8,10)},kit='Hearth Shakers'),
        'Voyager Shell Tide / 6/8':make('6/8',{0:(0,6),1:(6,),2:(4,10),3:(0,2,4,6,8,10),4:(11,),6:(2,8)},kit='Voyager Shells'),
        "Bram's Circle / 6/8":make('6/8',{0:(0,6),1:(3,9),2:(10,),3:(0,2,4,6,8,10),5:(5,11),6:(2,8)},kit="Bram's Hand Drums"),
        'Moss Velvet / 3/4':make('3/4',{0:(0,),1:(4,8),3:(0,2,4,6,8,10),4:(11,),6:(6,)},swing=.08,kit='Moss Brushwork'),
        'Unlit Procession / 5/4':make('5/4',{0:(0,10),1:(4,12,16),3:tuple(range(0,20,2)),5:(8,18),6:(0,)},kit='Unlit Crown Ritual'),
        'Lens Machines / 4/4':make('4/4',{0:(0,6,8,14),1:(4,12),2:(12,),3:tuple(range(0,16,2)),4:(14,),6:(11,)},swing=.12,kit='Night Lens Circuit'),
    }
    from .jam_circles import jam_patterns
    patterns.update(jam_patterns())
    return patterns


@lru_cache(maxsize=1)
def make_samples():
    """Deterministic oscillator/noise percussion; no external samples or effects."""
    rng=np.random.default_rng(73129);sounds=[]
    for lane,duration in enumerate((.65,.32,.26,.10,.65,.65,1.2)):
        t=np.arange(round(duration*SR),dtype=np.float64)/SR
        noise=rng.uniform(-1,1,len(t));bright=np.r_[0,np.diff(noise)]*.5
        if lane==0:
            phase=2*np.pi*(48*t+115*.018*(1-np.exp(-t/.018)))
            x=np.sin(phase)*np.exp(-t/.16)+.05*bright*np.exp(-t/.008)
        elif lane==1:x=.65*bright*np.exp(-t/.085)+.35*np.sin(2*np.pi*185*t)*np.exp(-t/.05)
        elif lane==2:
            envelope=sum(np.where(t>=at,np.exp(-np.maximum(t-at,0)/.018),0) for at in (0,.011,.023))
            x=bright*envelope+.2*bright*np.exp(-t/.08)
        elif lane in (3,4):x=bright*np.exp(-t/(.022 if lane==3 else .18))
        elif lane==5:x=np.sin(2*np.pi*(90*t+55*.025*(1-np.exp(-t/.025))))*np.exp(-t/.18)
        else:x=(np.sin(2*np.pi*720*t)+.4*np.sin(2*np.pi*1087*t)+.2*np.sin(2*np.pi*1733*t))*np.exp(-t/.26)
        x*=np.minimum(t/.0007,1)
        x[-240:]*=np.linspace(1,0,240)
        x*=.55/max(float(abs(x).max()),1e-12)
        sample=x.astype(np.float32);sample.flags.writeable=False;sounds.append(sample)
    return tuple(sounds)


class DrumBank:
    def __init__(self):
        self.samples=make_samples();self.voices=[];self.preset=factory()
        # Prepare every articulation on construction, never on a kit change or hit.
        self.kits={CLASSIC:tuple((sample,) for sample in self.samples),
                   **{kit:organic_samples(kit) for kit in KITS if kit!=CLASSIC}}
        self.kit=CLASSIC;self.articulations=self.kits[CLASSIC];self.strikes=[0]*VOICE_COUNT
        self.pattern=self.pending=DrumPattern();self.level=self.target=10**(-18/20)
        self.muted=self.pattern.muted;self.gain_remaining=0;self.gain_step=0.
        self.capture=None;self.capture_frame=0
        self.band_mix=None

    def configure_mix(self,pattern):
        if pattern.kit!=self.kit:
            self.kit=pattern.kit;self.articulations=self.kits[self.kit];self.strikes=[0]*VOICE_COUNT
        self.muted=pattern.muted
        self.voices=[v for v in self.voices if not self.muted[v[0]]]
        target=10**(pattern.level_db/20)
        if target!=self.target:
            self.target=target;self.gain_remaining=960;self.gain_step=(target-self.level)/960

    def note_on(self,note,velocity):
        index=note-36
        if index==0:self.pattern=self.pending
        for lane,row in enumerate(self.pattern.tracks):
            if row[index]:self.hit(lane,row[index])

    def hit(self,lane,velocity):
        if self.muted[lane]:return
        if self.capture is not None:
            self.capture.event(self.capture_frame,4,'hit',9,kit_voices(self.kit)[lane][2],velocity)
        if self.kit==CLASSIC and lane==3:self.voices=[v for v in self.voices if v[0]!=4] # closed hat chokes open
        pan=(0,-.1,.12,-.2,.2,-.15,.25)[lane]
        gains=np.array([math.sqrt((1-pan)/2),math.sqrt((1+pan)/2)],np.float32)*(velocity/127)**1.3
        choices=self.articulations[lane];sample=choices[self.strikes[lane]%len(choices)]
        self.strikes[lane]+=1
        self.voices.append([lane,0,gains,sample]);self.voices=self.voices[-32:]

    def note_off(self,note):pass
    def panic(self):self.voices.clear();self.strikes=[0]*VOICE_COUNT

    def render(self,frames):
        self.capture_frame+=frames
        out=np.zeros((frames,2),np.float32);alive=[]
        for lane,pos,gains,sample in self.voices:
            count=min(frames,len(sample)-pos)
            out[:count]+=sample[pos:pos+count,None]*gains
            if pos+count<len(sample):alive.append([lane,pos+count,gains,sample])
        self.voices=alive
        gain=np.full(frames,self.target)
        if self.gain_remaining:
            count=min(frames,self.gain_remaining)
            gain[:count]=self.level+self.gain_step*np.arange(1,count+1)
            self.gain_remaining-=count;self.level=self.target if not self.gain_remaining else float(gain[count-1])
        out*=gain[:,None]
        np.clip(out,-PEAK_CEILING,PEAK_CEILING,out=out)
        if self.band_mix is not None:
            return self.band_mix.process(4,self.capture_frame-frames-self.capture.clock,out)
        return out


class DrumMachine:
    def __init__(self):
        self.bank=DrumBank();self.clock=Sequencer(synth=self.bank)
        self._lock=threading.Lock();self._edit=None;self._request=None;self._hits=deque(maxlen=32)
        self.pattern=DrumPattern();self.bpm=96.;self.snapshot=(False,-1,False)

    def configure(self,pattern,bpm):
        if not isinstance(pattern,DrumPattern):raise ValueError('Expected a validated drum pattern.')
        bpm=checked_tempo(bpm)
        with self._lock:
            if self._request is not None and self._request is not False:
                self._request=(pattern,bpm,self._request[2]);self._edit=None
            else:self._edit=(pattern,bpm)

    def play(self,pattern,bpm,*,loop=True):
        if not isinstance(pattern,DrumPattern) or type(loop) is not bool:raise ValueError('Invalid drum start.')
        bpm=checked_tempo(bpm)
        with self._lock:self._request=(pattern,bpm,loop);self._edit=None;self._hits.clear()

    def finish(self):
        """Audio-owner-only export boundary: cease hits, retain existing tails."""
        self.clock._running=False;self.clock._off=self.clock._note=None

    def stop(self):
        with self._lock:self._request=False;self._hits.clear()

    def hit(self,lane,velocity=96):
        if type(lane) is not int or not 0<=lane<VOICE_COUNT or type(velocity) is not int or not 1<=velocity<=127:raise ValueError('Invalid drum hit.')
        with self._lock:self._hits.append((lane,velocity))

    def render(self,frames):
        if type(frames) is not int or not 1<=frames<=16384:raise ValueError('Invalid drum block.')
        with self._lock:
            request,edit,hits=self._request,self._edit,tuple(self._hits)
            self._request=self._edit=None;self._hits.clear()
        if request is False:self.clock.stop()
        elif request is not None:
            pattern,bpm,loop=request;self.pattern,self.bpm=pattern,bpm
            self.bank.pending=pattern;self.bank.configure_mix(pattern)
            self.clock.play(pattern.clock_pattern(),bpm,loop=loop)
        if edit:
            self.pattern,self.bpm=edit;self.bank.pending=self.pattern;self.bank.configure_mix(self.pattern)
            self.clock.configure(self.pattern.clock_pattern(),self.bpm)
        # Process clock commands before audition hits: pending Stop cannot leave a
        # new hit behind, and the first intentional hit after Stop remains usable.
        if request is not None:self.clock._commands()
        for lane,velocity in hits:self.bank.hit(lane,velocity)
        out=self.clock.render(frames);self.snapshot=self.clock.snapshot
        return out
