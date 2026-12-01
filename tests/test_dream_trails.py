"""Quiet DSP proofs for reversed memories and harmonic octave trails."""
import unittest

import numpy as np

from synth_workshop.dream_trails import DreamTrails, SAMPLE_RATE, TAIL_SECONDS


def process_parts(effect, source, sizes):
    blocks = []
    position = index = 0
    while position < len(source):
        count = min(sizes[index % len(sizes)], len(source)-position)
        blocks.append(effect.process(source[position:position+count]))
        position += count;index += 1
    return np.concatenate(blocks) if blocks else np.zeros((0, 2))


class DreamTrailsTests(unittest.TestCase):
    def test_silence_cannot_start_a_sound_and_zero_is_neutral(self):
        source = np.full((50000, 2), .1, dtype=np.float32)
        self.assertFalse(DreamTrails().active)
        self.assertFalse(DreamTrails().process(source).any())
        effect = DreamTrails(1, 1)
        self.assertTrue(effect.active)
        self.assertFalse(effect.process(np.zeros_like(source)).any())
        self.assertEqual(effect.process(np.zeros((0, 2))).shape, (0, 2))

    def test_reverse_reverses_the_order_of_two_played_events(self):
        # The later right-hand event should emerge before the earlier left one.
        source = np.zeros((14000, 2))
        source[4000, 0] = .1
        source[4200, 1] = .1
        effect = DreamTrails(reverse=1)
        result = effect.process(source)
        left = np.flatnonzero(np.abs(result[:, 0]) > 1e-7)
        right = np.flatnonzero(np.abs(result[:, 1]) > 1e-7)
        self.assertTrue(len(left) and len(right))
        self.assertLess(right[0], left[0])
        self.assertEqual(left[0]-right[0], 200)
        self.assertGreater(left[0], 4200)  # Causal memory, never a look-ahead.

    def test_prism_creates_octave_frequencies_and_stereo_spread(self):
        frames = np.arange(2*SAMPLE_RATE)
        note = .08*np.sin(2*np.pi*200*frames/SAMPLE_RATE)
        source = np.column_stack((note, note))
        result = DreamTrails(prism=1).process(source)
        portion = result[-SAMPLE_RATE:]
        spectrum = abs(np.fft.rfft(portion, axis=0))
        # Both octaves are present; the original 200 Hz is not simply echoed.
        for channel in (0, 1):
            self.assertGreater(spectrum[100, channel], 100*spectrum[200, channel])
            self.assertGreater(spectrum[400, channel], 100*spectrum[200, channel])
        self.assertGreater(spectrum[400, 0], 2*spectrum[100, 0])
        self.assertGreater(spectrum[100, 1], 2*spectrum[400, 1])

    def test_prism_input_filter_rejects_alias_prone_high_frequencies(self):
        frames = np.arange(SAMPLE_RATE)
        results = []
        for frequency in (1000, 16000):
            note = .08*np.sin(2*np.pi*frequency*frames/SAMPLE_RATE)
            out = DreamTrails(prism=1).process(np.column_stack((note, note)))
            results.append(np.sqrt(np.mean(out[SAMPLE_RATE//2:]**2)))
        self.assertLess(results[1], results[0]*.005)

    def test_sample_partition_invariance_including_tiny_odd_blocks(self):
        rng = np.random.default_rng(57)
        source = rng.uniform(-.08, .08, (51017, 2))
        whole = DreamTrails(.8, .7).process(source)
        divided = process_parts(DreamTrails(.8, .7), source, (1, 3, 127, 512, 17, 1023))
        np.testing.assert_allclose(divided, whole, rtol=2e-13, atol=2e-14)

    def test_automation_changes_are_partition_invariant(self):
        rng = np.random.default_rng(8)
        source = rng.uniform(-.04, .04, (33011, 2))
        segments = ((0, 13003, (1., .3)), (13003, 26009, (.2, 1.)),
                    (26009, 33011, (0., 0.)))
        results = []
        for sizes in ((100000,), (3, 113, 512, 241)):
            effect = DreamTrails();blocks = []
            for start, end, amounts in segments:
                effect.set_amounts(*amounts)
                blocks.append(process_parts(effect, source[start:end], sizes))
            self.assertFalse(effect.active)
            results.append(np.concatenate(blocks))
        np.testing.assert_allclose(results[0], results[1], rtol=2e-13, atol=2e-14)

    def test_return_ducks_under_new_notes_and_recovers_in_the_gap(self):
        # Establish a continuous memory, then play a much louder fresh note.
        effect = DreamTrails(1, 1)
        effect.process(np.full((30000, 2), .02))
        quiet = effect.process(np.zeros((1000, 2)))
        loud = effect.process(np.full((2000, 2), .4))
        # The grain history here still contains only the earlier quiet material.
        self.assertLess(np.mean(abs(loud[-500:])), np.mean(abs(quiet[-500:]))*.5)
        low_gain = effect._duck(np.full((241, 2), .4))[-1]
        recovery = effect._duck(np.zeros((241, 2)))[-1]
        self.assertGreater(recovery, low_gain)

    def test_no_feedback_and_all_memory_expires_within_tail_bound(self):
        source = np.zeros((10000, 2))
        source[5000:5100] = .2
        effect = DreamTrails(1, 1)
        initial = effect.process(source)
        tail = effect.process(np.zeros((round((TAIL_SECONDS+.2)*SAMPLE_RATE), 2)))
        self.assertTrue(initial.any() or tail.any())
        self.assertFalse(tail[round(TAIL_SECONDS*SAMPLE_RATE):].any())

    def test_disable_fades_then_clears_and_reenable_cannot_revive_old_audio(self):
        effect = DreamTrails(1, 1)
        effect.process(np.full((30000, 2), .1))
        effect.set_amounts(0, 0)
        self.assertTrue(effect.active)
        fade = effect.process(np.zeros((960, 2)))
        self.assertTrue(fade.any())
        self.assertFalse(effect.active)
        effect.set_amounts(1, 1)
        self.assertFalse(effect.process(np.zeros((40000, 2))).any())

    def test_reset_reproduces_output_and_input_is_untouched(self):
        source = np.random.default_rng(9).uniform(-.1, .1, (30017, 2)).astype(np.float32)
        before = source.copy()
        effect = DreamTrails(.9, .8)
        first = effect.process(source)
        effect.reset()
        second = effect.process(source)
        np.testing.assert_array_equal(first, second)
        np.testing.assert_array_equal(source, before)
        self.assertEqual(first.dtype, np.float64)

    def test_fixed_storage_and_extreme_amounts_stay_finite_and_conservative(self):
        effect = DreamTrails(1, 1)
        arrays = tuple((id(value), value.shape, value.nbytes) for value in vars(effect).values()
                       if isinstance(value, np.ndarray))
        source = np.random.default_rng(31).uniform(-.5, .5, (90011, 2))
        result = effect.process(source)
        after = tuple((id(value), value.shape, value.nbytes) for value in vars(effect).values()
                      if isinstance(value, np.ndarray))
        self.assertEqual(arrays, after)
        self.assertLess(sum(item[2] for item in arrays), 1_100_000)
        self.assertTrue(np.isfinite(result).all())
        self.assertLess(np.max(abs(result)), .5)

    def test_invalid_amounts_and_audio_are_rejected(self):
        for value in (True, -1, 1.01, float('nan'), float('inf'), '1'):
            with self.assertRaises(ValueError):DreamTrails(value, 0)
            with self.assertRaises(ValueError):DreamTrails().set_amounts(0, value)
        for source in (np.zeros(2), np.zeros((3, 1)), np.array([['x', 'y']]),
                       np.zeros((2, 2), dtype=np.complex128), np.full((2, 2), np.nan)):
            with self.assertRaises(ValueError):DreamTrails(1, 1).process(source)
