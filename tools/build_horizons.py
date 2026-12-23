"""Offline build of the stereo Horizons banks. Requires NumPy, SciPy and SoundFile.

Run 'python tools/build_horizons.py PATH_TO_VSCO_CHECKOUT' or provide an empty
cache directory and --fetch. Only the selected source notes are needed.
The standalone instrument reads the finished WAVs without the build tool.
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen
import wave

import numpy as np
import soundfile as sf
from scipy.ndimage import gaussian_filter1d
from scipy.signal import butter, correlate, resample_poly, sosfiltfilt

REV = '440300901dfe9275fd84e0b7763af1f8443ae62e'
REPO = 'sgossner/VSCO-2-CE'
BANK = Path(__file__).resolve().parents[1]/'synth_workshop/horizons'
SR = 48000


def selection():
    for note in range(37,94,4):
        # Quiet layer except the upper register, where key noise dominates.
        for name,dyn in (('felt',1 if note<77 else 2),('hammer',3)):
            yield name,note,f'Keys/Upright Piano/Player_dyn{dyn}_rr1_{(note-21)//2:03d}.wav'
    for section,template,pitches in (
        ('Cello Section/susvib','susvib_{}_v1_1','C1 E1 G1 B1 D2 F2 A2 C3'),
        ('Viola Section/susvib','ViolaEns_susvib_{}_v1_1','D3 F3 A3 C4 E4'),
        ('Violin Section/susVib','VlnEns_susVib_{}_v1','G4 B4 D5'),
        ('Flute/susNV','LDFlute_susNV_{}_v1_1','C3 E3 A3 C4 E4 A4 C5 E5 A5 C6'),
    ):
        air = section.startswith('Flute')
        for code in pitches.split():
            note = 12*(int(code[1])+2)+'C D EF G A B'.index(code[0])
            path = 'Woodwinds' if air else 'Strings'
            yield 'air' if air else 'bow',note,f'{path}/{section}/{template.format(code)}.wav'
    for note in range(36,97,3):
        if note not in (42,78):  # Chiff / unstable levels dominate these takes.
            yield 'pipe',note,f'Keys/Organ/Quiet/NT5_Man3Quiet_{note+86:03d}_rr1.wav'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(path, cache, fingerprints, tree):
    item = cache/path
    if not item.is_file() and tree:
        data=urlopen(f'https://raw.githubusercontent.com/{REPO}/{REV}/{quote(path)}',timeout=30).read()
        if hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()!=tree[path]:
            raise ValueError('Source blob mismatch for '+path)
        item.parent.mkdir(parents=True,exist_ok=True)
        item.write_bytes(data)
    if (path in fingerprints and sha(item)!=fingerprints[path]) or (not tree and path not in fingerprints):
        raise ValueError('Source does not match pinned manifest for '+path)
    if tree:
        data=item.read_bytes()
        if hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()!=tree[path]:
            raise ValueError('Cached source does not match pinned Git tree for '+path)
    return item


def tone_offset(audio, note, sustained):
    # Track harmonics of the assigned key in both channels. An overtone may
    # dominate the fundamental in a piano bass string or a quiet organ stop.
    nominal=440*2**((note-69)/12)
    pitches=[]
    windows=(.55,1.4,2.3,3.2) if sustained else (.01,.055,.1)
    length=round((.75 if sustained else .26)*SR)
    fft_size=2**16
    for point in windows:
        start=round(point*SR)
        block=audio[start:start+length]
        spectrum=np.sqrt(np.sum(abs(np.fft.rfft(block*np.hanning(len(block))[:,None],
                                                 axis=0,n=fft_size))**2,axis=1))
        choices=[]
        for harmonic in range(1,6):
            center=nominal*harmonic*fft_size/SR
            low=int(center*.975)
            high=int(center*1.025)+1
            k=low+np.argmax(spectrum[low:high])
            u,v,w=np.log(spectrum[k-1:k+2]+1e-16)
            delta=np.clip(.5*(u-w)/(u-2*v+w+1e-16),-.5,.5)
            choices.append((v-.7*np.log(harmonic),12*np.log2((k+delta)/center)))
        pitches.append(max(choices)[1])
    offset=float(np.median(pitches))
    if abs(offset)>.39:
        raise ValueError(f'Inspect source pitch near MIDI {note}, offset {offset}')
    return round(offset,5)


def rms(x):
    return np.mean(x*x)**.5


def overlap(audio, kind):
    # Find a joint L/R match to an earlier sustained passage. The end frame
    # is exclusive. The overlap approaches the samples immediately BEFORE
    # the loop start, then playback resumes at start with no duplicate beat.
    n=round(SR*(.66 if kind=='bow' else .41))
    center=round((2.1 if kind=='bow' else 1.65)*SR)
    last=min(len(audio)-round(.35*SR), round(SR*(6.4 if kind=='bow' else 5.7)))
    first=last-round(.75*SR)
    best=None
    for start in (center,center+round(.24*SR),center+round(.48*SR)):
        ref=audio[start-n:start]
        search=audio[first-n:last]
        power=np.concatenate(([0],np.cumsum(np.sum(search*search,axis=1))))
        dot=sum(correlate(search[:,i],ref[:,i],mode='valid',method='fft') for i in (0,1))
        score=2*dot/(power[n:]-power[:-n]+np.sum(ref*ref)+1e-16)
        i=int(np.argmax(score))
        candidate=(float(score[i]),start,first+i)
        if best is None or candidate>best:best=candidate
    score,start,end=best
    tail=audio[end-n:end]
    ref=audio[start-n:start]
    w=.5-.5*np.cos(np.linspace(0,np.pi,n))[:,None]
    # Correlated waves need less compensation than diffuse string sections.
    combined=(1-w)*tail+w*ref
    audio[end-n:end]=combined/np.sqrt((1-w)**2+w*w+2*score*w*(1-w))
    audio[end]=audio[start]
    return audio[:end+1],start,end,n


def convert(src, kind, note):
    x,rate=sf.read(src,frames=9*44100,always_2d=True)
    if rate!=44100 or x.shape[1]!=2:
        raise ValueError('Expected stereo 44.1 kHz source '+str(src))
    held=kind in ('bow','air','pipe')
    # Roll off rumble and leave headroom for upwards transposition. A
    # slightly darker cutoff distinguishes the upper soft piano layer.
    low=min(120,440*2**((note-69)/12)*.48)
    high=10900 if kind=='felt' else 14500
    x=sosfiltfilt(butter(4,(low,high),btype='bandpass',fs=rate,output='sos'),x,axis=0)
    x=resample_poly(x,160,147,axis=0)
    # Moderate the widest anti-correlated notes for mono compatibility,
    # using identical mid/side coefficients throughout the stereo recording.
    corr=float(np.corrcoef(x[:SR*3].T)[0,1])
    if corr<-.28:
        side=np.sqrt((1+corr)/(1-corr))
        mid=x.mean(axis=1,keepdims=True)
        x=mid+side*(x-mid)
    if held:
        # 10 ms energy estimates locate the first real note above room noise.
        windows=x[:len(x)//480*480].reshape(-1,960)
        level=np.sqrt(np.mean(windows**2,axis=1))
        reference=np.median(level[55:375])
        onset=max(0,int(np.argmax(level>.26*reference))-3)*480
        x=x[onset:]
        if kind=='bow':
            # Broad, linked gain only. Retain the bow's articulation, vibrato
            # and swells while bringing up the quiet start of a crescendo.
            envelope=gaussian_filter1d(level[onset//480:],22)
            relative=np.clip(reference/np.maximum(envelope,.08*reference),.55,3.)**.72
            gain=np.interp(np.arange(len(x))/480,np.arange(len(relative)),relative)
            x*=gain[:,None]
        pitch=tone_offset(x,note,True)
        x,start,end,fade=overlap(x,kind)
        gain=.173/rms(x[round(.30*SR):round(1.75*SR)])
    else:
        start=end=fade=0
        onset=max(0,int(np.argmax(np.max(abs(x),axis=1)>.035*np.max(abs(x))))-144)
        x=x[onset:][:round(SR*(7 if note<57 else 6 if note<77 else 4.3))]
        pitch=tone_offset(x,note,False)
        x[-SR//2:]*=(.5+.5*np.cos(np.linspace(0,np.pi,SR//2)))[:,None]
        gain=(.164 if kind=='felt' else .184)/rms(x[:round(.135*SR)])
    x[:96]*=np.linspace(0,1,96)[:,None]
    gain=min(gain,.899/np.max(abs(x)))
    return x*gain,dict(tuning_semitones=pitch,start=start,end=end,overlap_frames=fade,
                       source_trim_frames=onset,narrowed=bool(corr<-.28))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache',type=Path,help='VSCO checkout or local source cache')
    parser.add_argument('--fetch',action='store_true',help='Download missing WAVs from the pinned tree')
    args=parser.parse_args()
    BANK.mkdir(exist_ok=True)
    manifest=BANK/'source.json'
    fingerprints={}
    if manifest.is_file():
        fingerprints={r['source_path']:r['source_sha256'] for r in json.loads(manifest.read_text())['recordings']}
    tree={}
    if args.fetch:
        data=json.load(urlopen(f'https://api.github.com/repos/{REPO}/git/trees/{REV}?recursive=1',timeout=30))
        if data['sha']!=REV or data.get('truncated'):raise ValueError('Expected the complete pinned tree.')
        tree={row['path']:row['sha'] for row in data['tree'] if row['type']=='blob'}
    report=dict(source=f'https://github.com/{REPO}',revision=REV,license='CC0-1.0',
                rate=SR,channels=2,bits=16,recordings=[])
    for kind,note,path in selection():
        src=source(path,args.cache,fingerprints,tree)
        x,info=convert(src,kind,note)
        dest=BANK/f'{kind}-{note}.wav'
        with wave.open(str(dest),'wb') as writer:
            writer.setparams((2,2,SR,0,'NONE','not compressed'))
            writer.writeframes(np.round(x*32768).astype('<i2').tobytes())
        report['recordings'].append(dict(voice=kind,midi=note,sample=dest.name,**info,
                                         source_path=path,source_sha256=sha(src),sha256=sha(dest)))
        print(kind,note,round(len(x)/SR,2),info['tuning_semitones'],round(rms(x[:6480]),3),
              round(rms(x[14400:84000]),3),round(np.max(abs(x)),2),flush=True)
    manifest.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    main()
