"""An optional, session-local guide using the existing sound and song controls."""
import tkinter as tk
from tkinter import ttk


STEPS = ('Choose a sound', 'Play a little idea', 'Keep your moment',
         'Shape your song', 'Hear what you made')


class FirstSongGuide:
    def __init__(self, root, app):
        self.root, self.app = root, app
        self.active = self.visible = False
        self.step = 0
        self.moment = None
        self.awaiting_keep = self.pending_add = False
        self.pending_action = None
        self.title = tk.StringVar(root, '')
        self.hint = tk.StringVar(root, '')
        self.message = tk.StringVar(root, '')
        self.sound = tk.StringVar(root, 'My current sound')
        self._signature = None

    def build(self, parent):
        self.frame = ttk.Frame(parent, padding=(10, 7), style='Card.TFrame', relief='ridge', borderwidth=2)
        self.frame.columnconfigure(0, weight=1)
        head = ttk.Frame(self.frame, style='Card.TFrame');head.grid(row=0, column=0, sticky='ew')
        head.columnconfigure(0, weight=1)
        ttk.Label(head, textvariable=self.title, style='CardAccent.TLabel').grid(row=0, column=0, sticky='w')
        ttk.Button(head, text='Hide guide', command=self.hide).grid(row=0, column=1, padx=(10, 0))
        self.hint_label = ttk.Label(self.frame, textvariable=self.hint, style='Hint.TLabel', wraplength=790)
        self.hint_label.grid(row=1, column=0, sticky='ew', pady=(3, 4))
        self.chooser = ttk.Frame(self.frame, style='Card.TFrame')
        ttk.Label(self.chooser, text='Sound', style='Card.TLabel').pack(side='left', padx=(0, 8))
        choices = ('My current sound',)+tuple(s.name for s in self.app.playroom.performance.scenes)
        self.combo = ttk.Combobox(self.chooser, textvariable=self.sound, values=choices, state='readonly', width=30)
        self.combo.pack(side='left');self.combo.bind('<<ComboboxSelected>>', self.choose_sound)
        buttons = ttk.Frame(self.frame, style='Card.TFrame');buttons.grid(row=3, column=0, sticky='w', pady=3)
        self.back_button = ttk.Button(buttons, text='Back', command=self.back)
        self.back_button.pack(side='left', padx=(0, 6))
        self.primary = ttk.Button(buttons, text='', command=self.next, style='Play.TButton')
        self.primary.pack(side='left', padx=(0, 6))
        self.secondary = ttk.Button(buttons, text='', command=self.extra)
        self.secondary.pack(side='left', padx=(0, 6))
        ttk.Button(buttons, text='Show me where', command=self.locate).pack(side='left')
        self.message_label = ttk.Label(self.frame, textvariable=self.message, style='Hint.TLabel', wraplength=790)
        self.message_label.grid(row=4, column=0, sticky='ew')
        self.frame.bind('<Configure>', self.resize)
        self.refresh()

    def resize(self, event):
        width = max(240, event.width-24)
        self.hint_label.configure(wraplength=width)
        self.message_label.configure(wraplength=width)

    def start(self):
        if not self.active:
            self.active = True
            self.step = 0;self.moment = None
            self.awaiting_keep = self.pending_add = False
            self.pending_action = None
            self.sound.set('My current sound');self.message.set('')
        self.visible = True
        self.frame.pack(side='top', fill='x', pady=(5, 0))
        self.refresh();self.locate()

    def hide(self):
        self.visible = False;self.frame.pack_forget()
        self.app._fit_window()

    def finish(self):
        self.recover_empty_song()
        if self.step != 4:self.refresh();return
        self.active = False;self.hide()
        self.app.status.set('Your song is saved. Keep playing, keep more moments, and add them whenever you like.')

    def choose_sound(self, event=None):
        name = self.sound.get()
        if name != 'My current sound':
            panel = self.app.playroom.performance
            panel.choice.set(name);panel.load()
            self.message.set(self.app.status.get())

    def locate(self):
        if self.step < 3 and not (self.step == 2 and self.moment):
            self.app.set_workspace('Playroom',remember=False,update_mode=False)
            if self.step==1 and hasattr(self.app.playroom,'tools_visible') and not self.app.playroom.tools_visible:self.app.playroom.toggle_tools()
            self.app.playroom.canvas.yview_moveto(0)
            if self.step==1 and hasattr(self.app.playroom,'tools_visible'):
                room=self.app.playroom;self.app.root.update_idletasks()
                y=room.play_button.winfo_rooty()-room.content.winfo_rooty()-12
                height=room.content.winfo_reqheight()
                if type(y) is int and type(height) is int and height>0:room.canvas.yview_moveto(max(0,y)/height)
        else:
            self.app.show_page('moments')
            if self.moment:
                self.app.moments.search.set('')
                self.app.moments._preferred = self.moment
            if self.step >= 3:self.root.after_idle(self.locate_song)

    def locate_song(self):
        if not self.visible or self.step < 3:return
        panel = self.app.moments
        if self.moment in panel.sketch.moments:
            panel.select_part(panel.sketch.moments.index(self.moment))
        # Scroll to the arrangement itself, not back to the library above it.
        self.root.update_idletasks()
        canvas, host = self.app.editor_canvas, self.app.editor_host
        y = panel.timeline.frame.winfo_rooty()-host.winfo_rooty()
        height = host.winfo_reqheight()
        if type(y) is int and type(height) is int and height > 0:
            canvas.yview_moveto(max(0, y-8)/height)

    def back(self):
        if self.awaiting_keep or self.pending_add:return
        self.step = max(0, self.step-1);self.message.set('')
        self.refresh();self.locate()

    def next(self):
        self.recover_empty_song()
        if self.awaiting_keep or self.pending_add:return
        if self.step == 0:
            self.step = 1;self.message.set('');self.refresh();self.locate()
        elif self.step == 1:
            # The existing Keep path reports empty capture, write failure and Retry.
            self.app.keep_that()
            if not self.awaiting_keep:self.message.set(self.app.keep_status.get())
        elif self.step == 2:
            if self.moment:self.add_moment()
            else:self.app.keep_that()
        elif self.step == 3:
            if self.app.moments.future is None:
                self.step = 4;self.message.set('');self.refresh();self.locate()
        else:
            self.app.moments.replay_song();self.browser_started('replay')

    def extra(self):
        self.recover_empty_song()
        if self.step <= 1:self.try_phrase()
        elif self.step == 2:self.locate()
        elif self.step == 3:
            self.app.moments.play_part();self.browser_started('replay')
        else:
            self.app.moments.export()
            if not self.browser_started('export'):
                self.message.set('Export cancelled. Your song and original moments are still saved.')

    def recover_empty_song(self):
        if self.active and self.step >= 3 and not self.app.moments.sketch.clips:
            self.step = 2
            self.message.set('Your song is empty. Add your kept moment again; the recording is still safe.')

    def browser_started(self, kind):
        panel = self.app.moments
        if panel.future is not None and panel._kind == kind:
            self.pending_action = kind;self.message.set(panel.status.get());return True
        return False

    def browser_finished(self, kind):
        if self.active and self.pending_action == kind:
            self.pending_action = None
            self.message.set(self.app.moments.status.get())

    def try_phrase(self):
        # Explicit user audition through the same captured live path as MIDI.
        # Silent test mode never opens an output or pretends to have recorded.
        if self.app.silent:
            self.message.set('Silent mode: no audio is played or recorded. Use normal launch to try an idea.')
            return
        from .engine import make_preview
        from .performance_scenes import fit_preview
        try:
            preset = self.app.current()
            events = make_preview(preset, self.app.root_note, 'Little coastal phrase', float(self.app.bpm.get()))
            events = fit_preview(events, self.app.live.duet_settings)
            self.app._stop_preview();self.app.live.set_preset(preset)
            self.app.live.play_preview(events)
            self.message.set('Listen, or play your own notes. Then press KEEP THAT! STOP / Esc ends playback.')
        except (OSError, ValueError, RuntimeError, tk.TclError) as error:
            self.app.live.stop();self.message.set('Could not play: '+str(error)+'. Open No sound? on Play for help.')

    def keep_started(self):
        if not self.active or self.step not in (1, 2):return
        self.awaiting_keep = True;self.step = 2;self.moment = None
        self.message.set('Saving your moment. You can keep playing.');self.refresh()

    def keep_finished(self, path, error):
        if not self.active or not self.awaiting_keep:return
        self.awaiting_keep = False
        if error is not None:
            self.message.set('Your moment is still held for Retry. '+str(error))
        else:
            self.moment = path.name
            self.message.set('Moment saved. Next, add it to your song. Existing parts will stay in place.')
        self.refresh()

    def add_moment(self):
        panel = self.app.moments
        if panel.future is not None:return
        if not panel._song_loaded:
            self.message.set('The song could not be opened. Check the message in Songs & moments before adding.');self.locate();return
        if self.moment not in panel.rows:
            self.message.set('Finding your kept moment. If it is missing, restore its Keep folder and press Refresh.')
            panel.refresh(self.moment);return
        if self.moment in panel.sketch.moments:
            self.step = 3;self.refresh();self.locate();return
        panel.search.set('');panel.tree.selection_set(self.moment)
        panel.selected();panel.add()
        self.pending_add = panel.future is not None and panel._kind == 'sketch'
        self.message.set('Adding your moment...' if self.pending_add else panel.status.get())
        self.refresh()

    def song_finished(self, error=None):
        if not self.active or not self.pending_add:return
        self.pending_add = False
        if error is not None:
            self.message.set('Could not add your moment. Your saved recording is safe. '+str(error))
        elif self.moment in self.app.moments.sketch.moments:
            self.step = 3
            self.message.set('Added and saved. Try Repeat, or keep the whole moment as it is.')
            if self.visible:self.locate()
        self.refresh()

    def refresh(self):
        if not hasattr(self, 'frame'):return
        self.recover_empty_song()
        panel = self.app.moments
        busy = self.awaiting_keep or self.pending_add
        waiting = panel.future is not None
        signature = (self.step, self.moment, busy, waiting, self.active, self.app.take_writer.pending is not None)
        if signature == self._signature:return
        self._signature = signature
        self.title.set(f'MAKE MY FIRST SONG  /  {self.step+1} of 5: {STEPS[self.step]}')
        hints = (
            'Keep your current sound, or choose one below. You can change your mind later.',
            'Play a few piano keys below or use your MIDI keyboard. No Record button needed. Like what you hear? Keep it.',
            'KEEP THAT! saves up to the last minute of playing. Wait for Saved, then add that moment to your song.',
            'Your part is selected below. Drag START / END to keep the best bit. Repeat it, or drag parts into order. Undo is there if you need it.',
            'Press Play my song to listen. Export song WAV saves an audio file to share. Your arrangement is already saved; come back to add more moments.')
        self.hint.set(hints[self.step])
        labels = ('Use this sound', 'KEEP THAT!', 'Add to my song' if self.moment else 'Retry KEEP THAT!', 'Ready to listen', 'Play my song')
        self.primary.configure(text='Saving...' if busy else labels[self.step])
        blocked = busy or (self.step >= 2 and waiting)
        self.primary.state(['disabled'] if blocked else ['!disabled'])
        self.back_button.state(['disabled'] if self.step == 0 or busy else ['!disabled'])
        self.secondary.configure(text=('Try a phrase', 'Try a phrase', 'Show my moment', 'Play this part', 'Export song WAV...')[self.step])
        self.secondary.state(['disabled'] if busy or (self.step >= 2 and waiting) else ['!disabled'])
        if self.step == 0:self.chooser.grid(row=2, column=0, sticky='w', pady=3)
        else:self.chooser.grid_remove()
        if not hasattr(self, 'done'):
            self.done = ttk.Button(self.frame, text='Finish guide / keep creating', command=self.finish)
        if self.step == 4:self.done.grid(row=5, column=0, sticky='w', pady=(3, 0))
        else:self.done.grid_remove()
