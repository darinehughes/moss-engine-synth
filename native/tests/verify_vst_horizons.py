"""Exercise eight exported hybrid sounds and a 0.2 preset on the actual DLL.

Run after compare_horizons.py, passing the native test host, x64 plugin binary
and the comparison output directory. No DAW, activation or devices are used.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[name]='1'
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from synth_workshop.travelling_presets import travelling_presets
from synth_workshop.vst_preset import export_vst_preset

host,dll,work=(Path(value).resolve(strict=True) for value in sys.argv[1:4])
external=json.loads((work/'horizon-comparison.json').read_text())['presets']
assert len(external)==8
old=next(s for s in travelling_presets() if s.pipeline.instrument.instrument=='handpan')
export_vst_preset(work/'handpan.vstpreset',old.pipeline)
legacy={'name':'handpan.vstpreset','voice':16,'hybrid':0}
report=[]
for index,item in enumerate([legacy,*external]):
    result=subprocess.run([str(host),str(dll),str(work/f'editor-{index}.png'),
                           str(work/item['name']),str(item['voice']),str(item['hybrid'])],
                          capture_output=True,text=True,timeout=20,
                          creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError((item,result.returncode,result.stdout,result.stderr))
    assert 'byte-identical' in result.stdout
    report.append(dict(item,processor_and_controller_verified=True,
                       sdk_save_load=True,prior_project_recalled=True,editor_cycles=2))
    print(item['name'],'passed',flush=True)
(work/'host-verification.json').write_text(json.dumps(report,indent=2)+'\n')
