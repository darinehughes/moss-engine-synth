import json
from dataclasses import replace
from pathlib import Path
import struct
import tempfile
import unittest

from synth_workshop.jam_circles import jam_circle_presets
from synth_workshop.travelling_presets import travelling_presets
from synth_workshop.vst_preset import native_controls, export_vst_preset


class PluginExportTests(unittest.TestCase):
    def test_eighteen_native_programs_match(self):
        data = Path(__file__).resolve().parents[1] / 'native/vst3/programs.inc'
        programs = data.read_text(encoding='utf-8').splitlines()[2:]
        sounds = (*jam_circle_presets(), *travelling_presets())
        self.assertEqual(len(programs), len(sounds))
        for line, sound in zip(programs, sounds):
            name, encoded = line.strip()[2:-3].split(', {')
            self.assertEqual(json.loads(name), sound.name)
            actual = native_controls(sound.pipeline)
            self.assertEqual(len(actual), 20)
            self.assertEqual(tuple(map(float, encoded.split(','))), actual, sound.name)

    def test_export_container_and_limits(self):
        sound = travelling_presets()[3].pipeline
        sound = replace(sound, instrument=sound.instrument.changed(attack_ms=120),
                        duet=replace(sound.duet, enabled=False),
                        arp=replace(sound.arp, enabled=True, direction='Down', division='1/16'),
                        band=replace(sound.band, levels=(.5, 1., 1., 1., .25, 0.)))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'Test.vstpreset'
            export_vst_preset(path, sound)
            raw = path.read_bytes()
            with self.assertRaises(ValueError):
                export_vst_preset(path.with_suffix('.json'), sound)
        self.assertEqual(struct.unpack('<4sI32sQ',raw[:48]),
                         (b'VST3',1,b'A57C9341CE56422993484909548E3401',216))
        self.assertEqual(struct.unpack('<4sI4sQQ',raw[216:]),(b'List',1,b'Comp',48,168))
        self.assertEqual(raw[48:56], b'MESM'+bytes((2,20,0,0)))
        values = struct.unpack('<20d',raw[56:216])
        self.assertEqual(values[0],120)
        self.assertAlmostEqual(values[5],-27.0206,places=4)
        self.assertEqual(values[6:10],(16,2,0,1))
        self.assertEqual(values[12],0.)
        self.assertEqual(values[17],.17)
