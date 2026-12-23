"""A compact, reversible performance gesture; all methods run on Tk's thread."""
import math
import tkinter as tk
from .jam_styles import GROWING_BEHAVIORS
from .horizon_voice import HORIZONS
from tkinter import ttk
from .mesi_journey import journey, stage


class MesiControl:
    def __init__(self, root, app):
        self.app = app
        self.amount = tk.DoubleVar(root, 0.)
        self.caption = tk.StringVar(root, 'Hearth')
        self.listening = tk.StringVar(root, 'Band: ready for your first note')
        self.base = self.result = None
        self.pending = None
        self.applying = False

    def current(self):
        return (self.app.effects.current(), self.app.generative_panel.current(),
                self.app.live.duet_settings)

    def build(self, parent):
        self.frame = ttk.Frame(parent, style='Card.TFrame')
        self.frame.pack(fill='x', pady=(6,0))
        self.frame.columnconfigure(1, weight=1)
        ttk.Label(self.frame, text='GET MESI', style='CardHeading.TLabel').grid(row=0,column=0,padx=(0,12))
        self.scale = ttk.Scale(self.frame, from_=0, to=100, variable=self.amount,
                               command=self.request, takefocus=True)
        self.scale.grid(row=0,column=1,sticky='ew')
        ttk.Label(self.frame,textvariable=self.caption,width=14,style='CardAccent.TLabel').grid(row=0,column=2,padx=8)
        self.home = ttk.Button(self.frame,text='Back home',command=lambda:self.request(0))
        self.home.grid(row=0,column=3)
        ttk.Label(self.frame,text='Hearth  /  Wander  /  Wild  /  Otherworldly',
                  style='Hint.TLabel').grid(row=1,column=0,columnspan=2,sticky='w')
        self.status_label = ttk.Label(self.frame,textvariable=self.listening,style='CardAccent.TLabel')
        self.status_label.grid(row=1,column=2,columnspan=2,sticky='e')
        self.turn = turn = ttk.Frame(self.frame,style='Card.TFrame')
        turn.grid(row=2,column=0,columnspan=2,sticky='w',pady=(5,0))
        self.follow_button=ttk.Button(turn,text='Follow me',command=lambda:self.handoff(False))
        self.follow_button.pack(side='left',padx=(0,8))
        self.lead_button=ttk.Button(turn,text='Take the lead',command=lambda:self.handoff(True))
        self.lead_button.pack(side='left')
        self.finish_button=ttk.Button(turn,text='Finish song',command=self.finish_song)
        self.finish_button.pack(side='left',padx=8)
        self.turn_hint=tk.StringVar(self.app.root,'Play a short phrase, then hand it over.')
        self.turn_label=ttk.Label(self.frame,textvariable=self.turn_hint,style='Hint.TLabel')
        self.turn_label.grid(
            row=2,column=2,columnspan=2,sticky='e',pady=(5,0))

    def finish_song(self):
        self.app.live.cancel_scene()
        if self.app.live.runtime.finish_song():
            self.app.status.set('Ending on the next bar. Let the last chord ring, then play to begin again.')

    def handoff(self, enabled):
        # Existing output only. Never open devices or change the chosen sound.
        accepted=self.app.live.runtime.set_band_lead(enabled)
        self.app.status.set(
            ('Band turn requested: two bars, starting at the next bar. Play over it, or repeat a riff to lead again.'
             if enabled else 'Follow me: the band returns behind your playing.')
            if accepted else 'The band is busy clearing notes. Play a phrase and try again.')

    def request(self, value):
        value = float(value)
        if not math.isfinite(value) or not 0<=value<=100:
            raise ValueError('Get MESI needs a value from 0 to 100.')
        if self.base is None:
            self.base = self.current()
        self.amount.set(value)
        self.caption.set(stage(value/100))
        self.pending = value/100

    def reset(self):
        if self.applying:
            return
        self.base = self.result = self.pending = None
        self.amount.set(0.)
        self.caption.set('Hearth')

    def flush(self):
        """Coalesce dragging to one update per UI poll; save flushes it too."""
        if self.pending is None:
            return
        amount, self.pending = self.pending, None
        result = journey(self.base, amount)
        self.applying = True
        try:
            fx, gen, duet = result
            app = self.app
            if app.effects.current()!=fx:
                # The established live FX gesture path preserves notes/tails.
                app.apply_soundscape_frame(fx)
            if app.generative_panel.current()!=gen:
                app.generative_panel.apply(gen, notify=False)
                app.live.set_generative(gen)
            if app.live.duet_settings!=duet:
                app.live.set_duet(duet)
            app._mark_sound_edited()
            self.result = result
            app.status.set('Back home: your starting sound restored.' if amount==0 else
                           'Get MESI: '+stage(amount)+'. Back home restores this journey; Save my sound keeps this version.')
        finally:
            self.applying = False

    def refresh(self):
        # Direct settings paths (e.g. MIDI learn) can bypass ordinary callbacks.
        if self.result is not None and self.current()!=self.result:
            self.reset()
        duet = self.app.live.duet_settings
        runtime = self.app.live.runtime.duet
        solo_horizon = (not duet.enabled and
            getattr(getattr(self.app, 'base_preset', None),'instrument',None) in HORIZONS)
        if hasattr(self, 'turn') and solo_horizon != getattr(self, '_solo_horizon', False):
            self._solo_horizon = solo_horizon
            for control in (self.turn, self.turn_label):
                control.grid_remove() if solo_horizon else control.grid()
        if not duet.enabled:
            text = 'Solo / hold a chord and move the blend' if solo_horizon else 'Solo / choose a Song Garden for the band'
        elif duet.behavior not in GROWING_BEHAVIORS:
            text = runtime.activity
        elif not runtime.snapshot[0]:
            text = 'Band: ready for your first note'
        else:
            text = runtime.backing.handoff.label or runtime.backing.rhythm.performance.label
        if self.listening.get()!=text:
            self.listening.set(text)
        if hasattr(self,'lead_button'):
            backing=runtime.backing
            phase,bars=backing.handoff.snapshot
            garden=duet.enabled and duet.mode=='Chords & bass' and duet.behavior in GROWING_BEHAVIORS
            ready=garden and runtime.snapshot[0] and duet.density>0 and len(backing.riff.gestures)>=2
            self.lead_button.state(['!disabled'] if ready and phase=='following' else ['disabled'])
            self.follow_button.state(['!disabled'] if phase!='following' else ['disabled'])
            self.lead_button.configure(text='Next bar...' if phase=='queued' else
                                       f'Band leads / {bars} bar'+('s' if bars!=1 else '') if phase=='leading' else 'Take the lead')
            hint=('Two bars, then your lead again.' if phase!='following' else
                  'Choose a Song Garden for the band.' if not garden else
                  'Play over it; repeat a riff to lead again.' if ready else
                  'Play a short phrase, then hand it over.')
            if hasattr(self,'finish_button'):
                self.finish_button.state(['!disabled'] if garden and runtime.snapshot[0] and not backing.form.ending else ['disabled'])
                if garden and runtime.snapshot[0]:
                    section,cue=backing.form.snapshot
                    hint='  /  '.join(s for s in (section,cue or backing.harmony_label,f'{runtime._bpm:.0f} BPM') if s)
            if self.turn_hint.get()!=hint:self.turn_hint.set(hint)
