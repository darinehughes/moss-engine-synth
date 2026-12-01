"""Bounded offline prototype checks; no windows, playback, or devices."""
from dataclasses import FrozenInstanceError
import unittest
import numpy as np
from synth_workshop.space_hold import SpaceHold, SAMPLE_RATE as SR, HISTORY_FRAMES, GRAIN_FRAMES


def tone(frames=SR, amplitude=.18, frequency=220.):
    t=np.arange(frames)/SR
    return np.column_stack((amplitude*np.sin(2*np.pi*frequency*t),
                            amplitude*.8*np.sin(2*np.pi*(frequency*1.25)*t))).astype(np.float32)


def feed(hold, audio, blocks=(512,), dry=None):
    output=[];position=index=0
    while position<len(audio):
        count=min(blocks[index%len(blocks)],len(audio)-position)
        output.append(hold.process(audio[position:position+count],
                                   None if dry is None else dry[position:position+count]))
        position+=count;index+=1
    return np.concatenate(output) if output else np.zeros((0,2))


class SpaceHoldTests(unittest.TestCase):
    def test_inactive_is_exact_zero_and_never_modifies_source_or_dry(self):
        source=tone();dry=source.copy();original=source.copy()
        hold=SpaceHold();returned=feed(hold,source,(17,511,256),dry)
        self.assertTrue(np.array_equal(source,original));self.assertTrue(np.array_equal(dry,original))
        self.assertTrue(np.array_equal(returned,np.zeros_like(returned)))
        self.assertTrue(hold.snapshot.ready);self.assertEqual(hold.snapshot.state,'ready')
        self.assertFalse(hold.active)

    def test_capture_requires_history_and_recent_non_silent_music(self):
        hold=SpaceHold();self.assertFalse(hold.capture())
        hold.process(np.zeros((SR,2),np.float32));self.assertFalse(hold.capture())
        hold.reset();hold.process(tone(GRAIN_FRAMES-1));self.assertFalse(hold.capture())
        hold.process(tone(1));self.assertTrue(hold.capture())
        hold.reset();hold.process(tone());hold.process(np.zeros((SR,2),np.float32))
        self.assertFalse(hold.snapshot.ready);self.assertFalse(hold.capture())
        self.assertFalse(hold.active)

    def test_constant_offset_cannot_become_a_held_dc_signal(self):
        hold=SpaceHold();hold.process(np.full((SR,2),.2,np.float32))
        self.assertFalse(hold.capture());self.assertFalse(hold.active)

    def test_held_sound_survives_silence_without_feedback_or_growth(self):
        hold=SpaceHold(level=1);hold.process(tone());self.assertTrue(hold.capture())
        silent=np.zeros((SR*4,2),np.float32);out=feed(hold,silent)
        self.assertTrue(np.isfinite(out).all());self.assertGreater(abs(out[SR:]).max(),.01)
        self.assertLessEqual(abs(out).max(),.4*abs(tone()).max()+1e-6)
        self.assertTrue(hold.active);self.assertFalse(hold.snapshot.ready)
        # The source recorder stays silent: it must never contain this return.
        self.assertFalse(np.any(hold._history))
        hold.release();feed(hold,silent[:4800]);self.assertFalse(hold.active)
        self.assertFalse(hold.capture())

    def test_new_source_cannot_replace_frozen_bed_and_recapture_is_explicit(self):
        hold=SpaceHold();hold.process(tone());hold.capture();before=hold._frozen.copy()
        fresh=tone(SR,.3,523.25);feed(hold,fresh)
        self.assertTrue(np.array_equal(hold._frozen,before));self.assertFalse(hold.capture())
        hold.release();self.assertFalse(hold.capture())
        hold.process(fresh[:4800]);self.assertFalse(hold.active)
        self.assertTrue(hold.capture());self.assertFalse(np.array_equal(hold._frozen,before))

    def test_commands_and_audio_are_independent_of_block_partition(self):
        source=tone(SR*3)
        dry=source*.5
        def run(blocks):
            hold=SpaceHold();out=[feed(hold,source[:SR],blocks,dry[:SR])]
            self.assertTrue(hold.capture())
            out.append(feed(hold,source[SR:SR+17003],blocks,dry[SR:SR+17003]))
            hold.set_level(.87)
            out.append(feed(hold,source[SR+17003:SR*2+511],blocks,dry[SR+17003:SR*2+511]))
            hold.release()
            out.append(feed(hold,source[SR*2+511:],blocks,dry[SR*2+511:]))
            return np.concatenate(out),hold.snapshot,hold._history.copy()
        reference,state,history=run((512,))
        for blocks in ((128,),(1,17,239,1024,63),(SR*3,)):
            result,after,last=run(blocks)
            np.testing.assert_allclose(result,reference,rtol=0,atol=2e-12)
            self.assertEqual(after,state);np.testing.assert_array_equal(last,history)

    def test_fresh_dry_notes_duck_bed_without_changing_frozen_audio(self):
        original=tone();held=[]
        for dry in (np.zeros((SR,2),np.float32),np.full((SR,2),.4,np.float32)):
            hold=SpaceHold(level=1);hold.process(original);hold.capture()
            held.append(feed(hold,np.zeros_like(dry),(512,),dry))
        rms=lambda x:np.sqrt(np.mean(x[SR//2:]**2))
        self.assertLess(rms(held[1]),rms(held[0])*.25)
        # Duck begins gradually, without an abrupt gain edge at fresh onset.
        np.testing.assert_allclose(held[1][:1],held[0][:1],rtol=.01,atol=1e-8)

    def test_capture_and_release_fades_are_finite_and_smooth(self):
        hold=SpaceHold(level=1);hold.process(tone());hold.capture()
        bed=hold.process(np.zeros((SR,2),np.float32))
        self.assertLess(abs(bed[0]).max(),1e-5)
        hold.release();tail=hold.process(np.zeros((6000,2),np.float32))
        self.assertFalse(np.any(tail[4800:]));self.assertFalse(hold.active)
        joined=np.concatenate((bed,tail))
        self.assertLess(abs(np.diff(joined,axis=0)).max(),.02)
        self.assertFalse(np.any(hold._frozen))

    def test_reset_erases_history_and_hold_but_keeps_level(self):
        hold=SpaceHold(.7);hold.process(tone());hold.capture();hold.process(tone(777))
        hold.reset()
        self.assertFalse(hold.active);self.assertFalse(hold.snapshot.ready)
        self.assertEqual(hold.snapshot.level,.7);self.assertFalse(hold.capture())
        self.assertFalse(np.any(hold.process(np.zeros((SR,2),np.float32))))

    def test_validations_reject_whole_call_before_state_changes(self):
        hold=SpaceHold();hold.process(tone(100));before=hold._history.copy();clock=hold._clock
        bad=np.zeros((512,2),np.float32);bad[-1,0]=np.nan
        for value in (bad,np.zeros(20),np.zeros((10,1)),np.zeros((10,2),np.int16),np.zeros((10,2),complex)):
            with self.assertRaises(ValueError):hold.process(value)
        with self.assertRaises(ValueError):hold.process(tone(100),tone(99))
        with self.assertRaises(ValueError):hold.process(tone(100),bad)
        for level in (True,'0.5',-.1,1.1,float('nan'),float('inf')):
            with self.assertRaises(ValueError):hold.set_level(level)
        np.testing.assert_array_equal(hold._history,before);self.assertEqual(hold._clock,clock)

    def test_empty_blocks_and_zero_level_do_not_advance_or_leak(self):
        hold=SpaceHold(0);hold.process(tone());hold.capture();phase=hold._phase
        self.assertEqual(hold.process(np.zeros((0,2),np.float32)).shape,(0,2))
        self.assertEqual(hold._phase,phase)
        self.assertFalse(np.any(hold.process(tone(4096))))
        self.assertTrue(hold.active)

    def test_storage_remains_fixed_and_status_is_immutable(self):
        hold=SpaceHold();buffers={k:(id(v),v.nbytes) for k,v in vars(hold).items() if isinstance(v,np.ndarray)}
        self.assertLess(sum(size for _,size in buffers.values()),1_000_000)
        hold.process(tone());hold.capture();feed(hold,np.zeros((SR*2,2),np.float32))
        hold.release();hold.process(tone(4800));hold.reset()
        self.assertEqual(buffers,{k:(id(v),v.nbytes) for k,v in vars(hold).items() if isinstance(v,np.ndarray)})
        with self.assertRaises(FrozenInstanceError):hold.snapshot.held=True

    def test_quiet_capture_is_never_normalized_upward(self):
        peaks=[]
        for amplitude in (.2,.002):
            hold=SpaceHold(1);hold.process(tone(amplitude=amplitude));self.assertTrue(hold.capture())
            peaks.append(abs(hold.process(np.zeros((SR,2),np.float32))).max())
        self.assertAlmostEqual(peaks[1]/peaks[0],.01,places=6)


if __name__=='__main__':unittest.main()
