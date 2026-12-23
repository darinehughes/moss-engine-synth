"""Acoustic zone, keyboard and stereo playback contracts, entirely offline."""
import hashlib
import json
import math
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

import numpy as np

from synth_workshop.audio import write_midi
from synth_workshop.engine import NoteEvent, PEAK_CEILING, SR, render
from synth_workshop.horizon_voice import HORIZONS, _DIRECTORY, _ZONES, _read
from synth_workshop.horizon_presets import horizon_presets
from synth_workshop.performance_scenes import shape_sound
from synth_workshop.pipeline import Pipeline
from synth_workshop.presets import factory
from synth_workshop.realtime import RealtimeSynth
from synth_workshop.vst_preset import export_vst_preset, native_controls


def play(synth, count, size):
    return np.concatenate([synth.render(min(size,count-start)) for start in range(0,count,size)])


class HorizonsTests(unittest.TestCase):
    def test_all_sources_and_sustain_seams(self):
        data = json.loads((_DIRECTORY/'source.json').read_text(encoding='utf8'))
        self.assertEqual(data['license'], 'CC0-1.0')
        self.assertEqual(len(data['recordings']), 75)
        loops = 0
        for rec in data['recordings']:
            path = _DIRECTORY / rec['sample']
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), rec['sha256'])
            with wave.open(str(path),'rb') as src:
                self.assertEqual(src.getparams()[:3], (2,2,SR))
                frames = np.frombuffer(src.readframes(src.getnframes()), '<i2').reshape(-1,2)
            self.assertTrue((frames[:,0] != frames[:,1]).any())
            rate, start, end, pcm = _ZONES[rec['voice'], rec['midi']]
            self.assertFalse(pcm.flags.writeable)
            self.assertEqual((start,end), (rec['start'],rec['end']))
            if not end:
                np.testing.assert_array_equal(frames[-1], [0,0])
                continue
            loops += 1
            self.assertGreater(end-start, SR*2)
            np.testing.assert_array_equal(frames[end],frames[start])
            clock = (end+np.array([-.25,0,.25]))/rate
            actual = np.stack(_read(rec['voice'], rec['midi'], clock))
            expected = np.column_stack((.25*pcm[:,end-1]+.75*pcm[:,start],
                                        pcm[:,start], .75*pcm[:,start]+.25*pcm[:,start+1]))
            np.testing.assert_allclose(actual, expected, atol=1e-7)
        self.assertEqual(loops,45)

    def test_unbroken_chromatic_register_and_consistent_tuning(self):
        recordings = json.loads((_DIRECTORY/'source.json').read_text(encoding='utf8'))['recordings']
        for bank in ('felt','hammer','bow','pipe','air'):
            raw = {r['midi']:r for r in recordings if r['voice']==bank}
            for note in range(24,109):
                rate, _, _, pcm = _ZONES[bank,note]
                root = next(n for n in raw if _ZONES[bank,n][3] is pcm)
                pitch = root+raw[root]['tuning_semitones']+12*math.log2(rate/SR)
                self.assertAlmostEqual(pitch, note, places=7)

    def test_wide_dry_output_matches_offline_and_is_block_invariant(self):
        for name in HORIZONS:
            p = factory(name).changed(room=0)
            x, y = RealtimeSynth(p), RealtimeSynth(p)
            for s in (x,y):s.note_on(60,78)
            with patch('wave.open',side_effect=AssertionError('No file access during playback')):
                a = play(x,18000,127)
                b = play(y,18000,1024)
                c = render(p,[NoteEvent(60,duration=1.,velocity=78)]).audio[:18000]
            np.testing.assert_array_equal(a,b,err_msg=name)
            np.testing.assert_allclose(a,c,atol=3e-8,err_msg=name)
            self.assertGreater(float(np.max(abs(a[:,0]-a[:,1]))), .001, name)

    def test_continuous_blend_bend_sustain_and_panic(self):
        for name in HORIZONS:
            p=factory(name).changed(room=0,mallet=0)
            a,b = RealtimeSynth(p),RealtimeSynth(p)
            for s in (a,b):
                s.note_on(60,82,3)
                s.render(4800)
                s.sustain(3,True)
                s.note_off(60,3)
                s.pitch_bend(16383,3)
                s.set_preset(p.changed(mallet=2))
            left,right = play(a,7300,117),play(b,7300,960)
            np.testing.assert_allclose(left,right,atol=2e-7,err_msg=name)
            self.assertAlmostEqual(a._voices[0].morph,2.)
            self.assertEqual(a.active_voice_count,1)
            self.assertLess(float(np.max(abs(np.diff(left,axis=0)))), .065)
            a.sustain(3,False)
            self.assertFalse(play(a,2*SR,4096)[-100:].any())
            b.panic()
            self.assertFalse(b.render(256).any())

    def test_new_programs_preserve_pipeline_blend_and_export_midi_and_vst(self):
        sounds=horizon_presets()
        self.assertEqual(len({s.name for s in sounds}),8)
        self.assertTrue(all(not s.pipeline.duet.enabled for s in sounds[:5]))
        self.assertTrue(all(s.pipeline.duet.enabled for s in sounds[5:]))
        native = Path(__file__).resolve().parents[1]/'native/vst3/horizon_programs.inc'
        rows=native.read_text(encoding='utf8').splitlines()[1:]
        with TemporaryDirectory() as d:
            for i,scene in enumerate(sounds):
                p=scene.pipeline
                self.assertEqual(Pipeline.from_dict(p.to_dict()),p)
                voice=shape_sound(p.instrument,p.effects,p.duet,'Tone',.8)[0]
                self.assertEqual(voice.mallet,p.instrument.mallet)
                path=Path(d)/'check.vstpreset'
                export_vst_preset(path,p)
                raw=path.read_bytes()
                self.assertEqual(raw[48:56],b'MESM'+bytes((3,21,0,0)))
                self.assertEqual(struct.unpack('<21d',raw[56:224]),native_controls(p))
                if i<4:
                    name,values=rows[i].strip()[2:-3].split(', {')
                    self.assertEqual(json.loads(name),scene.name)
                    self.assertEqual(tuple(map(float,values.split(','))),native_controls(p))
                mid=path.with_suffix('.mid')
                write_midi(mid,[NoteEvent(60)],p.instrument.instrument)
                self.assertTrue(mid.read_bytes().startswith(b'MThd'))

    def test_piano_dynamics_are_different_recordings(self):
        p=factory('tideglass').changed(room=0,mallet=0)
        def press(velocity):
            s=RealtimeSynth(p)
            s.note_on(60,velocity)
            return s.render(16000).mean(axis=1)/velocity
        quiet,firm=press(36),press(118)
        self.assertLess(abs(np.corrcoef(quiet,firm)[0,1]),.95)

    def test_extreme_notes_and_long_sustains_are_safe(self):
        for kind in HORIZONS:
            s=RealtimeSynth(factory(kind).changed(mallet=2,brightness=2,attack_ms=1,output_db=-6))
            for note in (36,53,54,60,90,91,96):s.note_on(note,127)
            for v in s._voices:v.age=125*SR
            s.pitch_bend(16383)
            a=s.render(4096)
            self.assertTrue(np.isfinite(a).all() and a.any())
            self.assertLessEqual(float(abs(a).max()),PEAK_CEILING)
