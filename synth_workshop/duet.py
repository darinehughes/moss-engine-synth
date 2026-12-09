"""Bounded companion voice. The audio owner schedules notes; no model training."""
from .jam_styles import GROWING_BEHAVIORS
from dataclasses import dataclass, asdict
from collections import deque
import math
import numpy as np
from .engine import SR
from .presets import factory, INSTRUMENTS
from .realtime import RealtimeSynth
from .backing import Backing
from .time_signatures import checked_meter
from .continuation import reply_beats

SCALES = {'Major pentatonic': (0,2,4,7,9), 'Minor pentatonic': (0,3,5,7,10),
          'Major': (0,2,4,5,7,9,11), 'Minor': (0,2,3,5,7,8,10), 'Dorian': (0,2,3,5,7,9,10)}
from .jam_styles import JAM_STYLES
BEHAVIORS = ('Together', 'Answer me', 'Support me', 'Build with me', 'Grow a song', *JAM_STYLES)
KEYS = ('C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B')


@dataclass(frozen=True)
class DuetSettings:
    enabled: bool = False
    instrument: str = 'key'
    key: int = 0
    scale: str = 'Major pentatonic'
    register: str = 'Below'
    density: float = .5
    adventure: float = .35
    output_db: float = -25.
    seed: int = 1217
    mode: str = 'Countermelody'
    bass_db: float = -29.
    follow: str = 'My playing'
    continuation: str = 'Short reply'
    behavior: str = 'Together'
    meter: str = '4/4'

    def __post_init__(self):
        checked_meter(self.meter)
        reply_beats(self.continuation)
        if type(self.behavior) is not str or self.behavior not in BEHAVIORS:
            raise ValueError('Unknown companion behavior.')
        if type(self.enabled) is not bool:
            raise ValueError('Duet enabled must be boolean.')
        if type(self.instrument) is not str or self.instrument not in INSTRUMENTS:
            raise ValueError('Unknown duet instrument.')
        if type(self.key) is not int or not 0 <= self.key <= 11:
            raise ValueError('Duet key must be 0-11.')
        if type(self.scale) is not str or self.scale not in SCALES:
            raise ValueError('Unknown duet scale.')
        if self.register not in ('Below','Above') or type(self.register) is not str:
            raise ValueError('Choose a partner register above or below the melody.')
        if type(self.mode) is not str or self.mode not in ('Countermelody','Chords & bass'):
            raise ValueError('Choose Countermelody or Chords & bass.')
        if type(self.follow) is not str or self.follow not in ('My playing','Sequencer'):
            raise ValueError('Duet follows My playing or Sequencer.')
        for name,low,high in (('density',0,1),('adventure',0,1),('output_db',-48,-18),('bass_db',-48,-18)):
            value=getattr(self,name)
            if type(value) not in (int,float) or not math.isfinite(value) or not low<=value<=high:
                raise ValueError(f'Duet {name} must be between {low} and {high}.')
        if type(self.seed) is not int or not 0<=self.seed<=2**32-1:
            raise ValueError('Invalid duet seed.')

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls,value):
        if type(value) is not dict or set(value)!=set(cls.__dataclass_fields__):
            raise ValueError('Expected complete duet settings.')
        return cls(**value)


class Duet:
    """Serialized alongside MidiRuntime; separate voices and bounded history.

    First human onset arms the partner; loading settings never does. Prediction
    is an immutable plan supplied by the existing learner outside this module.
    Short reply preserves the original two-beat cutoff. Longer replies start at
    the last release; Until Stop stays armed until an explicit panic or disable.
    """
    def __init__(self, synth=None, on_generated=None):
        self.settings=DuetSettings()
        self.synth=synth if synth is not None else RealtimeSynth(self._preset(),max_voices=8)
        self.on_generated=on_generated
        self.backing=Backing(self.synth,self.settings,on_generated)
        self._clock=0
        self._bpm=96.
        self._gain=self._gain_target=1.
        self._gain_remaining=0
        self._gain_step=0.
        self._recent=deque(maxlen=16)
        self.phrase=deque(maxlen=8)
        self.snapshot=(False,None)
        self.panic()

    def _preset(self):
        voice=factory(self.settings.instrument)
        return voice.changed(output_db=self.settings.output_db,room=.25,
                             attack_ms=280 if voice.instrument=='pad' else voice.attack_ms)

    def configure(self,settings):
        if not isinstance(settings,DuetSettings):raise ValueError('Expected duet settings.')
        restart=any(getattr(settings,k)!=getattr(self.settings,k)
                    for k in ('enabled','instrument','key','scale','register','seed','mode','follow','behavior'))
        active=self._next is not None or self.backing._next is not None
        if self.settings.density==0 and settings.density>0 and self._input is not None:
            restart=True;active=True
        resume=self._input if active and self.settings.enabled and settings.enabled and settings.follow==self.settings.follow else None
        release_origin,was_held=self._release_origin,self._was_held
        self.settings=settings
        self.synth.set_preset(self._preset())
        self.backing.configure(settings)
        if restart:
            self.panic(release=settings.enabled)
            if resume is not None:
                self.observe(*resume)
                self._release_origin,self._was_held=release_origin,was_held
                if settings.mode=='Chords & bass':self.backing._next=self._clock+round(.02*SR)
                else:self._next=self._clock+round(.02*SR)

    def panic(self,release=False):
        if release:self.synth.all_notes_off()
        else:self.synth.panic()
        self.backing.panic(release=release)
        self._recent.clear();self.phrase.clear()
        self.activity='Waiting for your phrase' if self.settings.enabled else 'Companion off'
        self._last_input=self._melody=self._previous=self._next=self._off=self._active=None
        self._velocity=72
        self._index=0
        self._random=self.settings.seed
        self.snapshot=(False,None)
        self._input=None
        self._forecast=None
        self._release_origin=None;self._was_held=False;self.continuing=False
        self.feedback=(None,(),None,'',None)

    def observe(self,note,velocity,frame):
        if not self.settings.enabled:return
        if self._input is not None and frame-self._input[2]>SR*60/self._bpm*2:
            self.phrase.clear()
        self.phrase.append((note,velocity,frame))
        self._input=(note,velocity,frame)
        self._release_origin=frame
        if self.settings.mode=='Chords & bass':
            self.backing.observe(note,velocity,frame)
            return
        self._melody,self._velocity,self._last_input=note,velocity,frame
        self._recent.append(frame)
        if self.settings.behavior=='Answer me':
            if self._active is not None:self.synth.note_off(self._active)
            self._active=self._off=None
            self._index=0
            self._next=frame+round(SR*60/self._bpm*.5)
        if self._next is None:
            self._next=frame+round(SR*60/self._bpm*.25)

    def _rand(self):
        self._random=(1664525*self._random+1013904223)&0xffffffff
        return self._random/2**32

    def _deadline(self,held,bpm,meter):
        if held:
            self._was_held=True;self._release_origin=None
        elif self._was_held:
            self._was_held=False;self._release_origin=self._clock
        if held or self._input is None:return None
        beats=reply_beats(self.settings.continuation,meter)
        if beats is None:return None
        # Keep all old presets sample-exact, including long held notes.
        origin=self._input[2] if self.settings.continuation=='Short reply' else self._release_origin
        if origin is None:origin=self._input[2]
        return origin+round(beats*SR*60/bpm)

    def _continuing(self,held):
        self.continuing=bool(self.snapshot[0] and not held and self._input is not None
                             and self.settings.continuation!='Short reply')

    def _activity(self,held):
        if not self.settings.enabled:self.activity='Companion off'
        elif not self.settings.density:self.activity='Companion amount is zero'
        elif self._input is None or not self.snapshot[0]:self.activity='Waiting for your phrase'
        elif self.settings.behavior=='Answer me' and (held or self._clock<self._input[2]+SR*60/self._bpm*.5):
            self.activity='Listening - leave a gap for an answer'
        elif self.settings.behavior=='Answer me':self.activity='Answering your phrase'+(' / '+self.settings.continuation if self.continuing else '')
        elif self.settings.behavior in GROWING_BEHAVIORS:self.activity=self.backing.song_stage+' / '+self.backing.harmony_label
        elif self.continuing:self.activity='Continuing - '+self.settings.continuation
        elif self.settings.behavior=='Build with me':self.activity='Building chords and bass with you'
        elif self.settings.behavior=='Support me':self.activity='Supporting your melody'
        else:self.activity='Playing alongside you'

    def _choose(self,plan,held):
        settings=self.settings
        interval=0
        if plan is not None and plan.use and plan.use[self._index%len(plan.use)]:
            interval=plan.intervals[self._index%len(plan.intervals)]
        anchor=self._melody+(-12 if settings.register=='Below' else 12)
        target=anchor if self._previous is None else (
            .45*anchor+.55*self._previous-interval*settings.adventure)
        if settings.behavior=='Answer me' and self.phrase:
            # Echo the player's contour in the partner register, quantized below.
            target=self.phrase[self._index%len(self.phrase)][0]+(-12 if settings.register=='Below' else 12)
            target-=interval*settings.adventure*.25
        else:target+=(self._rand()-.5)*16*settings.adventure
        allowed=[n for n in range(36,97) if (n-settings.key)%12 in SCALES[settings.scale]]
        side=[n for n in allowed if -24<=n-self._melody<=-3] if settings.register=='Below' else [
            n for n in allowed if 3<=n-self._melody<=24]
        pool=[n for n in (side or allowed) if n not in held] or side or allowed
        return min(pool,key=lambda n:(abs(n-target)+
            (0 if (n-self._melody)%12 in (0,3,4,5,7,8,9) else 7),n))

    def _master(self,audio,db):
        # The main Level remains the overall level. The partner's own control
        # is calibrated at the factory -18 dB master; changes ramp over 20 ms.
        target=10**((db+18)/20)
        if target!=self._gain_target:
            self._gain_target=target
            self._gain_remaining=round(.02*SR)
            self._gain_step=(target-self._gain)/self._gain_remaining
        count=min(len(audio),self._gain_remaining)
        if count:
            gains=self._gain+self._gain_step*np.arange(1,count+1)
            audio[:count]*=gains[:,None]
            self._gain=float(gains[-1]);self._gain_remaining-=count
        if count<len(audio):audio[count:]*=target
        if not self._gain_remaining:self._gain=target
        return audio

    def render(self,frames,*,bpm=96.,held=(),prediction=None,master_db=-18.,meter=None):
        if meter is None:meter=self.settings.meter
        checked_meter(meter)
        if type(frames) is not int or not 1<=frames<=16384:raise ValueError('Invalid duet block.')
        if type(bpm) not in (int,float) or not math.isfinite(bpm) or not 60<=bpm<=160:
            raise ValueError('Duet tempo must be 60-160 BPM.')
        if type(master_db) not in (int,float) or not math.isfinite(master_db) or not -48<=master_db<=-6:
            raise ValueError('Invalid duet master level.')
        if bpm!=self._bpm:
            if self._next is not None:
                self._next=self._clock+max(1,round((self._next-self._clock)*self._bpm/bpm))
            self._bpm=float(bpm)
        if not self.settings.enabled:
            self._clock+=frames
            self._activity(held)
            return self._master(np.zeros((frames,2),np.float32),master_db)
        beat=SR*60/bpm
        deadline=self._deadline(held,bpm,meter)
        if self.settings.behavior=='Answer me' and self._next is not None:
            if held:self._next=max(self._next,self._clock+frames)
            elif self._release_origin is not None:
                self._next=max(self._next,self._release_origin+round(.125*beat))
        if self.settings.mode=='Chords & bass':
            result=self.backing.render(frames,self._clock,bpm,held,prediction,meter,deadline=deadline)
            self._clock+=frames;self.snapshot=self.backing.snapshot
            self._continuing(held);self._activity(held)
            self.feedback=(None if self._input is None else self._input[0],self.backing._voicing,
                           self.backing._bass_note,self.backing.harmony_label,self.backing.forecast)
            return self._master(result,master_db)
        result=np.empty((frames,2),np.float32)
        offset=0
        while offset<frames:
            if self._off is not None and self._clock>=self._off:
                self.synth.note_off(self._active)
                self._off=self._active=None
            if deadline is not None and self._clock>=deadline:
                self._next=None
            if self._next is not None and self._clock>=self._next:
                scale=1.
                if prediction is not None and prediction.use and prediction.use[self._index%len(prediction.use)]:
                    scale=prediction.rhythms[self._index%len(prediction.rhythms)]
                    self._forecast=self._melody+prediction.intervals[self._index%len(prediction.intervals)]
                else:self._forecast=None
                if self.settings.behavior=='Answer me' and len(self.phrase)>1:
                    pos=self._index%(len(self.phrase)-1)
                    spacing=max(round(.25*beat),min(round(beat),self.phrase[pos+1][2]-self.phrase[pos][2]))
                else:spacing=max(1,round(beat*.5*scale))
                busy=sum(frame>self._clock-round(beat*.5) for frame in self._recent)
                probability=self.settings.density*(.55 if busy>=3 else 1.)
                chance=self._rand()
                if self.settings.enabled and self.settings.density>0 and (self._index==0 or chance<probability):
                    note=self._choose(prediction,held)
                    velocity=max(25,min(85,round(self._velocity*.72)))
                    duration=max(1,round(spacing*.68))
                    # A faster tempo can bring this onset ahead of the previous
                    # gate. Release its key before replacing the scheduled off.
                    if self._active is not None:self.synth.note_off(self._active)
                    self.synth.note_on(note,velocity)
                    self._active,self._off,self._previous=note,self._clock+duration,note
                    if self.on_generated is not None:self.on_generated(note,self._clock,duration,velocity)
                self._index+=1
                self._next+=spacing
            count=frames-offset
            for boundary in (self._next,self._off,deadline):
                if boundary is not None and boundary>self._clock:count=min(count,boundary-self._clock)
            result[offset:offset+count]=self.synth.render(count)
            offset+=count;self._clock+=count
        self.snapshot=(self._next is not None,self._active)
        self._continuing(held);self._activity(held)
        self.feedback=(None if self._input is None else self._input[0],
                       () if self._active is None else (self._active,),None,'',self._forecast)
        return self._master(result,master_db)
