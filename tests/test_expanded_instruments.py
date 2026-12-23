import tempfile
import unittest
from pathlib import Path
import numpy as np
from synth_workshop.expanded_voices import VOICES, SUSTAINED, expanded_voice
from synth_workshop.presets import factory, Preset, INSTRUMENTS
from synth_workshop.engine import render, render_voice, NoteEvent, SR
from synth_workshop.realtime import RealtimeSynth
from synth_workshop.pipeline import Pipeline
from synth_workshop.audio import write_midi
from synth_workshop.new_instrument_presets import new_instrument_presets
from synth_workshop.travelling_voices import PLAYERS


def take(synth, frames, block=480):
    return np.concatenate([synth.render(min(block,frames-i)) for i in range(0,frames,block)])


class ExpandedInstrumentTests(unittest.TestCase):
    def test_live_and_offline_share_voice_and_arbitrary_blocks(self):
        for kind in VOICES:
            p = factory(kind).changed(room=0)
            a,b = RealtimeSynth(p),RealtimeSynth(p)
            a.note_on(60,91);b.note_on(60,91)
            left,right = take(a,16000,127),take(b,16000,1024)
            np.testing.assert_array_equal(left,right,err_msg=kind)
            offline = render_voice(p,NoteEvent(60,duration=1,velocity=91))[:16000]
            expected = offline*(91/127)*10**(p.output_db/20)*np.sqrt(.5)
            np.testing.assert_allclose(left[:,0],expected,atol=2e-8,err_msg=kind)
            self.assertGreater(float(np.max(np.abs(left))),.008,kind)

    def test_all_registers_and_extremes_finite_and_bounded(self):
        for kind in VOICES:
            for note in (36,60,96):
                p=factory(kind).changed(attack_ms=1,brightness=2,mallet=2,decay=2.5,room=0,output_db=-6)
                audio=render(p,[NoteEvent(note,duration=.3,velocity=127)]).audio
                self.assertTrue(np.isfinite(audio).all(),kind)
                self.assertLessEqual(float(np.max(abs(audio))),10**(-6/20)+1e-7)

    def test_character_brightness_and_touch_change_timbre(self):
        t=np.arange(12000)/SR
        for kind in VOICES:
            p=factory(kind)
            a=expanded_voice(p,t,261.6256)
            for field in ('mallet','brightness'):
                b=expanded_voice(p.changed(**{field:0}),t,261.6256)
                self.assertGreater(float(np.linalg.norm(a-b)),.01,(kind,field))
        p=factory('tine')
        quiet=expanded_voice(p,t,261.6256,velocity=20)
        hard=expanded_voice(p,t,261.6256,velocity=127)
        self.assertGreater(float(np.linalg.norm(hard-quiet)),.5)

    def test_expanded_models_are_distinct_before_any_effects(self):
        t=np.arange(SR)/SR
        waves=[expanded_voice(factory(k),t,261.6256) for k in VOICES]
        fingerprints=[]
        for wave in waves:
            # Include the attack of pizzicato strings and struck metal. A
            # one-second Hann window alone suppresses their defining transient.
            windows=[]
            for segment in (wave,wave[:4800],wave[4800:14400]):
                spectrum=abs(np.fft.rfft(segment*np.hanning(len(segment)),n=SR))
                bands=np.array([np.sum(spectrum[lo:hi]**2) for lo,hi in
                                ((50,200),(200,400),(400,800),(800,1600),(1600,3200),(3200,8000))])
                if segment is not wave:
                    bands=np.sqrt(bands)
                windows.append(bands/np.linalg.norm(bands))
            envelope=np.sqrt(np.mean(wave.reshape(10,-1)**2,axis=1))
            fingerprints.append(np.concatenate([*windows,envelope/np.linalg.norm(envelope)]))
        for i in range(len(waves)):
            for j in range(i):
                self.assertLess(abs(float(np.corrcoef(waves[i],waves[j])[0,1])),.98)
                self.assertGreater(float(np.linalg.norm(fingerprints[i]-fingerprints[j])),.035,
                                   (tuple(VOICES)[i],tuple(VOICES)[j]))

    def test_hold_sustain_release_and_panic(self):
        for kind in VOICES:
            synth=RealtimeSynth(factory(kind).changed(room=0))
            synth.note_on(60,90,2);take(synth,8000)
            if kind in SUSTAINED:
                synth._voices[0].age=SR*120
                self.assertGreater(float(np.max(abs(synth.render(480)))),.001,kind)
            synth.sustain(2,True);synth.note_off(60,2)
            self.assertTrue(synth.render(480).any(),kind)
            synth.sustain(2,False);tail=take(synth,SR)
            self.assertEqual(synth.active_voice_count,0,kind)
            self.assertFalse(tail[-100:].any(),kind)
            synth.note_on(60,90);synth.panic()
            self.assertFalse(synth.render(100).any())

    def test_pitch_bend_is_continuous_channel_local_and_block_stable(self):
        for kind in VOICES:
            p=factory(kind).changed(room=0)
            a,b,c=RealtimeSynth(p),RealtimeSynth(p),RealtimeSynth(p)
            for synth in (a,b,c):synth.note_on(60,90,2);take(synth,4000)
            a.pitch_bend(16383,2);b.pitch_bend(16383,2);c.pitch_bend(16383,3)
            left,right=take(a,5000,127),take(b,5000,480)
            np.testing.assert_allclose(left,right,atol=1e-7,err_msg=kind)
            self.assertGreater(float(np.linalg.norm(left-take(c,5000))),.01)
            self.assertLess(float(np.max(abs(np.diff(left[:,0])))),.06)

    def test_new_voices_roundtrip_instrument_pipeline_and_midi(self):
        with tempfile.TemporaryDirectory() as folder:
            for scene in new_instrument_presets():
                p=scene.pipeline
                self.assertEqual(Pipeline.from_dict(p.to_dict()),p)
                self.assertEqual(Preset.from_dict(p.instrument.to_dict()),p.instrument)
                path=Path(folder)/(p.instrument.instrument+'.mid')
                write_midi(path,[NoteEvent(60)],p.instrument.instrument)
                self.assertTrue(path.read_bytes().startswith(b'MThd'))

    def test_twelve_complete_new_performances_and_partner_choices(self):
        scenes=new_instrument_presets()
        self.assertEqual(len(scenes),12)
        self.assertEqual(len({s.name for s in scenes}),12)
        self.assertEqual({s.pipeline.instrument.instrument for s in scenes},set(VOICES)-set(PLAYERS))
        self.assertEqual(len(INSTRUMENTS),23)
        for scene in scenes:
            p=scene.pipeline
            self.assertIn(p.duet.instrument,VOICES)
            self.assertTrue(p.duet.enabled and p.drums.grow and p.effects.enabled)
            self.assertGreater(p.effects.comp_mix,0)
            self.assertEqual(p.duet.continuation,'Until Stop')

    def test_long_attack_only_for_sustaining_families(self):
        for kind in VOICES:
            if kind in SUSTAINED:self.assertEqual(factory(kind).changed(attack_ms=5000).attack_ms,5000)
            else:
                with self.assertRaises(ValueError):factory(kind).changed(attack_ms=121)


if __name__=='__main__':unittest.main()
