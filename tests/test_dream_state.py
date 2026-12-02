from synth_workshop.fx_format import _LOAFIAN_DEFAULTS
from synth_workshop.fx_format import _PLAYFUL_DEFAULTS, _AMBIENT_DEFAULTS
"""Strict Dream FX migration using a frozen sound emitted by released MESI 0.26."""
from copy import deepcopy
from dataclasses import asdict, replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from synth_workshop.effects import FXSettings
from synth_workshop.fx_format import decode_effects, FX_FORMAT_VERSION
from synth_workshop.pipeline import Pipeline, load_pipeline, save_pipeline, PIPELINE_FORMAT_VERSION
from synth_workshop.compressor import DEFAULTS as COMP_DEFAULTS
from synth_workshop.fx_format import _PEDAL_DEFAULTS, _ATMOSPHERE_DEFAULTS, _STEREO_DEFAULTS

# Captured from the shipped 0.26.0 runtime, before reverse/prism existed.
LEGACY_13 = json.loads(r'''
{
  "kind": "mes-pipeline",
  "schema_version": 13,
  "name": "Lantern Keys",
  "routing": [
    "instrument",
    "room",
    "deep_sea"
  ],
  "instrument": {
    "name": "Coastal soft keys",
    "instrument": "key",
    "attack_ms": 18.0,
    "decay": 1.25,
    "brightness": 0.8,
    "mallet": 1.0,
    "room": 0.45,
    "output_db": -21,
    "schema_version": 1
  },
  "effects": {
    "enabled": true,
    "reverb": 0.24,
    "delay": 0.16,
    "delay_ms": 468.75,
    "feedback": 0.27,
    "tone_hz": 3800,
    "noise_cut_db": -75.0,
    "decay_seconds": 2.3,
    "stereo_spread": 0.35,
    "echo_pattern": "pingpong",
    "bloom": 0.0,
    "drift": 0.0,
    "mist": 0.0,
    "fuzz_mix": 0.0,
    "fuzz_drive": 0.35,
    "fuzz_tone_hz": 5000.0,
    "fuzz_level_db": -6.0,
    "tremolo_depth": 0.0,
    "tremolo_hz": 4.0,
    "tremolo_stereo": 0.0,
    "delay_right_ratio": 1.0,
    "delay_crossfeed": 0.0,
    "delay_duck": 0.0,
    "comp_mix": 0.0,
    "comp_threshold_db": -36.0,
    "comp_ratio": 3.0,
    "comp_attack_ms": 5.0,
    "comp_release_ms": 160.0,
    "comp_knee_db": 6.0,
    "comp_makeup_db": 0.0
  },
  "arp": {
    "enabled": false,
    "bpm": 96.0,
    "division": "1/8",
    "direction": "Up",
    "octaves": 1,
    "gate": 0.65,
    "latch": false
  },
  "generative": {
    "adaptive": false,
    "predictive": false,
    "predictive_fx": false,
    "fx_influence": 0.35,
    "arp_influence": 0.5,
    "surprise": 0.2,
    "freeze_learning": false,
    "lock_reverb": false,
    "lock_delay": false,
    "lock_tone": false,
    "lock_feedback": true,
    "seed": 731
  },
  "model": {
    "version": 2,
    "notes_seen": 0,
    "counts": [],
    "motifs": [],
    "context": null
  },
  "sequence": {
    "version": 2,
    "steps": [
      {
        "note": 60,
        "velocity": 72
      },
      {
        "note": null,
        "velocity": 72
      },
      {
        "note": 64,
        "velocity": 72
      },
      {
        "note": null,
        "velocity": 72
      },
      {
        "note": 67,
        "velocity": 72
      },
      {
        "note": null,
        "velocity": 72
      },
      {
        "note": 72,
        "velocity": 72
      },
      {
        "note": 67,
        "velocity": 72
      },
      {
        "note": 60,
        "velocity": 72
      },
      {
        "note": null,
        "velocity": 72
      },
      {
        "note": 63,
        "velocity": 72
      },
      {
        "note": null,
        "velocity": 72
      },
      {
        "note": 67,
        "velocity": 72
      },
      {
        "note": 70,
        "velocity": 72
      },
      {
        "note": 67,
        "velocity": 72
      },
      {
        "note": null,
        "velocity": 72
      }
    ],
    "division": "1/16",
    "gate": 0.65,
    "swing": 0.0,
    "meter": "4/4"
  },
  "duet": {
    "enabled": false,
    "instrument": "key",
    "key": 0,
    "scale": "Major pentatonic",
    "register": "Below",
    "density": 0.5,
    "adventure": 0.35,
    "output_db": -25.0,
    "seed": 1217,
    "mode": "Countermelody",
    "bass_db": -29.0,
    "follow": "My playing",
    "continuation": "Short reply",
    "behavior": "Together",
    "meter": "4/4"
  },
  "drums": {
    "version": 1,
    "tracks": [
      [
        85,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        85,
        0,
        0,
        0,
        0,
        0,
        0,
        0
      ],
      [
        0,
        0,
        0,
        0,
        85,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        85,
        0,
        0,
        0
      ],
      [
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0
      ],
      [
        85,
        0,
        85,
        0,
        85,
        0,
        85,
        0,
        85,
        0,
        85,
        0,
        85,
        0,
        85,
        0
      ],
      [
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0
      ],
      [
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0
      ],
      [
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0
      ]
    ],
    "meter": "4/4",
    "swing": 0.0,
    "level_db": -18.0,
    "muted": [
      false,
      false,
      false,
      false,
      false,
      false,
      false
    ]
  }
}
''')

def old_sound(version):
    data=deepcopy(LEGACY_13);data['schema_version']=version
    if version<11:data.pop('drums')
    if version<6:data.pop('duet')
    else:
        if version<13:
            data['duet'].pop('behavior');data['duet'].pop('meter')
        if version<12:data['duet'].pop('continuation')
        if version<=7:data['duet'].pop('follow')
        if version==6:
            data['duet'].pop('mode');data['duet'].pop('bass_db')
    if version<5:data.pop('sequence')
    if version<10:
        for key in COMP_DEFAULTS:data['effects'].pop(key)
    if version<4:
        for key in _PEDAL_DEFAULTS:data['effects'].pop(key)
    if version<3:
        for key in _ATMOSPHERE_DEFAULTS:data['effects'].pop(key)
        data['generative'].pop('predictive_fx')
    if version==1:
        for key in _STEREO_DEFAULTS:data['effects'].pop(key)
    return data


class DreamStateTests(unittest.TestCase):
    def test_released_v13_sound_loads_with_only_neutral_dream_fields_added(self):
        before=deepcopy(LEGACY_13)
        upgraded=Pipeline.from_dict(before)
        self.assertEqual(before,LEGACY_13)
        expected=deepcopy(before);expected['schema_version']=18;expected['output_gain_db']=0.;expected['drums']['version']=3;expected['drums']['kit']='Broken Choir';expected['drums']['grow']=False
        expected['effects'].update(reverse=0.,prism=0.,**_PLAYFUL_DEFAULTS,**(_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS))
        self.assertEqual(upgraded.to_dict(),expected)
        with TemporaryDirectory() as folder:
            path=Path(folder)/'original.json';path.write_text(json.dumps(before),encoding='utf-8')
            self.assertEqual(load_pipeline(path),upgraded)
            save_pipeline(path,upgraded)
            self.assertEqual(load_pipeline(path),upgraded)
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')),expected)

    def test_released_fx5_fields_roundtrip_without_touching_original_values(self):
        payload=deepcopy(LEGACY_13['effects']);before=deepcopy(payload)
        loaded=decode_effects(payload,5)
        self.assertEqual(payload,before)
        self.assertEqual(asdict(loaded),dict(before,reverse=0.,prism=0.,**_PLAYFUL_DEFAULTS,**(_AMBIENT_DEFAULTS | _LOAFIAN_DEFAULTS)))
        self.assertEqual(decode_effects(asdict(loaded),9),loaded)

    def test_all_legacy_pipeline_versions_load_with_dream_layers_off(self):
        for version in range(1,14):
            with self.subTest(version=version):
                old=old_sound(version);original=deepcopy(old)
                loaded=Pipeline.from_dict(old)
                self.assertEqual((loaded.effects.reverse,loaded.effects.prism),(0.,0.))
                self.assertEqual(old,original)
                self.assertEqual(Pipeline.from_dict(loaded.to_dict()),loaded)
                for key,value in old['effects'].items():
                    self.assertEqual(getattr(loaded.effects,key),value)

    def test_new_amounts_survive_complete_sound_and_fx_roundtrips(self):
        base=Pipeline.from_dict(LEGACY_13)
        fx=replace(base.effects,enabled=True,reverse=.78,prism=.43)
        sound=replace(base,effects=fx,name='Night Lens dream')
        with TemporaryDirectory() as folder:
            path=Path(folder)/'dream.json';save_pipeline(path,sound)
            self.assertEqual(load_pipeline(path),sound)
        self.assertEqual(decode_effects(asdict(fx),9),fx)
        self.assertEqual((FX_FORMAT_VERSION,PIPELINE_FORMAT_VERSION),(9,18))

    def test_legacy_schemas_reject_new_fields_even_when_they_are_zero(self):
        for version in range(1,14):
            for field in ('reverse','prism'):
                with self.subTest(version=version,field=field),self.assertRaises(ValueError):
                    old=old_sound(version);old['effects'][field]=0.
                    Pipeline.from_dict(old)
        for version in (1,2,3,4,5):
            source=old_sound(version if version<5 else 13)['effects']
            for field in ('reverse','prism'):
                with self.subTest(fx_version=version,field=field),self.assertRaises(ValueError):
                    decode_effects(dict(source,**{field:0.}),version)

    def test_current_schemas_reject_missing_and_unknown_dream_fields(self):
        current=replace(Pipeline.from_dict(LEGACY_13),effects=FXSettings(reverse=.7,prism=.6)).to_dict()
        for field in ('reverse','prism'):
            bad=deepcopy(current);bad['effects'].pop(field)
            with self.subTest(field=field),self.assertRaises(ValueError):Pipeline.from_dict(bad)
            with self.subTest(fx_field=field),self.assertRaises(ValueError):decode_effects(bad['effects'],9)
        bad=deepcopy(current);bad['effects']['dream_extra']=0
        with self.assertRaises(ValueError):Pipeline.from_dict(bad)
        with self.assertRaises(ValueError):decode_effects(bad['effects'],9)
        for version in (True,19,'14'):
            with self.subTest(version=version),self.assertRaises(ValueError):
                Pipeline.from_dict(dict(current,schema_version=version))
        for version in (True,10,'6'):
            with self.subTest(fx_version=version),self.assertRaises(ValueError):
                decode_effects(current['effects'],version)

    def test_new_fx_amounts_validate_values_after_schema_validation(self):
        current=asdict(FXSettings())
        self.assertEqual(decode_effects(current,9),FXSettings())
        for field in ('reverse','prism'):
            for value in (-.01,1.01,True,float('nan'),float('inf'),None,'0.5'):
                with self.subTest(field=field,value=value),self.assertRaises(ValueError):
                    decode_effects(dict(current,**{field:value}),9)


if __name__=='__main__':
    unittest.main()
