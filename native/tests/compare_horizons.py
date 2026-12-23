"""Compare VST3 hybrid DSP with the standalone and export host test fixtures."""
from pathlib import Path
import json
import os
import subprocess
import sys
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[name]='1'

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from synth_workshop.horizon_presets import horizon_presets
from synth_workshop.realtime import RealtimeSynth
from synth_workshop.presets import factory
from synth_workshop.vst_preset import export_vst_preset, native_controls

work=Path(sys.argv[2]).resolve()
work.mkdir(parents=True,exist_ok=True)
path=work/'horizons.f32'
subprocess.run([sys.argv[1],'--horizons',str(path)],check=True,timeout=45)
track=np.fromfile(path,dtype='<f4').reshape(-1,2)
report={'sample_rate':48000,'room':0,'echo':0,'probes':[],'presets':[]}
offset=0
for number,scene in enumerate(horizon_presets(),1):
    p=scene.pipeline
    values=native_controls(p)
    name=f'horizon-{number}.vstpreset'
    export_vst_preset(work/name,p)
    report['presets'].append({'name':name,'voice':values[6],'hybrid':values[-1]})
    if number>4:
        continue
    patch=p.instrument.changed(room=0)
    for pitch,velocity,frames in ((60,72,384000),(36,35,24000),(96,117,24000),
                                   (53,117,24000),(54,117,24000),(90,117,24000),(91,117,24000)):
        synth=RealtimeSynth(patch)
        synth.note_on(pitch,velocity,3)
        parts=[]
        events={96000:patch.changed(mallet=0),144000:patch.changed(mallet=2),
                192000:patch,264000:factory().changed(mallet=0,room=0,output_db=patch.output_db)}
        i=0
        for end in sorted({n for n in events if n<frames}|{frames}):
            while i<end:
                size=min(257,end-i)
                parts.append(synth.render(size))
                i+=size
            if end in events:synth.set_preset(events[end])
        expected=np.concatenate(parts)
        sample=track[offset:offset+frames];offset+=frames
        diff=sample.astype(np.float64)-expected
        result={'voice':patch.instrument,'note':pitch,'velocity':velocity,'frames':frames,
                'maximum_error':float(np.max(np.abs(diff))),'rms_error':float(np.sqrt(np.mean(diff**2)))}
        report['probes'].append(result)
        print(result)
assert len(track)==offset
(work/'horizon-comparison.json').write_text(json.dumps(report,indent=2)+'\n')
assert all(item['maximum_error']<1e-5 and item['rms_error']<1e-6 for item in report['probes'])
