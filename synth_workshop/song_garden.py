"""A bounded musical arrangement for the existing chord/bass companion.

Runs on its sample clock; uses the existing voices, capture and immutable
prediction plan. No I/O, training, threads or timers. Old roles never enter here.
"""
from .backing import PARENT_SCALES, NAMES
from .time_signatures import checked_meter
from .jam_styles import PHRASING, style_for, tick_frames

STAGES=('Seed','Roots','Bloom','Breathe')
# These degrees form consonant triads in both major and natural minor.
# Human chord evidence can still introduce the other diatonic degrees.
PROGRESSIONS=((0,5,3,4,0,5,3,4),(0,3,5,4,0,3,5,4),(0,5,3,4,3,5,0,4))


def stage_for(bar,section=''):
    if section in ('Chorus','Return'):return 2
    if section=='Bridge':return 1
    if section in ('Breakdown','Outro','Final chord'):return 3
    position=bar%8
    return 0 if position==0 else 1 if position<3 else 2 if position<6 else 3


def harmony(b,bar,held,plan,new_input):
    scale=PARENT_SCALES[b.settings.scale];key=b.settings.key
    progression=PROGRESSIONS[b.settings.seed%len(PROGRESSIONS)]
    style=style_for(b.settings.behavior)
    planned=b.form.degree(bar,progression[bar%8],PHRASING.get(b.settings.behavior))
    triads=[tuple((key+scale[(d+j)%7])%12 for j in (0,2,4)) for d in range(7)]
    b.forecast=None
    if plan is not None and plan.use and plan.use[b._index%len(plan.use)]:
        b.forecast=b._melody+plan.intervals[b._index%len(plan.intervals)]
    # The authored harmonic journey continues during gaps. New notes and held
    # chords steer it immediately, instead of replaying a fixed backing track.
    evidence=tuple(held) or ((b._melody,) if new_input else ())
    motif=b.riff.notes if b.riff.following else ()
    preferences=b.preferred_degrees  # One immutable profile snapshot per chord.
    if b.handoff.phase=='leading':
        evidence=()
        motif=b.handoff.notes
    def score(degree):
        pcs=triads[degree]
        return ((4 if degree==planned else 0)+sum(3 if n%12 in pcs else -2 for n in evidence)
                +(.75*preferences[degree] if len(preferences)==7 else 0.)
                +(b.settings.adventure if b.forecast is not None and b.forecast%12 in pcs else 0)
                +sum(1.5 if n%12 in pcs else -.5 for n in motif)/max(1,len(motif))*5
                -(3 if (pcs[2]-pcs[0])%12==6 else 0))
    b._degree=(planned if b.form.section in ('Outro','Final chord')
               else max(range(7),key=lambda d:(score(d),-d)))
    pcs=triads[b._degree];root=pcs[0]
    color_note=(key+scale[(b._degree+1)%7])%12
    extension=' add9'
    if style is not None and (style.seventh or b.settings.behavior in ('Afrobeat circle','House circle')):
        color_note=(key+scale[(b._degree+6)%7])%12
        extension=' maj7' if (color_note-root)%12==11 else '7'
    elif b.settings.behavior in ('Dub yard','Desert blues'):
        color_note=(key+scale[(b._degree+3)%7])%12
        extension=' add11'
    if (color_note-root)%12==1:
        # Keep the color in key without a close flat-nine against the root.
        color_note=(key+scale[(b._degree+3)%7])%12
        extension=' add11'
    color=tuple(dict.fromkeys((*pcs,color_note)))
    melody=b.handoff.notes[0] if b.handoff.phase=='leading' else b._melody
    anchor=max(46,min(64,melody+(-10 if b.settings.register=='Below' else 5)))
    if b.form.section=='Chorus':anchor+=4
    if b.form.section=='Breakdown':anchor-=4
    candidates=[]
    for low in range(36,73):
        if low%12 not in color:continue
        closed=tuple(n for n in range(low,low+12) if n%12 in color)
        if len(closed)!=4:continue
        opened=tuple(sorted((closed[0],closed[2],closed[1]+12,closed[3]+12)))
        if opened[-1]<=90:candidates.append(opened)
    def cost(notes):
        motion=sum(abs(a-c) for a,c in zip(notes,b._previous)) if b._previous else 0
        return abs(sum(notes)/4-anchor)+.3*motion+sum(n in held for n in notes)*3
    notes=min(candidates,key=lambda ns:(cost(ns),ns))
    quality='dim' if (pcs[2]-root)%12==6 else ('m' if (pcs[1]-root)%12==3 else '')
    b.harmony_label=NAMES[root]+quality+extension
    return root,pcs,notes


def release_figures(b):
    for note in b._song_notes:b.synth.note_off(note)
    b._song_notes.clear()
    b.form.pickup=None


def _cadence(b,beat,held,bar,position,ticks):
    """A whole bar of dominant, then a sustained tonic. Keep the lead free."""
    if position:
        return
    b.handoff.reset()
    b.invitation.interrupt()
    release_figures(b)
    b._release_chord()
    b._release_bass()
    root,pcs,notes=harmony(b,bar,held,None,False)
    b._root,b._pcs,b._voicing,b._previous=root,pcs,notes,notes
    # Close the last chord on an unambiguous triad, without its tension note.
    if b.form.section=='Final chord':
        b._voicing=tuple(note for note in notes if note%12 in pcs)
        b.harmony_label=NAMES[root]+('m' if (pcs[1]-root)%12==3 else '')
    duration=max(1,round(ticks*.5*beat*.9))
    b._chord_off=b._bass_off=b._clock+duration
    for note in b._voicing:
        b._emit(b.synth,note,max(32,min(80,round(b._velocity*.65))),duration)
    b._bass_note=36+root
    b._emit(b.bass,b._bass_note,max(36,min(88,round(b._velocity*.77))),duration)


def tick(b,beat,held,plan):
    groups=checked_meter(b._meter).bass_groups
    ticks=sum(groups);position=b._index%ticks;bar=b._index//ticks
    b.riff.update(b._clock,beat)
    b.form.remember(b,beat)
    if position==0:
        if not b.form.begin_bar(b,bar,ticks):
            release_figures(b)
            b._release_chord()
            b.panic(release=True)
            return
        b.last_bar_frame=b._clock
    section=b.form.section
    stage=stage_for(bar,section);b.song_stage=STAGES[stage]
    role=b.settings.behavior
    style=style_for(role)
    feel=PHRASING.get(role)
    alternate=bar%2==1
    chord_slots=style.slots('chords',ticks,feel.chords if alternate else ()) if style else ()
    bass_slots=style.slots('bass',ticks,feel.bass if alternate else ()) if style else ()
    step=tick_frames(role,b._index,ticks,beat)
    b.handoff.tick(b,beat,ticks)
    b.rhythm.tick(b,beat,held,step)
    if section in ('Outro','Final chord'):
        _cadence(b,beat,held,bar,position,ticks)
        b._index+=1;b._next+=step
        return
    performance=b.rhythm.performance;energy=performance.energy
    driving=performance.supporting or performance.engaged
    joining=driving and not b._band_joined
    b._band_joined=driving
    if joining:
        b._refresh=True;b._band_join_until=b._clock+round(2*beat)
    if driving and b._clock<b._band_join_until and not performance.returning:performance.label='Band: joining your theme'
    elif b.riff.following:
        performance.label='Band: lifting your riff' if energy>=.75 else 'Band: following your riff'
    elif len(b.riff.gestures)>=2 and performance.active and not performance.supporting:
        performance.label='Band: learning your riff'
    touch=performance.velocity if driving else b._velocity
    new_input=b._source_revision!=b._voiced_revision
    if b.handoff.phase=='leading':new_input=False
    refresh=b._refresh or (position%2==0 and new_input)
    if position==0 or refresh or style is not None and position in chord_slots:
        b._refresh=False
        root,pcs,notes=harmony(b,bar,held,plan,new_input)
        changed=notes!=b._voicing
        b._root,b._pcs=root,pcs
        chord_due=(position==0 or changed or joining) if style is None else position in chord_slots
        if style is None or chord_due:b._voiced_revision=b._source_revision
        if chord_due:
            if style is None or notes!=b._previous:release_figures(b)
            b._release_chord()
            b._voicing=b._previous=notes
            duration=max(1,round((ticks-position)*.5*beat*.92))
            if style is not None:duration=max(1,round(beat*style.chord_gate))
            b._chord_off=b._clock+duration
            strength=max((.58,.66,.76,.48)[stage],.66 if driving else 0.)
            velocity=max(32,min(88,round(touch*strength*(1+.18*energy))))
            for note in notes:b._emit(b.synth,note,velocity,duration)
    starts=tuple(sum(groups[:i]) for i in range(len(groups)))
    busy=sum(frame>b._clock-round(beat) for frame,_ in performance.onsets)>=3
    bass_due=joining or (stage>0 or driving) and (position in starts or (stage==2 and position%2 and (not busy or driving) and b._rand()<b.settings.density*(.45+.2*energy)))
    if style is not None:bass_due=position in bass_slots
    if section=='Breakdown' and not driving:bass_due=position==0
    if bass_due:
        b._release_bass()
        pc=b._root if position==0 or stage==3 or joining else b._pcs[2 if position in starts else 1]
        if style is not None:pc=b._pcs[style.bass_degrees[bass_slots.index(position)%len(style.bass_degrees)]]
        pool=[n for n in range(36,53) if n%12==pc]
        target=40 if b._previous_bass is None else b._previous_bass
        note=min(pool,key=lambda n:(abs(n-target),n))
        duration=max(1,round(beat*(1.6 if stage==3 else .72)))
        if style is not None:duration=max(1,round(beat*style.bass_gate))
        b._bass_note=b._previous_bass=note;b._bass_off=b._clock+duration
        b._emit(b.bass,note,max(35,min(96,round(touch*.82*(1+.18*energy)))),duration)
    slots=((ticks-2,),tuple(range(1,ticks,4)),tuple(range(1,ticks,2)),(ticks-1,))[stage]
    if style is not None:
        # Leave the groove's comping attacks clear. Replies belong in its gaps.
        slots=style.slots('chords',ticks,feel.answer)
        slots=tuple(n for n in slots if n not in chord_slots)
    handing=b.handoff.phase!='following'
    invited,steps=(True,None) if handing else b.invitation.update(b,beat,held,ticks)
    if b.invitation.label:performance.label=b.invitation.label
    if steps is not None:b.invitation.play(b,beat,held,steps)
    if handing:b.handoff.play(b,beat,held,ticks)
    if b.handoff.label:performance.label=b.handoff.label
    if not invited:
        invited=b.form.variation(b,beat,held,plan,bar,position,chord_slots)
    space=performance.space_at(b._clock,beat) if b.rhythm.predictive and driving else not busy
    if not invited and position in slots and (space or position==ticks-1 and not driving) and b._rand()<b.settings.density:
        # One upper figure voice, with at most one overlapping release. It
        # never steals the sustained chord's key or trains the input predictor.
        pool=[n for n in range(max(60,b._melody-2),91) if n%12 in b._pcs and n not in b._voicing and n not in held]
        if pool:
            shape=(0,2,1,3,2,0,4,1)[b._index%8]
            target=b._melody+7+shape*2
            if b.riff.following:
                target=b._melody+7+b.riff.shape[b._index%len(b.riff.shape)]
            if plan is not None and plan.use and plan.use[b._index%len(plan.use)]:
                b.forecast=b._melody+plan.intervals[b._index%len(plan.intervals)]
                target+=(b.forecast-b._melody)*b.settings.adventure
            note=min(pool,key=lambda n:(abs(n-target),n))
            if note in b._song_notes:b.synth.note_off(note)
            if len(b._song_notes)>=2:
                oldest=min(b._song_notes,key=b._song_notes.get);b.synth.note_off(oldest);del b._song_notes[oldest]
            duration=max(1,round(beat*(.55 if stage==2 else .9)))
            b._song_notes[note]=b._clock+duration
            b._emit(b.synth,note,max(28,min(74,round(b._velocity*(.48 if stage==3 else .68)))),duration)
    b._index+=1;b._next+=step
