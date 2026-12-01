"""Silent, reversible starting setups and plain-language runtime summaries."""
from dataclasses import replace
from .factory_sounds import factory_sounds
from .pattern_library import factory_patterns
from .drums import drum_patterns
from .duet import DuetSettings

PATHS = {
    'instrument': ('Play an instrument', 'Hearth voice',
                   'Prepared the approved marimba. Play MIDI, click a key, or focus the piano and press Enter. Shape the voice in Sound.'),
    'groove': ('Build a groove', 'Hearth waltz',
               'Prepared a 3/4 melody and drum groove at 104 BPM. Press Play Together below, then edit Drums or Sequence. Loading stays silent.'),
    'partner': ('Improvise with a partner', 'Bram and Pip',
                'Duet follows your playing in C major pentatonic. Play a melody using the white keys, then leave a gap. Compare Lead only / Partner only / Together in Duet.'),
}


def starter_pipeline(path):
    sounds={entry.pipeline.name:entry.pipeline for entry in factory_sounds()}
    if path=='instrument':return sounds['Approved Wood']
    if path=='partner':return sounds['Wood and Lantern']
    if path=='groove':
        sound=sounds['Lantern Keys']
        melody=next(entry.pattern for entry in factory_patterns() if entry.name=='Lantern Waltz')
        return replace(sound,name='Hearth waltz',sequence=melody,
                       drums=drum_patterns()["Bram's Table / 3/4"],
                       arp=replace(sound.arp,enabled=False,bpm=104),duet=DuetSettings())
    raise ValueError('Choose an instrument, groove or partner starting point.')


def performance_summary(*, sequence, drums, arp_enabled, arp_active, duet, partner_active,
                        audition, settings, transitions, fx_enabled, midi_connected, continuing=False):
    """Only observed running flags count as running; an enabled module can wait."""
    parts=[f'Drums: {"running" if drums else "stopped"}',f'Sequence: {"running" if sequence else "stopped"}',
           'Arp: '+('running' if arp_active else 'waiting' if arp_enabled else 'off')]
    if duet.enabled:
        source='sequence' if duet.follow=='Sequencer' else 'your playing'
        parts.append('Duet: '+('continuing' if continuing and partner_active else 'responding' if partner_active else 'waiting')+' / '+source)
    else:parts.append('Duet: off')
    routing=' | '.join(parts)
    if audition!='Together':routing+=' | Listen: '+audition
    learning_on=settings.adaptive or settings.predictive or settings.predictive_fx
    learning='paused' if learning_on and settings.freeze_learning else 'on' if learning_on else 'off'
    target='Duet' if duet.enabled else 'arp' if arp_enabled else 'no note player enabled'
    prediction=('on / '+target+f' / influence {settings.arp_influence:.0%}'+(' / gathering notes' if transitions<4 else ' / model ready')) if settings.predictive else 'off'
    detail=f'Note prediction: {prediction}. Learning: {learning}. FX: {"on" if fx_enabled else "bypassed"}. MIDI: {"connected" if midi_connected else "not connected"}.'
    return routing,detail
