"""UI-thread-only MIDI key feedback; no timers or audio work."""


class MidiKeyFeedback:
    def __init__(self, held):
        self.held = held
        self.flashes = {}

    def receive(self, event, now):
        if event.get('reset'):
            self.held.clear()
            self.flashes.clear()
        elif 'reset_channel' in event:
            channel = event['reset_channel']
            self.held.difference_update(key for key in tuple(self.held) if key[0] == channel)
            self.flashes = {key: end for key, end in self.flashes.items() if key[0] != channel}
        else:
            key = (event['channel'], event['note'])
            if event['on']:
                self.held.add(key)
                self.flashes[key] = now + .14
            else:
                self.held.discard(key)

    def advance(self, now):
        expired = [key for key, end in self.flashes.items() if end <= now]
        for key in expired:
            del self.flashes[key]
        return bool(expired)

    def notes(self, now):
        return {note for _, note in self.held} | {note for (_, note), end in self.flashes.items() if end > now}


def follow_base(note, base):
    """Keep the current octave if possible; follow only accepted input notes."""
    if base <= note <= base + 12:
        return base
    return max(36, min(84, note // 12 * 12))
