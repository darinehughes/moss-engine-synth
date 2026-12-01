"""Musical reply lengths; scheduling still belongs to the audio owner."""
from .time_signatures import checked_meter

CONTINUATIONS = ('Short reply', '1 bar', '4 bars', 'Until Stop')


def reply_beats(choice, meter='4/4', *, export=False):
    quarters=checked_meter(meter).quarters
    if type(choice) is not str or choice not in CONTINUATIONS:
        raise ValueError('Choose Short reply, 1 bar, 4 bars or Until Stop.')
    if choice=='Short reply':return 2.
    if choice=='Until Stop' and not export:return None
    return quarters*(1 if choice=='1 bar' else 4)
