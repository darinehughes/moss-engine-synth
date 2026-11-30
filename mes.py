"""MES entry point. Help, checks, and offline exports never open a window or play."""
import os
# Bound numerical thread pools before importing NumPy; set only in this process.
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
import argparse
from pathlib import Path
import json


def main():
    parser = argparse.ArgumentParser(description='Moss Engine Synth — Powered by MOSS!')
    parser.add_argument('--check', action='store_true', help='Check dependencies and factories; no GUI or sound')
    parser.add_argument('--silent', action='store_true', help='Open GUI with all playback disabled (still opens a window)')
    parser.add_argument('--export-wav', type=Path, help='Render a preview quietly to 48 kHz / 24-bit stereo WAV')
    parser.add_argument('--export-midi', type=Path, help='Export the same note selection as an editable MIDI guide')
    parser.add_argument('--instrument', choices=('marimba', 'key', 'glass', 'pad'), default='marimba')
    parser.add_argument('--preset', type=Path, help='Load a saved MES JSON preset')
    parser.add_argument('--phrase', action='store_true', help='Use the short coastal phrase for offline export')
    parser.add_argument('--note', type=int, default=60)
    parser.add_argument('--bpm', type=float, default=96)
    parser.add_argument('--data-dir', type=Path, help='Optional writable user-preset folder for the GUI')
    args = parser.parse_args()
    from synth_workshop.presets import factory, load_preset
    from synth_workshop.engine import render, make_preview
    from synth_workshop.audio import write_wav, write_midi
    if args.check:
        import importlib.util
        import sys
        import numpy
        import soundfile
        from PIL import Image
        import tkinter
        root = Path(__file__).resolve().parent
        for name in ('moss.jpg', 'pantheon-title.png'):
            with Image.open(root/'art'/name) as art:
                art.verify()
        for instrument in ('marimba', 'key', 'glass', 'pad'):
            factory(instrument)
        print(json.dumps({'application': 'Moss Engine Synth', 'version': '0.1.0',
                          'python': sys.version.split()[0], 'numpy': numpy.__version__,
                          'soundfile': soundfile.__version__, 'tk': tkinter.TkVersion,
                          'windows_playback_available': importlib.util.find_spec('winsound') is not None,
                          'factory_presets': 4, 'art_files_verified': 2,
                          'gui_opened': False, 'audio_played': False}, indent=2))
        return
    if args.export_wav or args.export_midi:
        preset = load_preset(args.preset) if args.preset else factory(args.instrument)
        events = make_preview(preset, args.note, 'Little coastal phrase' if args.phrase else 'Single note', args.bpm)
        if args.export_wav:
            result = render(preset, events)
            write_wav(args.export_wav, result.audio)
            print(f'Saved WAV: {args.export_wav} ({result.seconds:.3f}s, peak {result.peak_dbfs:.1f} dBFS)')
        if args.export_midi:
            write_midi(args.export_midi, events, preset.instrument, args.bpm)
            print(f'Saved MIDI: {args.export_midi}')
        return
    from synth_workshop.ui import main as gui_main
    gui_main(silent=args.silent, data_dir=args.data_dir)


if __name__ == '__main__':
    main()
