"""One-bar percussion note guide, standard MIDI channel 10; no devices."""
from pathlib import Path
import struct
from .audio import midi_track,vlq
from .presets import atomic_write
from .drums import DrumPattern,kit_voices
from .sequencer import checked_tempo
from .time_signatures import checked_meter
from .engine import SR


def write_drum_midi(path,pattern,bpm):
    if not isinstance(pattern,DrumPattern):raise ValueError('Expected a drum pattern.')
    bpm=checked_tempo(bpm);meter=checked_meter(pattern.meter);clock=pattern.clock_pattern()
    ppq=960;tempo=round(60000000/bpm);end=round(meter.quarters*ppq)
    title=b'The Broken Choir - Pantheon percussion guide'
    if pattern.kit!='Broken Choir':title=(pattern.kit+' - Pantheon percussion guide').encode('utf-8')
    meta=[(0,0,b'\xff\x51\x03'+tempo.to_bytes(3,'big')),
          (0,0,bytes((255,88,4,meter.numerator,meter.denominator.bit_length()-1,meter.midi_clicks,8))),
          (0,1,b'\xff\x03'+vlq(len(title))+title)]
    notes=[]
    for lane,(_,_,pitch) in enumerate(kit_voices(pattern.kit)):
        if pattern.muted[lane]:continue
        for step,velocity in enumerate(pattern.tracks[lane]):
            if not velocity:continue
            start=round(clock.boundary(step,bpm)/SR*bpm/60*ppq)
            off=min(end,start+max(1,round(ppq*.08)))
            notes.extend(((start,2,bytes((0x99,pitch,velocity))),(off,1,bytes((0x89,pitch,0)))))
    atomic_write(Path(path),b'MThd'+struct.pack('>IHHH',6,1,2,ppq)+midi_track(meta,end)+midi_track(notes,end))
