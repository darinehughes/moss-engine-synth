"""Shared musical meter; tempo always counts quarter notes per minute."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Meter:
    numerator: int
    denominator: int
    steps: int
    beat_groups: tuple
    bass_groups: tuple
    midi_clicks: int

    @property
    def quarters(self):return self.numerator*4/self.denominator


METERS={
    '4/4':Meter(4,4,16,(2,2,2,2),(4,4),24),
    '3/4':Meter(3,4,12,(2,2,2),(2,2,2),24),
    '6/8':Meter(6,8,12,(3,3),(3,3),36),
    '5/4':Meter(5,4,20,(2,2,2,2,2),(6,4),24),
    '7/8':Meter(7,8,14,(2,2,3),(2,2,3),12),
}


def checked_meter(value):
    if type(value) is not str or value not in METERS:raise ValueError('Choose 4/4, 3/4, 6/8, 5/4 or 7/8.')
    return METERS[value]
