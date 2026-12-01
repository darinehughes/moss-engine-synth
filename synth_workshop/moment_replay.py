"""Audio-owner playback of prepared, immutable 48 kHz clips; no files/Tk."""
import threading
import numpy as np


class MomentReplay:
    def __init__(self):
        self._lock = threading.Lock()
        self._request = None
        self._clips = ()
        self._index = self._position = self._elapsed = 0
        self._serial = 0
        self.snapshot = (False, '', 0, 0)

    def start(self, clips, input_serial):
        if not clips:
            raise ValueError('No prepared moments to replay.')
        with self._lock:
            self._request = (clips, input_serial)

    def stop(self):
        with self._lock:
            self._request = False

    def render(self, frames, input_serial):
        with self._lock:
            request, self._request = self._request, None
        if request is False:
            self._clips = ()
            self.snapshot = (False, '', 0, 0)
        elif request is not None:
            self._clips, self._serial = request
            self._index = self._position = self._elapsed = 0
            self._total = sum(len(c.audio) for c in self._clips)
        if self._clips and input_serial != self._serial:
            self._clips = ()  # A fresh MIDI/onscreen note returns to live playing.
            self.snapshot = (False, 'Returned to live playing', 0, 0)
        if not self._clips:
            return None
        audio = np.zeros((frames, 2), np.float32)
        offset = 0
        title = self._clips[self._index].name
        while offset < frames and self._clips:
            clip = self._clips[self._index]
            count = min(frames-offset, len(clip.audio)-self._position)
            audio[offset:offset+count] = clip.audio[self._position:self._position+count]
            self._position += count
            offset += count
            self._elapsed += count
            if self._position == len(clip.audio):
                self._index += 1
                self._position = 0
                if self._index == len(self._clips):
                    self._clips = ()
                else:
                    title = self._clips[self._index].name
        self.snapshot = (bool(self._clips), title, self._elapsed, self._total)
        return audio
