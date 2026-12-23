"""Verify the attack and first half second of all dry native voices at 48 kHz."""
from pathlib import Path
import os,sys,subprocess,json
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[name]='1'
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from synth_workshop.presets import factory
from synth_workshop.realtime import RealtimeSynth
voices=('marimba','key','glass','pad','pluck','bass','reed','tine','organ','choir',
        'bowed','brass','pulse','nylon','electric','sitar','handpan','kalimba','sax',
        'flute','harmonica','harp','pizz')
work=Path(sys.argv[2]).resolve()
work.mkdir(parents=True,exist_ok=True)
audio=work/'session.f32'
subprocess.run([sys.argv[1],str(audio)], timeout=25, check=True)
actual=np.fromfile(audio,dtype='<f4').reshape(len(voices),24000)
report={'rate':48000,'frames':24000,'pitch':60,'velocity':72,'attack_ms':7,'room':0,'voices':{}}
for name,track in zip(voices,actual):
    synth=RealtimeSynth(factory(name).changed(room=0,attack_ms=7))
    synth.note_on(60,72)
    reference=np.concatenate([synth.render(min(257,24000-i)) for i in range(0,24000,257)])[:,0]
    error=reference.astype(np.float64)-track
    values={'maximum_error':float(np.max(np.abs(error))),'rms_error':float(np.sqrt(np.mean(error**2)))}
    report['voices'][name]=values
    print(name,values)
(work/'voice-comparison.json').write_text(json.dumps(report,indent=2)+'\n')
assert all(m['maximum_error']<.00005 and m['rms_error']<.00001 for m in report['voices'].values())
