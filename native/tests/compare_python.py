"""Compare quiet native float fixtures with the existing Python marimba DSP.

Usage: python compare_python.py PATH_TO_TEST_EXE WORK_DIRECTORY
This invokes the console fixture writer, not a plug-in, player, or audio device.
"""
import os
for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[variable] = '1'

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np

APPLICATION = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(APPLICATION))
from synth_workshop.presets import factory
from synth_workshop.realtime import RealtimeSynth


def main():
    executable = Path(sys.argv[1]).resolve(strict=True)
    work = Path(sys.argv[2]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    report = {'sample_rate': 48000, 'frames_per_case': 24000, 'velocity': 72,
              'max_abs_tolerance': 2e-7, 'rms_tolerance': 2e-8, 'cases': [],
              'executable_sha256': hashlib.sha256(executable.read_bytes()).hexdigest()}
    start = time.perf_counter()
    for note, room in ((36, 1), (60, 0), (60, 1), (96, 1)):
        destination = work / f'native-{note}-room{room}.f32'
        subprocess.run([str(executable), '--fixture', str(destination), str(note),
                        '24000', '48000', str(room)], check=True, timeout=10)
        actual = np.fromfile(destination, dtype='<f4').reshape(-1, 2)
        synth = RealtimeSynth(factory().changed(room=room))
        synth.note_on(note, 72)
        expected = np.concatenate([synth.render(min(257, 24000-start)) for start in range(0, 24000, 257)])
        delta = actual.astype(np.float64) - expected.astype(np.float64)
        maximum = float(np.max(np.abs(delta)))
        rms = float(np.sqrt(np.mean(delta * delta)))
        assert actual.shape == (24000, 2) and np.isfinite(actual).all()
        assert maximum <= report['max_abs_tolerance'], (note, room, maximum)
        assert rms <= report['rms_tolerance'], (note, room, rms)
        report['cases'].append({'note': note, 'room': room, 'max_abs_error': maximum,
                                'rms_error': rms, 'native_peak': float(np.max(np.abs(actual)))})
    report['wall_seconds'] = time.perf_counter() - start
    report['claim'] = 'Numerically matched within stated tolerances; native/Python sample-exact equivalence is not claimed.'
    (work / 'comparison.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
