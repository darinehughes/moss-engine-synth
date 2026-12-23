"""Local, optional player profiles. No audio, device names or raw notes on disk."""
from collections import deque
from pathlib import Path
import json
import time
from .engine import SR
from .generative import validate_model_state
from .presets import atomic_write
from .backing import PARENT_SCALES

PROFILES = ('Use sound memory', 'My playing', 'Second player', 'Third player')


class PlayerMemory:
    def __init__(self,live):
        self.live = live
        self.path = Path(live.mapping_path).parent/'player-memory.json'
        self.index = 0
        self.saved = {}
        self.pending = deque(maxlen=256)
        self.last_save = time.monotonic()
        self.problem = ''
        self.seed = None
        self.dirty = False
        self.clear_stats()
        try:
            if self.path.is_file():
                if self.path.stat().st_size > 512*1024:raise ValueError
                data=json.loads(self.path.read_text(encoding='utf8'))
                if type(data) is not dict or data.get('version')!=1 or type(data.get('profiles')) is not dict:raise ValueError
                chosen=data['active']
                if type(chosen) is not int or not 0<=chosen<len(PROFILES):raise ValueError
                for key,row in data['profiles'].items():
                    if key not in ('1','2','3') or type(row) is not dict:raise ValueError
                    stats=row['stats']
                    if type(stats) is not list or len(stats)!=9 or any(type(x) is not int or not 0<=x<=10**10 for x in stats):raise ValueError
                    self.saved[key]=dict(model=validate_model_state(row['model']),stats=stats)
                self.index=chosen
                self._restore()
        except (OSError,KeyError,ValueError,TypeError,RecursionError):
            self.index=0
            self.saved.clear()
            self.problem='Could not read player memory. Using this sound only.'

    def clear_stats(self):
        self.stats=[0]*9
        self.pending.clear()
        self.chord=[]
        self.chord_frame=None
        self.live.runtime.duet.backing.preferred_degrees=()
        self.live.runtime.duet.backing.rhythm.performance.touch_reference=72.

    def observe(self,note,velocity,frame):
        # Render owner appends only. Profile selection and learning run on Tk.
        if self.index and not self.live.generative_settings.freeze_learning:
            d=self.live.runtime.duet.settings
            self.pending.append((self.index,note,velocity,frame,d.key,d.scale))

    def _finish_chord(self):
        if self.chord:
            notes=set(self.chord)
            if len(notes)>=2:
                roots=[i for i in range(7) if all((n-i)%7 in (0,2,4) for n in notes)]
                for root in roots:self.stats[root]+=3 if len(notes)>=3 else 1
            self.chord=[]

    def drain(self):
        for _ in range(len(self.pending)):
            index,note,velocity,frame,key,scale=self.pending.popleft()
            if index!=self.index or not index:continue
            self.dirty=True
            if self.stats[8]>=1000000:self.stats=[v//2 for v in self.stats]
            self.stats[7]+=velocity
            self.stats[8]+=1
            if self.chord_frame is None or frame-self.chord_frame>.055*SR:
                self._finish_chord()
                self.chord_frame=frame
            pitch=(note-key)%12
            if pitch in PARENT_SCALES[scale]:
                self.chord.append(PARENT_SCALES[scale].index(pitch))
        if self.chord and self.live.runtime._clock-self.chord_frame>.055*SR:self._finish_chord()
        if self.index:
            if self.stats[8]>=12:
                self.live.runtime.duet.backing.rhythm.performance.touch_reference=max(42.,min(105.,self.stats[7]/self.stats[8]))
            maximum=max(8,max(self.stats[:7]))
            self.live.runtime.duet.backing.preferred_degrees=tuple(n/maximum for n in self.stats[:7])

    def _restore(self):
        self.clear_stats()
        if self.index:
            record=self.saved.get(str(self.index))
            if record:
                self.stats=list(record['stats'])
                self.live.generative.import_model(record['model'])
            else:self.live.generative.forget()
            self.drain()
        elif self.seed is not None:self.live.generative.import_model(self.seed)

    def load_sound(self,model):
        self.seed=model
        if not self.index:self.live.generative.import_model(model)
        else:
            self.live.generative.process_pending()
            self.live.generative.reset_activity()

    def select(self,index):
        if type(index) is not int or not 0<=index<len(PROFILES):raise ValueError('Unknown player.')
        if index==self.index:return
        if self.index:self.save()
        else:
            self.live.generative.process_pending()
            self.seed=self.live.generative.export_model()
        self.index=index
        self._restore()
        self.save()

    def reset(self):
        if not self.index:return
        self.live.generative.forget()
        self.clear_stats()
        self.save()

    def save(self):
        if self.index:
            self.drain()
            self._finish_chord()
            self.live.generative.process_pending()
            self.saved[str(self.index)]=dict(model=self.live.generative.export_model(),stats=list(self.stats))
        payload=dict(version=1,active=self.index,profiles=self.saved)
        atomic_write(self.path,json.dumps(payload,allow_nan=False).encode('utf8'))
        self.dirty=False
        self.problem=''
        self.last_save=time.monotonic()

    def poll(self):
        if not self.index:return
        self.drain()
        if self.dirty and time.monotonic()-self.last_save>12:
            try:self.save()
            except (ValueError,OSError):
                self.problem='Player memory could not be saved.'
                self.last_save=time.monotonic()
