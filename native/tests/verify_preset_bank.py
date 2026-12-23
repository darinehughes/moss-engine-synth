"""Export the live-band factory bank and load each file in the SDK test host."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from synth_workshop.jam_circles import jam_circle_presets
from synth_workshop.travelling_presets import travelling_presets
from synth_workshop.horizon_presets import horizon_presets
from synth_workshop.vst_preset import native_controls, export_vst_preset


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('host', type=Path)
    parser.add_argument('binary', type=Path, help='VST3 DLL inside Contents/x86_64-win')
    parser.add_argument('output', type=Path, help='New directory for the verified presets')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    report = {}
    with TemporaryDirectory() as tmp:
        for scene in (*jam_circle_presets(), *travelling_presets(), *horizon_presets()):
            path = args.output / (scene.name + '.vstpreset')
            values = native_controls(scene.pipeline)
            voice = values[6]
            hybrid = values[20] if len(values) == 21 else 0
            export_vst_preset(path, scene.pipeline)
            result = subprocess.run([args.host.resolve(), args.binary.resolve(), Path(tmp) / 'editor.png',
                                     path.resolve(), str(voice), str(hybrid)], timeout=25, capture_output=True,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
            if result.returncode or b'byte-identical' not in result.stdout:
                raise RuntimeError(f'Host verification failed for {scene.name}: {result.stdout} {result.stderr}')
            report[path.name] = {'voice': voice, 'hybrid': hybrid, 'sdk_roundtrip': True,
                                 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
    (args.output / 'verification.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
    print(f'{len(report)} VST3 presets exported and verified in the SDK host.')


if __name__ == '__main__':
    main()
