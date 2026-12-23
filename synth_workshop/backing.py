"""Bounded, sample-clock chord and bass accompaniment for human performances.

Seven diatonic triads, compact inversions, 32 human onsets; no I/O or training.
This uses the desktop NumPy engine, not a hard realtime plugin callback.
"""
from .jam_styles import GROWING_BEHAVIORS, tick_frames
from collections import deque
import numpy as np
from .engine import SR
from .presets import factory
from .realtime import RealtimeSynth
from .time_signatures import checked_meter

PARENT_SCALES={'Major pentatonic':(0,2,4,5,7,9,11),'Major':(0,2,4,5,7,9,11),
               'Minor pentatonic':(0,2,3,5,7,8,10),'Minor':(0,2,3,5,7,8,10),
               'Dorian':(0,2,3,5,7,9,10)}
NAMES=('C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B')


class Backing:
    def __init__(self,synth,settings,on_generated=None,bass=None):
        from .song_garden import tick,release_figures
        from .garden_rhythm import GardenRhythm
        from .garden_invitation import GardenInvitation
        from .riff_memory import RiffMemory
        from .band_handoff import BandHandoff
        from .song_form import SongForm
        self.rhythm=GardenRhythm()
        self.invitation=GardenInvitation()
        self.riff=RiffMemory()
        self.handoff=BandHandoff()
        self.form=SongForm()
        self.preferred_degrees=()
        self._song_tick,self._release_figures=tick,release_figures
        self.synth=synth;self.settings=settings;self.on_generated=on_generated
        self.bass=bass if bass is not None else RealtimeSynth(self._bass_preset(),max_voices=4)
        self._bpm=96.;self._clock=0;self._meter='4/4';self.phrase=deque(maxlen=32)
        self.panic()

    def _bass_preset(self):
        return factory('bass').changed(output_db=self.settings.bass_db,room=.05,brightness=.6)

    def configure(self,settings):
        if settings.adventure!=self.settings.adventure:self._refresh=True
        self.settings=settings;self.bass.set_preset(self._bass_preset())

    def panic(self,release=False):
        self.form.reset()
        self.last_bar_frame=None
        self.rhythm.panic()
        self.invitation.reset()
        self.riff.reset()
        self.handoff.reset()
        if release:self.bass.all_notes_off()
        else:self.bass.panic()
        self.phrase.clear();self._refresh=False;self.forecast=None
        self._next=self._last_input=self._chord_off=self._bass_off=self._bass_note=None
        self._melody=60;self._velocity=72;self._index=0;self._degree=None
        self._voicing=();self._previous=();self._previous_bass=None
        self._random=self.settings.seed;self.harmony_label='';self.snapshot=(False,None)
        self._plan=None;self._source_revision=0;self._voiced_revision=-1;self._started=None
        self._song_notes={};self.song_stage=''
        self._band_joined=False;self._band_join_until=0

    def observe(self,note,velocity,frame):
        self.form.interrupt(self)
        if self.invitation.start is not None:self._release_figures(self)
        self.invitation.interrupt()
        if self._next is None:
            self.form.reset()
            self.phrase.clear()
            self.rhythm.performance.reset()
            self.riff.reset()
        self.rhythm.performance.observe(frame,velocity)
        self.riff.observe(note,frame)
        if self.settings.follow=='My playing':self.handoff.observe(note,frame)
        self._source_revision+=1
        self.phrase.append((note,velocity,frame));self._melody=note;self._velocity=velocity;self._last_input=frame
        if self._next is None:
            self._started=frame
            self._index=0;self._next=frame+(0 if self.settings.behavior in GROWING_BEHAVIORS else round(SR*60/self._bpm*.25))

    def request_ending(self):
        """Render worker only. Finish the band without muting the player's keys."""
        if (self._next is None or self.settings.behavior not in GROWING_BEHAVIORS
                or not self.settings.enabled or not self.settings.density):
            return False
        self.form.request_ending()
        return True

    def next_bar_frame(self):
        """Sample frame of the next downbeat at the current tempo, or None."""
        if self._next is None:
            return None
        ticks=sum(checked_meter(self._meter).bass_groups)
        beat=SR*60/self._bpm
        return self._next+sum(tick_frames(self.settings.behavior,i,ticks,beat)
                              for i in range(self._index,self._index+(-self._index)%ticks))

    def _rand(self):
        self._random=(1664525*self._random+1013904223)&0xffffffff
        return self._random/2**32

    def _harmony(self,beat,held,plan):
        scale=PARENT_SCALES[self.settings.scale];key=self.settings.key
        triads=[tuple((key+scale[(degree+j)%7])%12 for j in (0,2,4)) for degree in range(7)]
        evidence=[(note%12,(.3+.7*velocity/127)*max(0,1-(self._clock-frame)/(4*beat)))
                  for note,velocity,frame in self.phrase if self._clock-frame<4*beat]
        evidence.extend((note%12,1.4) for note in held)
        evidence.append((self._melody%12,2.))
        self.forecast=None
        if plan is not None and plan.use and plan.use[self._index%len(plan.use)]:
            self.forecast=self._melody+plan.intervals[self._index%len(plan.intervals)]
            forecast=(self._melody+plan.intervals[self._index%len(plan.intervals)])%12
            evidence.append((forecast,.9*self.settings.adventure))
        def score(degree):
            chord=triads[degree]
            support=sum(weight*(1 if note in chord else -.3) for note,weight in evidence)
            diminished=(chord[2]-chord[0])%12==6
            return support+(.65 if degree==self._degree else 0)+(.3 if degree==0 else 0)-(1.1 if diminished else 0)
        self._degree=max(range(7),key=lambda d:(score(d),-d))
        pcs=triads[self._degree];root=pcs[0]
        quality='dim' if (pcs[2]-root)%12==6 else ('m' if (pcs[1]-root)%12==3 else '')
        self.harmony_label=NAMES[root]+quality
        anchor=max(43,min(84,self._melody+(-12 if self.settings.register=='Below' else 12)))
        candidates=[]
        for low in range(36,85):
            if low%12 not in pcs:continue
            notes=tuple(n for n in range(low,low+12) if n%12 in pcs)
            if len(notes)==3 and notes[-1]<=96:candidates.append(notes)
        def voice_cost(notes):
            movement=sum(abs(a-b) for a,b in zip(notes,self._previous)) if self._previous else 0
            collision=sum(n in held for n in notes)*6
            side=sum(max(0,n-self._melody+2) if self.settings.register=='Below' else max(0,self._melody-n+2) for n in notes)
            return abs(sum(notes)/3-anchor)+.35*movement+collision+.4*side
        return root,pcs,min(candidates,key=lambda notes:(voice_cost(notes),notes))

    def _release_chord(self):
        for note in self._voicing:self.synth.note_off(note)
        self._voicing=();self._chord_off=None

    def _release_bass(self):
        if self._bass_note is not None:self.bass.note_off(self._bass_note)
        self._bass_note=None;self._bass_off=None

    def _emit(self,synth,note,velocity,duration):
        synth.note_on(note,velocity)
        if self.on_generated is not None:self.on_generated(note,self._clock,duration,velocity)

    def _tick(self,beat,held,plan):
        if self.settings.behavior in GROWING_BEHAVIORS:
            self._song_tick(self,beat,held,plan);return
        groups=checked_meter(self._meter).bass_groups
        starts=tuple(sum(groups[:i]) for i in range(len(groups)))
        pickups=tuple(start+max(1,group//2) for start,group in zip(starts,groups))
        ticks=sum(groups);tick=self._index%ticks
        responsive=self.settings.behavior in ('Support me','Build with me')
        # Reconsider new human evidence on the next beat, instead of waiting
        # an entire bar. Keep the existing voicing if the harmony still fits.
        reconsider=responsive and tick%2==0 and self._source_revision!=self._voiced_revision
        refreshed=self._refresh
        if tick==0 or refreshed or reconsider:
            self._refresh=False
            previous_root=getattr(self,'_root',None)
            self._root,self._pcs,notes=self._harmony(beat,held,plan)
            self._voiced_revision=self._source_revision
            changed=self._root!=previous_root
            if reconsider and not (changed or tick==0 or refreshed):
                notes=self._voicing
            else:
                self._release_chord()
                self._voicing=self._previous=notes
                self._chord_off=self._clock+max(1,round(max(.25,(ticks-tick)*.5-.25)*beat))
                velocity=max(25,min(68,round(self._velocity*.55)))
                for note in notes:self._emit(self.synth,note,velocity,self._chord_off-self._clock)
            refreshed=refreshed or (reconsider and changed)
        busy=sum(frame>self._clock-round(.5*beat) for _,_,frame in self.phrase)>=3
        activity=self.settings.density
        if self.settings.behavior=='Build with me':
            elapsed=max(0,self._clock-(self._started or 0))/beat
            activity*=min(1.,.35+elapsed/(2*ticks))
        optional=tick in pickups and activity>.65 and not busy and self._rand()<activity
        if tick in starts or optional or refreshed:
            self._release_bass()
            pc=self._root if tick==0 or refreshed else (self._pcs[2] if tick in starts else self._pcs[1])
            pool=[n for n in range(36,61) if n%12==pc]
            target=min(self._melody-19,45) if self._previous_bass is None else self._previous_bass
            note=min(pool,key=lambda n:(abs(n-target)+max(0,n-self._melody+7),n))
            duration=max(1,round(beat*(.3875*groups[starts.index(tick)] if tick in starts else .65)))
            self._bass_note=self._previous_bass=note;self._bass_off=self._clock+duration
            self._emit(self.bass,note,max(30,min(78,round(self._velocity*.7))),duration)
        self._index+=1;self._next+=max(1,round(.5*beat))

    def render(self,frames,clock,bpm,held,plan,meter='4/4',*,deadline=...):
        self._clock=clock
        checked_meter(meter)
        if meter!=self._meter:
            if self.handoff.phase!='following':self.handoff.finish(self,'Band: following your new meter')
            self.rhythm.finish()
            self.invitation.interrupt()
            self.form.reset()
            self.last_bar_frame=None
            self._meter=meter;self._index=0
            if self._next is not None:self._next=clock
        if plan is not self._plan:
            was_enabled=self._plan is not None and any(self._plan.use)
            now_enabled=plan is not None and any(plan.use)
            if was_enabled!=now_enabled:
                self._degree=None
                if self._next is not None:self._refresh=True
            self._plan=plan
        if bpm!=self._bpm:
            self.rhythm.tempo(clock,self._bpm,bpm)
            if self._next is not None:
                self._next=clock if self.settings.behavior in GROWING_BEHAVIORS and self._next<=clock else clock+max(1,round((self._next-clock)*self._bpm/bpm))
            self._bpm=bpm
        beat=SR*60/bpm;result=np.empty((frames,2),np.float32);offset=0
        if deadline is ...:
            deadline=None if held or self._last_input is None else self._last_input+round(2*beat)
        while offset<frames:
            for note,off in tuple(self._song_notes.items()):
                if self._clock>=off:
                    if note==self.form.pickup:self.form.pickup=None
                    self.synth.note_off(note);del self._song_notes[note]
            if self._chord_off is not None and self._clock>=self._chord_off:self._release_chord()
            if self._bass_off is not None and self._clock>=self._bass_off:self._release_bass()
            if (deadline is not None and self._clock>=deadline) or self.settings.density==0:
                if self._next is not None:
                    self.form.reset()
                    self.last_bar_frame=None
                self.handoff.reset()
                self.rhythm.finish()
                self.invitation.interrupt()
                self._next=None;self._release_chord();self._release_bass()
                if self._song_notes:
                    self._release_figures(self)
            if self._next is not None and self._clock>=self._next:self._tick(beat,held,plan)
            self.rhythm.due(self._clock)
            count=frames-offset
            for boundary in (self._next,self._chord_off,self._bass_off,deadline,self.rhythm.next,*self._song_notes.values()):
                if boundary is not None and boundary>self._clock:count=min(count,boundary-self._clock)
            result[offset:offset+count]=self.synth.render(count)+self.bass.render(count)
            drums=self.rhythm.render(count)
            if drums is not None:result[offset:offset+count]+=drums
            self._clock+=count;offset+=count
        self.snapshot=(self._next is not None,self._voicing[0] if self._voicing else self._bass_note)
        return result
