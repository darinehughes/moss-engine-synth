"""MIDI/arp tests use fake or pure DSP synths: no devices, native APIs, or sound."""
import unittest
from unittest.mock import patch
import numpy as np
from synth_workshop.midi_runtime import MidiRuntime, ArpSettings, arp_pattern, make_arp_events
from synth_workshop.presets import factory
from synth_workshop.engine import SR


def message(status, first=0, second=0):
    return status | (first << 8) | (second << 16)


class FakeSynth:
    def __init__(self):
        self.clock = 0
        self.events = []
        self.active = set()
        self.presets = []

    @property
    def active_voice_count(self):
        return len(self.active)

    def note_on(self, note, velocity, channel=0):
        self.events.append((self.clock, 'on', channel, note, velocity))
        self.active.add((channel, note))

    def note_off(self, note, channel=0):
        self.events.append((self.clock, 'off', channel, note))
        self.active.discard((channel, note))

    def sustain(self, channel, down):
        self.events.append((self.clock, 'sustain', channel, down))

    def all_notes_off(self, channel=None, immediate=False):
        self.events.append((self.clock, 'all_off', channel, immediate))
        self.active = {key for key in self.active if channel is not None and key[0] != channel}

    def panic(self):
        self.events.append((self.clock, 'panic'))
        self.active.clear()

    def set_preset(self, preset):
        self.presets.append(preset)

    def render(self, frames):
        result = np.full((frames, 2), sum(note for _, note in self.active), dtype=np.float32)
        self.clock += frames
        return result


def create():
    synth = FakeSynth()
    return MidiRuntime(synth=synth), synth


class RoutingTests(unittest.TestCase):
    def test_no_synth_calls_until_render_and_velocity_zero_off(self):
        runtime, synth = create()
        runtime.submit_message(message(0x92, 60, 95))
        self.assertEqual(synth.events, [])
        runtime.render(1)
        self.assertEqual(synth.events, [(0, 'on', 2, 60, 95)])
        runtime.submit_message(message(0x92, 60, 0))
        runtime.render(1)
        self.assertEqual(synth.events[-1], (1, 'off', 2, 60))
        notice = next(n for n in runtime.poll_notifications() if n['type'] == 'note')
        self.assertFalse(notice['on'])

    def test_channel_filter_and_preview_independent(self):
        runtime, synth = create()
        runtime.set_channel(3)
        runtime.submit_message(message(0x90, 60, 90))
        runtime.submit_message(message(0x93, 64, 80))
        runtime.set_preview_notes([67])
        runtime.render(1)
        self.assertEqual(synth.active, {(3, 64), (0, 67)})
        runtime.set_channel(4)
        runtime.render(1)
        self.assertEqual(synth.active, set())

    def test_preview_diff_retains_unchanged_notes(self):
        runtime, synth = create()
        runtime.set_preview_notes([60, 64])
        runtime.render(1)
        runtime.set_preview_notes([60, 67])
        runtime.render(1)
        self.assertEqual(sum(e[1] == 'on' and e[3] == 60 for e in synth.events), 1)
        self.assertIn((1, 'off', 0, 64), synth.events)
        self.assertIn((1, 'on', 0, 67, 72), synth.events)
        runtime.clear_preview_notes()
        runtime.render(1)
        self.assertFalse(synth.active)

    def test_sustain_and_channel_mode_routing(self):
        runtime, synth = create()
        runtime.submit_message(message(0xb4, 64, 127))
        runtime.submit_message(message(0x94, 60, 72))
        runtime.submit_message(message(0x84, 60))
        runtime.submit_message(message(0xb4, 123, 0))
        runtime.render(1)
        self.assertIn((0, 'sustain', 4, True), synth.events)
        self.assertIn((0, 'all_off', 4, False), synth.events)
        runtime.submit_message(message(0xb4, 120, 0))
        runtime.render(1)
        self.assertIn((1, 'all_off', 4, True), synth.events)

    def test_panic_and_overflow_drop_stale_note_ons(self):
        synth = FakeSynth()
        runtime = MidiRuntime(synth=synth, queue_limit=8)
        for note in range(60, 75):
            runtime.submit_message(message(0x90, note, 90))
        runtime.render(1)
        self.assertEqual(synth.active, set())
        self.assertTrue(any(n['type'] == 'overflow' for n in runtime.poll_notifications()))
        runtime.submit_message(message(0x90, 60, 90))
        runtime.panic()
        runtime.render(1)
        self.assertFalse(synth.active)

    def test_invalid_messages_and_bounded_notices(self):
        runtime, synth = create()
        for value in (-1, True, 2**40, 'bad'):
            self.assertFalse(runtime.submit_message(value))
        runtime.submit_message(message(0x90, 60, 255))
        runtime.submit_message(message(0x90, 20, 90))
        runtime.submit_message(message(0xf8))
        runtime.render(1)
        self.assertFalse(synth.events)

    def test_render_block_bound_matches_realtime_synth(self):
        runtime, synth = create()
        self.assertEqual(runtime.render(16384).shape, (16384, 2))
        for frames in (0, -1, True, 1.5, 16385):
            with self.assertRaises(ValueError):
                runtime.render(frames)
        self.assertEqual(synth.clock, 16384)

    def test_panic_preserves_pending_settings_and_mapping_edits(self):
        runtime, synth = create()
        preset = factory('pad').changed(brightness=.2)
        arp = ArpSettings(enabled=True, bpm=120, latch=True)
        runtime.set_preset(preset)
        runtime.set_arp(arp)
        runtime.set_channel(3)
        runtime.load_mappings({'schema_version': 1, 'mappings': [
            dict(parameter='room', channel=3, cc=72),
            dict(parameter='brightness', channel=3, cc=74)]})
        runtime.clear_mapping('brightness')
        runtime.begin_learn('output_db')
        runtime.set_preview_notes([60, 64])
        runtime.submit_message(message(0x93, 67, 95))
        runtime.submit_message(message(0xb3, 64, 127))
        runtime.panic()
        runtime.render(1)
        self.assertEqual(runtime.preset, preset)
        self.assertEqual(synth.presets[-1], preset)
        self.assertEqual(runtime.arp, arp)
        self.assertFalse(synth.active)
        self.assertEqual(runtime.export_mappings()['mappings'], [dict(parameter='room', channel=3, cc=72)])
        # The retained channel filter still rejects other channels after Stop.
        runtime.submit_message(message(0x90, 60, 95))
        runtime.submit_message(message(0xb3, 71, 95))
        runtime.render(1)
        self.assertFalse(synth.active)
        self.assertEqual(len(runtime.export_mappings()['mappings']), 1)

    def test_overflow_keeps_pending_preset(self):
        synth = FakeSynth()
        runtime = MidiRuntime(synth=synth, queue_limit=8)
        changed = factory().changed(brightness=.3)
        runtime.set_preset(changed)
        for note in range(60, 75):
            runtime.submit_message(message(0x90, note, 90))
        runtime.render(1)
        self.assertEqual(synth.presets[-1], changed)
        self.assertFalse(synth.active)


class MappingTests(unittest.TestCase):
    def test_learn_ranges_and_reserved_controls(self):
        runtime, synth = create()
        runtime.begin_learn('attack_ms')
        runtime.submit_message(message(0xb2, 64, 127))
        runtime.submit_message(message(0xb2, 120, 0))
        runtime.submit_message(message(0xb2, 74, 127))
        runtime.render(1)
        self.assertEqual(synth.presets[-1].attack_ms, 120)
        data = runtime.export_mappings()
        self.assertEqual(data['mappings'], [dict(parameter='attack_ms', channel=2, cc=74)])
        runtime.set_preset(factory('pad'))
        runtime.submit_message(message(0xb2, 74, 127))
        runtime.render(1)
        self.assertEqual(synth.presets[-1].attack_ms, 5000)
        runtime.submit_message(message(0xb2, 74, 0))
        runtime.render(1)
        self.assertEqual(synth.presets[-1].attack_ms, 1)

    def test_roundtrip_remapping_and_cancel(self):
        runtime, synth = create()
        data = {'schema_version': 1, 'mappings': [dict(parameter='brightness', channel=0, cc=71)]}
        runtime.load_mappings(data)
        self.assertEqual(runtime.export_mappings()['mappings'], [])
        runtime.render(1)
        self.assertEqual(runtime.export_mappings(), data)
        runtime.begin_learn('output_db')
        runtime.submit_message(message(0xb0, 71, 0))
        runtime.render(1)
        self.assertEqual(runtime.export_mappings()['mappings'], [dict(parameter='output_db', channel=0, cc=71)])
        self.assertEqual(synth.presets[-1].output_db, -48)
        runtime.begin_learn('room')
        runtime.cancel_learn()
        runtime.submit_message(message(0xb0, 72, 127))
        runtime.render(1)
        self.assertEqual(len(runtime.export_mappings()['mappings']), 1)
        runtime.clear_mapping('output_db')
        runtime.render(1)
        self.assertFalse(runtime.export_mappings()['mappings'])

    def test_reject_bad_mapping_documents(self):
        runtime, _ = create()
        for data in (None, {}, {'schema_version': 2, 'mappings': []},
                     {'schema_version': 1, 'mappings': [dict(parameter='room', channel=0, cc=64)]},
                     {'schema_version': 1, 'mappings': [dict(parameter='room', channel=True, cc=71)]}):
            with self.assertRaises(ValueError):
                runtime.load_mappings(data)

    def test_panic_cancels_active_and_queued_learn(self):
        runtime, synth = create()
        runtime.begin_learn('room')
        runtime.render(1)
        runtime.panic()
        runtime.render(1)
        runtime.submit_message(message(0xb0, 71, 95))
        runtime.render(1)
        self.assertFalse(runtime.export_mappings()['mappings'])
        self.assertTrue(any(n['type'] == 'learn_cancelled' for n in runtime.poll_notifications()))
        runtime.begin_learn('brightness')
        runtime.panic()
        runtime.render(1)
        runtime.submit_message(message(0xb0, 74, 95))
        runtime.render(1)
        self.assertFalse(runtime.export_mappings()['mappings'])

    def test_parameter_notice_revision_rejects_old_instrument_range(self):
        runtime, synth = create()
        runtime.set_preset(factory('pad'))
        runtime.begin_learn('attack_ms')
        runtime.submit_message(message(0xb0, 74, 127))
        runtime.render(1)
        pad_revision = runtime.preset_revision
        runtime.set_preset(factory('marimba'))
        notices = runtime.poll_notifications()
        parameter = next(n for n in notices if n['type'] == 'parameter')
        self.assertEqual(parameter['value'], 5000)
        self.assertEqual(parameter['revision'], pad_revision)
        self.assertNotEqual(parameter['revision'], runtime.preset_revision)
        runtime.render(1)
        runtime.submit_message(message(0xb0, 74, 127))
        runtime.render(1)
        parameter = next(n for n in runtime.poll_notifications() if n['type'] == 'parameter')
        self.assertEqual(parameter['value'], 120)
        self.assertEqual(parameter['revision'], runtime.preset_revision)


class MidiPreviewParityTests(unittest.TestCase):
    def test_controller_notes_match_preview_despite_irrelevant_midi_traffic(self):
        from synth_workshop.effects import StereoEffects, FXSettings, deep_sea
        # Guard the Windows native-loader boundary even if a future runtime
        # refactor accidentally tries to initialize a live backend here.
        with patch('ctypes.WinDLL', side_effect=AssertionError('Native devices are forbidden in this test'), create=True):
            for enabled in (False, True):
                with self.subTest(deep_sea=enabled):
                    controller, preview = MidiRuntime(factory()), MidiRuntime(factory())
                    setting = deep_sea() if enabled else FXSettings()
                    controller_fx, preview_fx = StereoEffects(setting), StereoEffects(setting)
                    controller.submit_message(message(0x90, 60, 72))
                    preview.set_preview_notes([60], 72)
                    # At 512 frames per block, these eight packets model 750
                    # irrelevant messages/s, well above ordinary clock traffic.
                    ignored = (0xf8, 0xfe, 0xfa, 0xfb, 0xfc, message(0xe0, 0, 64),
                               message(0xd0, 80), message(0xa0, 60, 80))
                    for block in range(100):
                        if block == 50:
                            controller.submit_message(message(0x90, 60, 0))
                            preview.clear_preview_notes()
                        for packet in ignored:
                            self.assertTrue(controller.submit_message(packet))
                        actual = controller_fx.process(controller.render(512))
                        expected = preview_fx.process(preview.render(512))
                        np.testing.assert_array_equal(actual, expected)
                    self.assertEqual(controller.active_voice_count, 0)
                    self.assertFalse(any(n['type'] == 'overflow' for n in controller.poll_notifications()))


class ArpeggiatorTests(unittest.TestCase):
    def test_directions_octaves_and_export(self):
        expected = {'Up': (60, 64, 67), 'Down': (67, 64, 60),
                    'Up & down': (60, 64, 67, 64), 'As played': (67, 60, 64)}
        for direction, pitches in expected.items():
            settings = ArpSettings(enabled=True, direction=direction)
            self.assertEqual(arp_pattern([67, 60, 64], settings), pitches)
        self.assertEqual(arp_pattern([84, 91], ArpSettings(octaves=3)), (84, 91, 96))
        settings = ArpSettings(enabled=True, bpm=120, division='1/8')
        events = make_arp_events([60, 64, 67], settings)
        self.assertEqual(len(events), 16)
        self.assertEqual(events[1].start, .25)
        self.assertEqual(events[0].duration, .1625)

    def test_sample_timing_and_block_partition_invariance(self):
        def rendered(blocks):
            runtime, synth = create()
            runtime.set_arp(ArpSettings(enabled=True, bpm=120, gate=.5))
            runtime.set_preview_notes([60, 64, 67])
            audio = np.concatenate([runtime.render(size) for size in blocks])
            return audio, synth.events
        one, one_events = rendered([16000, 16000, 16000])
        split, split_events = rendered([512]*93 + [384])
        np.testing.assert_array_equal(one, split)
        self.assertEqual(one_events, split_events)
        self.assertIn((0, 'on', 0, 60, 72), one_events)
        self.assertIn((6000, 'off', 0, 60), one_events)
        self.assertIn((12000, 'on', 0, 64, 72), one_events)

    def test_release_latch_and_new_chord(self):
        runtime, synth = create()
        runtime.set_arp(ArpSettings(enabled=True, latch=True, bpm=120))
        runtime.submit_message(message(0x90, 60, 90))
        runtime.submit_message(message(0x90, 64, 80))
        runtime.render(1)
        runtime.submit_message(message(0x80, 60))
        runtime.submit_message(message(0x80, 64))
        runtime.render(12000)
        self.assertTrue(any(e[1] == 'on' and e[3] == 64 for e in synth.events))
        runtime.submit_message(message(0x90, 67, 75))
        runtime.render(12000)
        self.assertEqual([e for e in synth.events if e[1] == 'on'][-1][3], 67)
        runtime.panic()
        runtime.render(12000)
        self.assertFalse(synth.active)

    def test_arp_sustain_and_preview_release(self):
        runtime, synth = create()
        runtime.set_arp(ArpSettings(enabled=True, bpm=120))
        runtime.submit_message(message(0xb0, 64, 127))
        runtime.submit_message(message(0x90, 60, 80))
        runtime.submit_message(message(0x80, 60))
        runtime.render(1)
        self.assertIn((0, 'on', 0, 60, 80), synth.events)
        self.assertFalse(any(e[1] == 'sustain' and e[-1] is True for e in synth.events))
        runtime.submit_message(message(0xb0, 64, 0))
        runtime.render(1)
        self.assertFalse(synth.active)
        runtime.set_preview_notes([64])
        runtime.render(1)
        runtime.clear_preview_notes()
        runtime.render(12000)
        runtime.render(12000)
        self.assertFalse(synth.active)
        self.assertEqual(len([e for e in synth.events if e[1] == 'on' and e[3] == 64]), 1)

    def test_disable_arp_does_not_keep_latched_notes(self):
        runtime, synth = create()
        runtime.set_arp(ArpSettings(enabled=True, latch=True))
        runtime.submit_message(message(0x90, 60, 80))
        runtime.render(1)
        runtime.submit_message(message(0x80, 60))
        runtime.set_arp(ArpSettings(enabled=False, latch=True))
        runtime.render(1)
        self.assertFalse(synth.active)
        runtime.set_arp(ArpSettings(enabled=True, latch=True))
        runtime.render(1)
        self.assertFalse(synth.active)


if __name__ == '__main__':
    unittest.main(verbosity=2)
