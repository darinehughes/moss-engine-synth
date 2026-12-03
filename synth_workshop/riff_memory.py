"""Bounded note-shape recognition on the source-performance sample clock.

At most 32 gestures and seven candidate lengths. No I/O, threads, random state
or generated-note feedback. Timing and pitch must both repeat; regular playing
alone is a groove, not evidence that a melody has been learned.
"""
from collections import deque
from .engine import SR


class RiffMemory:
    def __init__(self):
        self.reset()

    def reset(self):
        self.gestures = deque(maxlen=32)
        self.shape = ()
        self.notes = ()
        self.spacing = ()
        self.confidence = 0.
        self.last_match = None
        self.beat = SR * .5
        self.following = False

    def observe(self, note, frame):
        if self.gestures and frame - self.gestures[-1][1] > 4 * self.beat:
            self.gestures.clear()
            self.following = False
        if self.gestures and frame - self.gestures[-1][1] <= .03 * SR:
            # A chord is one gesture, with a deterministic upper melody note.
            old, when = self.gestures[-1]
            self.gestures[-1] = (max(old, note), when)
        else:
            self.gestures.append((note, frame))

    def update(self, clock, beat):
        self.beat = beat
        events = tuple(self.gestures)
        self.following = False
        age = clock - events[-1][1] if events else float('inf')
        if age <= 2 * beat:
            for size in range(2, 9):
                if len(events) < max(6, 2 * size):
                    continue
                first, second = events[-2*size:-size], events[-size:]
                a = tuple(n - first[0][0] for n, _ in first)
                b = tuple(n - second[0][0] for n, _ in second)
                if len(set(b)) < 2 or a != b:
                    continue
                times_a = tuple(y[1]-x[1] for x,y in zip(first,first[1:]))
                times_b = tuple(y[1]-x[1] for x,y in zip(second,second[1:]))
                if not all(.1*beat <= y <= 4*beat and abs(x-y) <= max(.035*SR,.16*x)
                           for x,y in zip(times_a,times_b)):
                    continue
                # The boundary between repetitions must be plausible too.
                boundary = second[0][1]-first[-1][1]
                if not .1*beat <= boundary <= 4*beat:
                    continue
                self.shape = b
                self.notes = tuple(n for n,_ in second)
                self.spacing = tuple(t/beat for t in (*times_b,boundary))
                self.confidence = 1.
                self.last_match = second[-1][1]
                self.following = True
                return
        # Keep a brief memory for the answer after the player lets go, but
        # do not claim to follow an old riff while new unrelated notes arrive.
        if self.last_match is not None and clock-self.last_match > 16*beat:
            self.shape = self.notes = self.spacing = ()
            self.confidence = 0.
            self.last_match = None

    def available(self, clock):
        return bool(self.shape and self.last_match is not None
                    and clock-self.last_match <= 16*self.beat)
