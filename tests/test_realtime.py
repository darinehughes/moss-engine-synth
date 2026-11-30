"""Pure block-render tests: no audio device, MIDI port, or Tk window is opened."""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
import unittest
import numpy as np

from synth_workshop.engine import SR, PEAK_CEILING, render_voice, NoteEvent
from synth_workshop.presets import factory
from synth_workshop.realtime import RealtimeSynth


def render_length(synth, frames, block=512):
    return np.concatenate([synth.render(min(block, frames-start))
                           for start in range(0, frames, block)], axis=0)


class RealtimeTests(unittest.TestCase):
    def test_factory_marimba_early_samples_and_velocity(self):
        preset = factory().changed(room=0)
        synth = RealtimeSynth(preset)
        synth.note_on(60, 72)
        actual = render_length(synth, SR//2)
        source = render_voice(preset, NoteEvent(60))[:SR//2]
        expected = source*(72/127)*10**(-3/20)*10**(-18/20)*np.sqrt(.5)
        np.testing.assert_allclose(actual[:, 0], expected, atol=2e-8, rtol=2e-6)
        np.testing.assert_array_equal(actual[:, 0], actual[:, 1])
        loud = RealtimeSynth(preset)
        loud.note_on(60, 127)
        np.testing.assert_allclose(render_length(loud, SR//2) * (72/127), actual, atol=2e-8)

    def test_partition_invariance_with_room_tail(self):
        for kind in ('marimba', 'key', 'glass', 'pad'):
            a, b = RealtimeSynth(factory(kind)), RealtimeSynth(factory(kind))
            a.note_on(60, 90)
            b.note_on(60, 90)
            first = render_length(a, SR*2, 127)
            second = render_length(b, SR*2, 1024)
            np.testing.assert_allclose(first, second, atol=1e-8, rtol=1e-6, err_msg=kind)

    def test_note_off_release_and_channel_sustain(self):
        synth = RealtimeSynth(factory('pad').changed(room=0))
        synth.note_on(60, 100, 1)
        synth.sustain(1, True)
        synth.note_off(60, 1)
        render_length(synth, SR*2)
        self.assertEqual(synth.active_voice_count, 1)
        synth.sustain(0, False)
        self.assertEqual(synth.active_voice_count, 1)
        synth.sustain(1, False)
        tail = render_length(synth, SR*2)
        self.assertGreater(np.max(np.abs(tail[:1000])), 0)
        self.assertEqual(synth.active_voice_count, 0)
        self.assertTrue(np.all(tail[-100:] == 0))

    def test_retrigger_zero_velocity_and_malformed_notes(self):
        synth = RealtimeSynth(factory().changed(room=0))
        synth.note_on(60, 100)
        synth.render(100)
        synth.note_on(60, 80)
        self.assertEqual(synth.active_voice_count, 2)
        synth.note_on(60, 0)
        render_length(synth, SR)
        self.assertEqual(synth.active_voice_count, 0)
        for note, velocity, channel in ((35, 100, 0), (97, 100, 0), (60, 128, 0),
                                        (60, 100, 16), (True, 100, 0), (60, 3.5, 0)):
            synth.note_on(note, velocity, channel)
        self.assertEqual(synth.active_voice_count, 0)

    def test_polyphony_steals_with_bounded_count_and_cancelable_pending_note(self):
        synth = RealtimeSynth(factory('pad'), max_voices=2)
        synth.note_on(60, 80)
        synth.note_on(64, 80)
        synth.render(512)
        synth.note_on(67, 100)
        self.assertEqual(synth.active_voice_count, 2)
        synth.note_off(67)
        synth.render(512)
        self.assertEqual(synth.active_voice_count, 1)
        for note in range(36, 97):
            synth.note_on(note, 127)
            synth.render(256)
            self.assertLessEqual(synth.active_voice_count, 2)

    def test_panic_clears_voices_sustain_and_room(self):
        synth = RealtimeSynth()
        synth.note_on(60, 100)
        synth.sustain(0, True)
        render_length(synth, SR//4)
        synth.panic()
        self.assertEqual(synth.active_voice_count, 0)
        self.assertTrue(np.all(render_length(synth, SR*2) == 0))
        synth.note_on(60, 100)
        synth.note_off(60)
        render_length(synth, SR)
        self.assertEqual(synth.active_voice_count, 0)

    def test_finished_wood_room_does_not_replay_old_note_after_ring_wrap(self):
        synth = RealtimeSynth(factory())
        synth.note_on(60, 127)
        synth.render(1024)
        synth.note_off(60)
        render_length(synth, SR-1024)
        self.assertEqual(synth.active_voice_count, 0)
        # The shared room ring spans the longest non-wood tap (1.413 s).
        # Start the next note where its first wood tap would encounter the old
        # C4's attack if the now-inactive bus retained its expired samples.
        gap = round(1.413*SR)+1-SR+round(.071*SR)
        render_length(synth, gap)
        synth.note_on(72, 30)
        actual = synth.render(512)
        fresh = RealtimeSynth(factory())
        fresh.note_on(72, 30)
        np.testing.assert_array_equal(actual, fresh.render(512))

    def test_channel_all_sound_off_preserves_other_channel(self):
        synth = RealtimeSynth(factory('pad'))
        synth.note_on(60, 100, 0)
        synth.note_on(67, 100, 1)
        synth.render(512)
        synth.all_notes_off(0, immediate=True)
        self.assertEqual(synth.active_voice_count, 1)
        self.assertGreater(np.max(np.abs(render_length(synth, SR))), 0)
        synth.all_notes_off(immediate=True)
        self.assertTrue(np.all(synth.render(512) == 0))

    def test_live_output_and_room_changes_are_smoothed_and_finite(self):
        synth = RealtimeSynth(factory('pad').changed(attack_ms=1))
        synth.note_on(60, 100)
        synth.render(512)
        before = synth._gain
        synth.set_preset(factory('pad').changed(output_db=-48, room=0))
        synth.render(1)
        self.assertLess(synth._gain, before)
        self.assertGreater(synth._gain, 10**(-48/20))
        self.assertGreater(synth._wet, 0)
        synth.render(1024)
        self.assertEqual(synth._gain, 10**(-48/20))
        self.assertEqual(synth._wet, 0)

    def test_peak_ceiling_and_frame_bounds(self):
        synth = RealtimeSynth(factory().changed(attack_ms=1, brightness=2, room=2, output_db=-6), max_voices=32)
        for channel in range(16):
            synth.note_on(60, 127, channel)
            synth.note_on(64, 127, channel)
        audio = render_length(synth, SR//4)
        self.assertEqual(audio.dtype, np.float32)
        self.assertEqual(audio.shape, (SR//4, 2))
        self.assertTrue(np.isfinite(audio).all())
        self.assertLessEqual(float(np.max(np.abs(audio))), PEAK_CEILING)
        self.assertEqual(synth.render(0).shape, (0, 2))
        for count in (-1, True, 1.5, 16385):
            with self.assertRaises(ValueError):
                synth.render(count)
        with self.assertRaises(ValueError):
            RealtimeSynth(max_voices=0)

    def test_pad_can_hold_past_offline_note_duration(self):
        synth = RealtimeSynth(factory('pad').changed(room=0))
        synth.note_on(60, 72)
        # Advance age directly to test long-hold precision without a costly render.
        synth._voices[0].age = SR*3600
        audio = synth.render(512)
        self.assertEqual(synth.active_voice_count, 1)
        self.assertTrue(np.isfinite(audio).all())
        self.assertGreater(float(np.max(np.abs(audio))), .001)


if __name__ == '__main__':
    unittest.main(verbosity=2)
