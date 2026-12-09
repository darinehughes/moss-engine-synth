from unittest import TestCase
from unittest.mock import patch
from dataclasses import replace
import numpy as np
from synth_workshop.opening_collection import opening_presets
from synth_workshop.far_out_presets import far_out_presets
from synth_workshop.pipeline import Pipeline
from synth_workshop.drums import DrumBank,drum_patterns
from synth_workshop.organic_percussion import KITS
from synth_workshop.song_garden_presets import song_garden_presets,DEFAULT_GARDEN
from synth_workshop.time_signatures import checked_meter


class OpeningCollectionTests(TestCase):
    def test_far_out_bank_adds_six_distinct_complete_performances(self):
        scenes=far_out_presets();self.assertEqual(len({s.name for s in scenes}),6)
        self.assertFalse({s.name for s in scenes}&{s.name for s in opening_presets()})
        self.assertEqual(len({s.pipeline.instrument.instrument for s in scenes}),5)
        self.assertIn('7/8',{s.pipeline.duet.meter for s in scenes})
        self.assertGreater(max(s.pipeline.arp.bpm for s in scenes)-min(s.pipeline.arp.bpm for s in scenes),60)
        for scene in scenes:
            p=scene.pipeline
            self.assertEqual(Pipeline.from_dict(p.to_dict()),p)
            self.assertTrue(p.drums.grow and p.duet.enabled and p.effects.enabled)
            self.assertEqual(p.duet.continuation,'Until Stop')
            self.assertEqual(p.duet.meter,p.drums.meter);self.assertEqual(p.sequence.meter,p.duet.meter)
            self.assertEqual(p.sequence.steps[0].note%12,p.duet.key)
        self.assertGreater(scenes[0].pipeline.effects.ring_mix,.5)
        self.assertGreater(scenes[1].pipeline.effects.fuzz_mix,.7)
        self.assertGreater(scenes[2].pipeline.effects.feedback,.7)
        self.assertEqual(scenes[3].pipeline.effects.reverse,1.)
        self.assertEqual(scenes[4].pipeline.effects.cathedral_mix,1.)
        self.assertGreater(scenes[5].pipeline.effects.tremolo_depth,.8)

    def test_complete_racks_roundtrip_and_meters_match(self):
        scenes=opening_presets();self.assertEqual(len({s.name for s in scenes}),8)
        self.assertEqual(len({s.pipeline.instrument.instrument for s in scenes}),6)
        self.assertEqual({s.pipeline.duet.meter for s in scenes},{'3/4','4/4','5/4','6/8'})
        for scene in scenes:
            p=scene.pipeline
            self.assertEqual(Pipeline.from_dict(p.to_dict()),p)
            self.assertTrue(p.duet.enabled and p.drums.grow and p.effects.enabled)
            self.assertEqual(p.duet.behavior,'Grow a song');self.assertEqual(p.duet.continuation,'Until Stop')
            self.assertEqual(p.sequence.meter,p.duet.meter);self.assertEqual(p.drums.meter,p.duet.meter)
            self.assertEqual(len(p.sequence.steps),checked_meter(p.duet.meter).steps)
            self.assertEqual(p.sequence.steps[0].note%12,p.duet.key)
            self.assertGreater(p.effects.cathedral_mix,0);self.assertGreater(p.effects.lantern_mix,0)

    def test_original_opener_stays_first_and_new_rhythms_use_all_new_kits(self):
        self.assertEqual(song_garden_presets()[0].name,DEFAULT_GARDEN)
        patterns=drum_patterns();self.assertEqual(len(patterns),21)
        kit_showcases=("Bram's Circle / 6/8",'Moss Velvet / 3/4','Unlit Procession / 5/4','Lens Machines / 4/4')
        self.assertEqual({patterns[name].kit for name in kit_showcases},set(KITS[3:]))
        self.assertEqual(len(KITS),7)

    def test_new_kit_streams_are_block_invariant_and_switch_without_synthesis(self):
        for kit in KITS[3:]:
            pattern=next(p for p in drum_patterns().values() if p.kit==kit)
            a,b=DrumBank(),DrumBank()
            with patch('synth_workshop.drums.organic_samples',side_effect=AssertionError('No synthesis in playback')):
                a.configure_mix(pattern);b.configure_mix(pattern)
                for lane in range(7):a.hit(lane,80);b.hit(lane,80)
                whole=a.render(48000)
                split=np.concatenate([b.render(n) for n in (31,127,512,43330,4000)])
            np.testing.assert_array_equal(whole,split)
            self.assertTrue(np.isfinite(whole).all());self.assertGreater(abs(whole).max(),0)
