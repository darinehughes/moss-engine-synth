"""Organic kit recall, articulation, capture and safe live switching; no devices."""
from unittest import TestCase
from unittest.mock import Mock,patch
from dataclasses import replace
from tempfile import TemporaryDirectory
from pathlib import Path
import numpy as np
from synth_workshop.drums import DrumPattern,DrumBank,DrumMachine,kit_voices,drum_patterns
from synth_workshop.organic_percussion import KITS,organic_samples
from synth_workshop.drum_midi import write_drum_midi
from synth_workshop.song_garden_presets import song_garden_presets
from synth_workshop.ambient_presets import ambient_presets
from synth_workshop.pipeline import Pipeline


class OrganicTests(TestCase):
    def test_prepared_articulations_are_distinct_finite_bounded_and_immutable(self):
        for kit in KITS[1:]:
            self.assertEqual(len(set(v[2] for v in kit_voices(kit))),7)
            for lane in organic_samples(kit):
                self.assertEqual(len({s.tobytes() for s in lane}),4)
                for s in lane:
                    self.assertTrue(np.isfinite(s).all());self.assertFalse(s.flags.writeable)
                    self.assertEqual(s[0],0);self.assertEqual(s[-1],0)
                    self.assertLess(abs(s).max(),.401)

    def test_kit_changes_keep_old_tails_and_never_synthesize_on_audio_owner(self):
        a,b=DrumBank(),DrumBank()
        a.hit(6,90);b.hit(6,90);a.render(1000);b.render(1000)
        with patch('synth_workshop.drums.organic_samples',side_effect=AssertionError('No synthesis during playback')):
            b.configure_mix(DrumPattern(kit='Voyager Shells'))
            np.testing.assert_array_equal(a.render(8000),b.render(8000))
            b.hit(1,90);self.assertTrue(b.render(480).any())
        b.panic();self.assertFalse(b.render(480).any())

    def test_round_robin_and_capture_pitches_follow_the_selected_kit(self):
        for kit in KITS[1:]:
            bank=DrumBank();bank.configure_mix(DrumPattern(kit=kit));bank.capture=Mock()
            waves=[]
            for _ in range(5):bank.hit(3,90);waves.append(bank.render(12000))
            self.assertFalse(np.array_equal(waves[0],waves[1]));np.testing.assert_array_equal(waves[0],waves[4])
            self.assertTrue(all(c.args[4]==kit_voices(kit)[3][2] for c in bank.capture.event.call_args_list))
            bank.panic();bank.hit(3,90);np.testing.assert_array_equal(waves[0],bank.render(12000))

    def test_saved_kits_and_legacy_state_recall_without_replacing_the_groove(self):
        for version in (1,2):
            old=DrumPattern(grow=version==2).to_dict();old['version']=version;old.pop('kit')
            if version==1:old.pop('grow')
            self.assertEqual(DrumPattern.from_dict(old),DrumPattern(grow=version==2))
        for bad in ('unknown',None,1,True):
            with self.assertRaises(ValueError):DrumPattern(kit=bad)
        for scene in song_garden_presets()+ambient_presets():
            self.assertEqual(Pipeline.from_dict(scene.pipeline.to_dict()),scene.pipeline)
        self.assertEqual([p.pipeline.drums.kit for p in song_garden_presets()],list(KITS[:3]))
        original=DrumPattern();changed=replace(original,kit=KITS[1]);self.assertEqual(changed.tracks,original.tracks)
        old=changed.to_dict();old['version']=2
        with self.assertRaises(ValueError):DrumPattern.from_dict(old)
        current=changed.to_dict();current.pop('kit')
        with self.assertRaises(ValueError):DrumPattern.from_dict(current)

    def test_channel_ten_exports_match_organic_pad_roles(self):
        with TemporaryDirectory() as folder:
            for kit in KITS[1:]:
                pattern=DrumPattern(kit=kit);path=Path(folder)/'kit.mid'
                write_drum_midi(path,pattern,96);data=path.read_bytes()
                for lane in (0,1,3):self.assertIn(bytes((0x99,kit_voices(kit)[lane][2],85)),data)
                self.assertIn(kit.encode(),data)
