"""Find a playable refrain and a contrasting phrase in a retrospective take."""
from collections import Counter
import json
import numpy as np
from .engine import SR, PEAK_CEILING
from .audio import write_wav
from .band_mix import STEMS
from .time_signatures import checked_meter


def suggest(events, frames, bpm, meter, downbeats=()):
    lead = [(f,n,v) for f,g,k,c,n,v in events if g==0 and k=='on' and 0<=f<frames]
    if not lead:
        lead = [(f,n,v) for f,g,k,c,n,v in events if g in (1,2) and k=='on' and 0<=f<frames]
    if not lead:
        return ()
    # Collapse simultaneous chord tones. Score repetitions by interval contour
    # so a transposed answer reinforces the idea that prompted it.
    gestures = []
    for item in sorted(lead):
        if not gestures or item[0]-gestures[-1][0]>.035*SR:
            gestures.append(item)
    bar = checked_meter(meter).quarters*SR*60/bpm
    grid = sorted(set(n for n in downbeats if 0<=n<=frames))
    if len(grid)<2:
        anchor = gestures[0][0]
        grid = [anchor+round(i*bar) for i in range(1+int((frames-anchor)/bar))]
    if len(grid)<2:
        return ((gestures[0][0],min(frames,gestures[-1][0]+round(SR*1.2))),)
    signs = [(b[1]-a[1],c[1]-b[1]) for a,b,c in zip(gestures,gestures[1:],gestures[2:])]
    counts = Counter(signs)
    candidates = []
    width = 4 if len(grid)>=9 else 2 if len(grid)>=5 else 1
    for a,b in zip(grid,grid[width:]):
        chosen = [i for i,(f,_,_) in enumerate(gestures) if a<=f<b]
        if not chosen:
            continue
        hooks = sum(min(3,counts[signs[i]]-1) for i in chosen[:-2])
        accents = sum(gestures[i][2] for i in chosen)/len(chosen)
        # Prefer a beginning on the beat and an idea with breathing space.
        complete = int(gestures[chosen[0]][0]-a<.20*SR)+int(b-gestures[chosen[-1]][0]>.16*SR)
        score = 2*complete+min(8,len(chosen))+.6*hooks+accents/50
        candidates.append((score,a,b))
    if not candidates:
        return ((gestures[0][0],frames),)
    # Pick the strongest disjoint pair together so a central hook does not
    # hide all the available answers on either side.
    pairs=[(x[0]+y[0],x,y) for i,x in enumerate(candidates) for y in candidates[i+1:] if x[2]<=y[1]]
    result=[max(candidates)[1:]]
    if pairs:
        _,a,b=max(pairs)
        result=[item[1:] for item in sorted((a,b), reverse=True)]
    return tuple(result)


def save_parts(folder, capture, events, pipeline):
    from pathlib import Path
    folder=Path(folder)
    frames=capture.end-capture.start
    stems=[]
    for group,label in enumerate(STEMS):
        parts=[(f,blocks[group]) for f,blocks in capture.parts if group in blocks]
        if not parts:continue
        audio=np.zeros((frames,2),np.float32)
        for f,block in parts:
            start,end=max(f,capture.start),min(capture.end,f+len(block))
            if start<end:audio[start-capture.start:end-capture.start]=block[start-f:end-f]
        if not np.any(audio):continue
        name=label+'.wav'
        write_wav(folder/name,np.clip(audio,-PEAK_CEILING,PEAK_CEILING))
        stems.append(name)
    bars=[f-capture.start for f in capture.bars if capture.start<=f<=capture.end]
    sections=suggest(events,frames,pipeline.arp.bpm,pipeline.duet.meter,bars)
    info=dict(version=1,sections=sections,stems=stems,
              description='Sections use start and end sample frames. Stereo parts are dry, before the mixer and pedals. The complete mix is performance.wav.')
    (folder/'ideas.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf-8')
    return info
