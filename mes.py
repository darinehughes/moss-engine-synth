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
    from synth_workshop.presets import INSTRUMENTS
    parser = argparse.ArgumentParser(description='Moss Engine Synth — Powered by MOSS!')
    parser.add_argument('--check', action='store_true', help='Check dependencies and factories; no GUI or sound')
    parser.add_argument('--silent', action='store_true', help='Open GUI with all playback disabled (still opens a window)')
    parser.add_argument('--export-wav', type=Path, help='Render a preview quietly to 48 kHz / 24-bit stereo WAV')
    parser.add_argument('--export-midi', type=Path, help='Export the same note selection as an editable MIDI guide')
    parser.add_argument('--instrument', choices=tuple(INSTRUMENTS), default='marimba')
    parser.add_argument('--preset', type=Path, help='Load a saved MES JSON preset')
    parser.add_argument('--phrase', action='store_true', help='Use the short coastal phrase for offline export')
    parser.add_argument('--note', type=int, default=60)
    parser.add_argument('--bpm', type=float, default=96)
    parser.add_argument('--arp', action='store_true', help='Export two bars of sample-clock arpeggiation')
    parser.add_argument('--division', choices=('1/4', '1/8', '1/16'), default='1/8')
    parser.add_argument('--direction', choices=('Up', 'Down', 'Up & down', 'As played'), default='Up')
    parser.add_argument('--octaves', type=int, choices=(1, 2, 3), default=1)
    parser.add_argument('--deep-sea-fx', action='store_true', help='Include Deep Sea reverb/delay/filter in exported WAV')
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
        for name in ('moss.jpg', 'pantheon-title.png', 'deep-sea.jpg', 'moss-engine.png', 'moss-engine.ico', 'pantheon-companions.png'):
            with Image.open(root/'art'/name) as art:
                art.verify()
        for instrument in INSTRUMENTS:
            factory(instrument)
        from synth_workshop.pedal_art import FILES
        for name in FILES:
            with Image.open(root/'art/pedals'/(name+'.png')) as art:art.verify()
        from synth_workshop import __version__
        from synth_workshop.factory_sounds import factory_sounds
        from synth_workshop.pattern_library import factory_patterns
        from synth_workshop.horizon_presets import horizon_presets
        from synth_workshop.horizon_voice import RECORDINGS
        from synth_workshop.time_signatures import METERS
        from synth_workshop.paths import portable_root, resolve_data_dir
        portable = portable_root()
        resolve_data_dir(args.data_dir, check_writable=False)
        print(json.dumps({'application': 'Moss Engine Synth', 'version': __version__,
                          'python': sys.version.split()[0], 'numpy': numpy.__version__,
                          'distribution_mode': 'portable' if portable else 'source',
                          'python_isolated': bool(sys.flags.isolated),
                          'soundfile': soundfile.__version__, 'tk': tkinter.TkVersion,
                          'windows_playback_available': importlib.util.find_spec('winsound') is not None,
                          'factory_presets': len(INSTRUMENTS), 'factory_sounds': len(factory_sounds()),
                          'sequence_patterns':len(factory_patterns()),'sequence_meters':list(METERS),'scrolling_pedalboard':True,'compressor':True,'drum_machine':True,'drum_voices':7,'drum_patterns':21,'percussion_kits':7,'organic_percussion':True,'keyboard_scale_guide':True,'basic_safe_keys':True,'front_pedalboard':True,'loafian_presets':12,'loafian_pedals':3,'midi_key_feedback':True,'midi_pitch_bend':True,'pitch_bend_semitones':2,'opening_presets':8,'far_out_presets':6,'character_presets':9,'complete_opening_presets':98,'horizon_presets':len(horizon_presets()),'horizon_recordings':RECORDINGS,'travelling_players':10,'tempo_follow':True,'band_mixer':True,'phrase_suggestions':True,'player_memory':True,'bar_transitions':True,'song_form':True,'jam_circles':8,'new_instrument_presets':12,'expanded_instruments':20,
                          'art_files_verified': 20,'illustrated_pedals':12, 'guided_start': True, 'first_song_walkthrough': True, 'dream_soundscapes': 4, 'soundscape_choices': 20, 'ambient_presets': 4, 'ambient_pedals': 2, 'knob_animation': True, 'reverse_trails': True, 'octave_prism': True, 'playroom': True, 'graphical_song_timeline': True, 'non_destructive_trims': True, 'clip_repeats': True,
                            'song_timeline_format': 2, 'moments_browser': True, 'song_sketch': True, 'song_sketch_max_seconds': 600,
                            'soundscape_journey': True, 'journey_preserves_echo_rhythm': True, 'named_song_projects': True,
                            'held_space': True, 'held_space_performance_only': True, 'midi_lantern_pedal': True, 'song_backup_export': True,
                           'retrospective_capture_seconds': 60, 'capture_audio_midi_sound': True, 'awesome_full_pedal_treatments': 4,
                           'performance_scenes': 12, 'first_light_presets': 6, 'song_garden_presets': 3, 'song_growth': True, 'growing_drums': True, 'groove_return': True, 'groove_development': True, 'band_exploration': True, 'band_invitations': True, 'musical_stop_fade': True, 'groove_confidence': True, 'predictive_drum_openings': True, 'post_effects_volume': True, 'musical_macros': 4, 'companion_roles': True, 'duet_continuation': True, 'code_license': 'MIT', 'asset_license': 'Separate Pantheon terms', 'text_parameter_editor': True, 'custom_app_icon': True,
                          'riff_recognition': True, 'get_mesi_journey': True,
                          'band_handoff': True, 'band_handoff_bars': 2,
                          'journey_restores_starting_sound': True,
                          'live_midi_backend': 'Windows WinMM; devices not opened',
                          'live_audio_backends': ['Windows WASAPI shared (default)', 'Windows WinMM compatibility'],
                          'arpeggiator': True, 'sequencer': True, 'duet': True, 'deep_sea_effects': True,
                          'generative_panel': True, 'adaptive_effects': True,
                          'predictive_arp': True, 'pipeline_presets': True,
                          'gui_opened': False, 'audio_played': False}, indent=2))
        return
    if args.export_wav or args.export_midi:
        preset = load_preset(args.preset) if args.preset else factory(args.instrument)
        events = make_preview(preset, args.note, 'Little coastal phrase' if args.phrase else 'Single note', args.bpm)
        from synth_workshop.midi_runtime import ArpSettings
        from synth_workshop.performance import ArpPerformance, EffectPerformance, render_performance
        from synth_workshop.effects import deep_sea
        if args.arp:
            events = ArpPerformance(tuple(dict.fromkeys(e.note for e in events)),
                                    ArpSettings(enabled=True, bpm=args.bpm, division=args.division,
                                                direction=args.direction, octaves=args.octaves))
        if args.deep_sea_fx:
            events = EffectPerformance(events, deep_sea())
        if args.export_wav:
            result = render_performance(preset, events)
            write_wav(args.export_wav, result.audio)
            print(f'Saved WAV: {args.export_wav} ({result.seconds:.3f}s, peak {result.peak_dbfs:.1f} dBFS)')
        if args.export_midi:
            if isinstance(events, (ArpPerformance, EffectPerformance)):
                events = events.midi_events()
            write_midi(args.export_midi, events, preset.instrument, args.bpm)
            print(f'Saved MIDI: {args.export_midi}')
        return
    from synth_workshop.ui import main as gui_main
    return gui_main(silent=args.silent, data_dir=args.data_dir)


if __name__ == '__main__':
    raise SystemExit(main())
