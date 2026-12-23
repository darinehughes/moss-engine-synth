"""Travelling players, tested without MIDI ports, audio output or screen access."""
from pathlib import Path
import hashlib
import json
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import numpy as np

from synth_workshop import travelling_voices
from synth_workshop.audio import write_midi
from synth_workshop.engine import hz, NoteEvent, SR
from synth_workshop.expanded_voices import expanded_voice
from synth_workshop.midi_runtime import MidiRuntime
from synth_workshop.pipeline import Pipeline
from synth_workshop.presets import factory
from synth_workshop.travelling_presets import travelling_presets


class TravellingPlayerTests(TestCase):
    def test_ten_leads_roundtrip_and_export_with_distinct_midi_programs(self):
        scenes = travelling_presets()
        self.assertEqual(len({s.name for s in scenes}), 10)
        self.assertEqual({s.pipeline.instrument.instrument for s in scenes}, set(travelling_voices.PLAYERS))
        with TemporaryDirectory() as folder:
            output = Path(folder)/'lead.mid'
            for scene in scenes:
                p = scene.pipeline
                self.assertEqual(Pipeline.from_dict(p.to_dict()),p)
                self.assertEqual(p.duet.meter,p.drums.meter)
                self.assertEqual(p.duet.key,scene.preview_note%12)
                self.assertTrue(p.duet.enabled and p.drums.grow and p.effects.enabled)
                self.assertGreater(p.effects.comp_mix,0)
                self.assertFalse(p.model['notes_seen'])
                kind = p.instrument.instrument
                write_midi(output,[NoteEvent(scene.preview_note)],kind,p.arp.bpm,meter=p.duet.meter)
                self.assertIn(bytes((0xc0,travelling_voices.PLAYERS[kind][3])),output.read_bytes())

    def test_recording_integrity_and_sounding_range(self):
        folder = Path(travelling_voices.__file__).with_name('samples')
        manifest = json.loads((folder/'source.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['license'],'CC0-1.0')
        self.assertEqual(len(manifest['recordings']),35)
        for record in manifest['recordings']:
            self.assertEqual(hashlib.sha256((folder/record['sample']).read_bytes()).hexdigest(),record['sha256'])
        t = np.arange(9600)/SR
        with patch('wave.open',side_effect=AssertionError('sample read during rendering')):
            for kind in ('pizz','harp'):
                for note in range(36,97):
                    root,_,samples = travelling_voices._STRINGS[kind][note-36]
                    self.assertLessEqual(abs(root-note),3)
                    self.assertFalse(samples.flags.writeable)
                    sound = expanded_voice(factory(kind),t,hz(note))
                    self.assertGreater(float(np.max(abs(sound[:1200]))),.03,(kind,note))
                    self.assertLess(float(np.max(abs(sound))),1.4,(kind,note))

    def test_touch_changes_timbre_before_velocity_gain(self):
        t = np.arange(12000)/SR
        for kind in travelling_voices.PLAYERS:
            p=factory(kind)
            soft=expanded_voice(p,t,hz(60),velocity=24)
            hard=expanded_voice(p,t,hz(60),velocity=120)
            # Removing gain must leave an audible spectral or envelope change.
            self.assertGreater(float(np.linalg.norm(soft/np.linalg.norm(soft)-hard/np.linalg.norm(hard))),.01,kind)

    def test_each_traveller_waits_for_a_note_before_starting_and_survives_panic(self):
        for scene in travelling_presets():
            p=scene.pipeline
            runtime=MidiRuntime(p.instrument)
            runtime.set_duet(p.duet)
            runtime.set_arp(p.arp)
            runtime.set_garden_pattern(p.drums)
            self.assertFalse(runtime.render(512).any())
            runtime.submit_message(0x90 | scene.preview_note<<8 | 93<<16)
            actual=runtime.render(4800)
            self.assertTrue(np.isfinite(actual).all())
            self.assertGreater(abs(actual).max(),.001,scene.name)
            self.assertTrue(runtime.duet.snapshot[0],scene.name)
            runtime.panic()
            self.assertFalse(runtime.render(512).any())
