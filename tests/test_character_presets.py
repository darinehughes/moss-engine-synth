"""Complete character racks, compatible recall, and playable preview registers."""
from unittest import TestCase
from dataclasses import asdict
from synth_workshop.character_presets import character_presets
from synth_workshop.song_garden_presets import song_garden_presets,DEFAULT_GARDEN
from synth_workshop.opening_collection import opening_presets
from synth_workshop.far_out_presets import far_out_presets
from synth_workshop.ambient_presets import ambient_presets
from synth_workshop.first_light import first_light_presets
from synth_workshop.performance_scenes import performance_scenes
from synth_workshop.pipeline import Pipeline
from synth_workshop.keyboard_guide import scale_notes
from synth_workshop.time_signatures import checked_meter


class CharacterPresetTests(TestCase):
    def test_nine_complete_racks_roundtrip_without_losing_harmony_or_rhythm(self):
        scenes=character_presets();self.assertEqual(len(scenes),9)
        for scene in scenes:
            p=scene.pipeline
            self.assertEqual(Pipeline.from_dict(p.to_dict()),p)
            self.assertTrue(p.duet.enabled and p.drums.grow and p.effects.enabled)
            self.assertFalse(p.arp.enabled);self.assertEqual(p.duet.behavior,'Grow a song')
            self.assertEqual(p.duet.continuation,'Until Stop')
            self.assertEqual(p.drums.meter,p.duet.meter);self.assertEqual(p.sequence.meter,p.duet.meter)
            self.assertEqual(len(p.sequence.steps),checked_meter(p.duet.meter).steps)
            self.assertEqual(scene.preview_note,p.sequence.steps[0].note)
            self.assertIn(scene.preview_note%12,scale_notes(p.duet))
            self.assertTrue(48<=scene.preview_note<=84)
            self.assertGreater(p.effects.comp_mix,0);self.assertEqual(p.output_gain_db,12)

    def test_new_names_add_to_all_39_existing_scenes_without_mutating_the_opener(self):
        old=song_garden_presets()+opening_presets()+far_out_presets()+ambient_presets()+first_light_presets()+performance_scenes()
        before=[p.pipeline.to_dict() for p in old]
        new=character_presets()
        self.assertEqual(len(old),39);self.assertEqual(len({p.name for p in old+new}),48)
        self.assertEqual(before,[p.pipeline.to_dict() for p in old])
        self.assertEqual(song_garden_presets()[0].name,DEFAULT_GARDEN)
        self.assertTrue(all(p.preview_note is None for p in old))
        self.assertEqual([p.name for p in new[:3]],["Hazel's Hearthy Harpsichord","Cora's Contrabassoon","Kali's Krunchy Kalimba"])

    def test_voice_racks_and_registers_are_distinct(self):
        scenes=character_presets()
        self.assertEqual(len({s.pipeline.instrument.instrument for s in scenes}),6)
        self.assertEqual(len({tuple(asdict(s.pipeline.effects).values()) for s in scenes}),9)
        self.assertEqual({s.pipeline.duet.meter for s in scenes},{'3/4','4/4','5/4','6/8','7/8'})
        self.assertEqual(scenes[1].pipeline.instrument.instrument,'reed')
        self.assertLess(scenes[1].preview_note,60)
        self.assertGreater(scenes[3].preview_note,72)
