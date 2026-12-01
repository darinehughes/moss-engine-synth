"""Hearth Memory: native keyboard-friendly catalog and a simple song sketch."""
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
import re
from tkinter import ttk, filedialog
from .moments import MomentLibrary, SongSketch, TimelineClip
from .song_timeline import SongTimeline, song_layout
from dataclasses import replace
from .engine import SR


def catalog(library):
    rows, warnings = library.scan()
    try:
        sketch = library.read_sketch()
    except (OSError, ValueError) as error:
        sketch = None
        warnings.append('Song sketch: '+str(error))
    return rows, warnings, sketch


def clock_text(seconds):
    return f'{int(seconds)//60}:{int(seconds)%60:02d}'


class MomentsPanel:
    def __init__(self, root, app):
        self.root, self.app = root, app
        self.library = MomentLibrary(app.store.directory/'takes')
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='MES-moments')
        self.future = None
        self._kind = None
        self._epoch = 0
        self._replay_epoch = 0
        self._loading_input_serial = 0
        self._refresh_pending = False
        self._preferred = None
        self._loaded = None
        self._opened = False
        self._song_loaded = False
        self._closing = False
        self._replay_data = ()  # Keep large buffers owned by the UI, not freed by audio.
        self.rows = {}
        self.sketch = SongSketch()
        self._undo_song=[];self._redo_song=[];self._history_action='edit'
        self._wave_request=None;self._replay_offset=0;self._song_replay=False
        self.search = tk.StringVar(root, '')
        self.name = tk.StringVar(root, '')
        self.notes = tk.StringVar(root, '')
        self.song_name = tk.StringVar(root, self.sketch.name)
        self.status = tk.StringVar(root, 'Your kept moments appear here. Nothing plays until you press Replay.')
        self.detail = tk.StringVar(root, 'Keep a moment, then give it a name you will remember.')
        self.play_status = tk.StringVar(root, 'Replay stopped. STOP / Esc always works.')
        self.search.trace_add('write', lambda *args: self.filter())

    def build(self, parent):
        frame = self.frame = ttk.Frame(parent, padding=14, style='Card.TFrame')
        frame.grid(row=0, column=0, sticky='ew');frame.columnconfigure(0, weight=1)
        ttk.Label(frame, text='HEARTH MEMORY / SONGS & MOMENTS', style='LoreTitle.TLabel').grid(row=0, column=0, sticky='w')
        ttk.Label(frame, text='1. Choose a moment. 2. Keep the best bit. 3. Build your song.', style='Hint.TLabel').grid(row=1, column=0, sticky='w', pady=(3,10))
        search = ttk.Frame(frame, style='Card.TFrame');search.grid(row=2,column=0,sticky='ew');search.columnconfigure(1,weight=1)
        ttk.Label(search,text='Find a moment',style='Card.TLabel').grid(row=0,column=0,padx=(0,8))
        ttk.Entry(search,textvariable=self.search).grid(row=0,column=1,sticky='ew')
        self.refresh_button=ttk.Button(search,text='Refresh',command=self.refresh)
        self.refresh_button.grid(row=0,column=2,padx=(8,0))
        holder=ttk.Frame(frame,style='Card.TFrame');holder.grid(row=3,column=0,sticky='ew',pady=8);holder.columnconfigure(0,weight=1)
        self.tree=ttk.Treeview(holder,columns=('name','length','recorded'),show='headings',height=6,selectmode='browse',style='Moment.Treeview')
        for key,title,width in (('name','Moment',350),('length','Length',65),('recorded','Kept',160)):
            self.tree.heading(key,text=title);self.tree.column(key,width=width,minwidth=50,stretch=key=='name')
        self.tree.grid(row=0,column=0,sticky='ew')
        scroll=ttk.Scrollbar(holder,orient='vertical',command=self.tree.yview);scroll.grid(row=0,column=1,sticky='ns');self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind('<<TreeviewSelect>>',self.selected)
        self.tree.bind('<Return>',lambda event:self._key(self.replay))
        self.tree.bind('<Double-Button-1>',self._double_replay)
        self.tree.bind('<MouseWheel>',lambda event:self._wheel(self.tree,event))
        edit=ttk.Frame(frame,style='Card.TFrame');edit.grid(row=4,column=0,sticky='ew');edit.columnconfigure(1,weight=1)
        for row,label,variable in ((0,'Moment name',self.name),(1,'Notes / song idea',self.notes)):
            ttk.Label(edit,text=label,style='Card.TLabel').grid(row=row,column=0,sticky='w',padx=(0,8),pady=3)
            entry=ttk.Entry(edit,textvariable=variable);entry.grid(row=row,column=1,sticky='ew');entry.bind('<Return>',lambda event:self._key(self.rename))
        actions=ttk.Frame(frame,style='Card.TFrame');actions.grid(row=5,column=0,sticky='w',pady=8)
        self.action_buttons={}
        for key,label,callback in (('replay','Replay moment',self.replay),('name','Save name + notes',self.rename),('sound','Use this sound',self.recall),('add','Add to song',self.add)):
            b=ttk.Button(actions,text=label,command=callback);b.pack(side='left',padx=(0,6));self.action_buttons[key]=b
        ttk.Label(frame,textvariable=self.detail,style='Hint.TLabel',wraplength=710).grid(row=6,column=0,sticky='ew')
        ttk.Separator(frame,orient='horizontal').grid(row=7,column=0,sticky='ew',pady=12)
        ttk.Label(frame,text="VOYAGER'S SONG",style='CardHeading.TLabel').grid(row=8,column=0,sticky='w')
        song=ttk.Frame(frame,style='Card.TFrame');song.grid(row=9,column=0,sticky='ew',pady=6);song.columnconfigure(1,weight=1)
        ttk.Label(song,text='Song name',style='Card.TLabel').grid(row=0,column=0,padx=(0,8))
        ttk.Entry(song,textvariable=self.song_name).grid(row=0,column=1,sticky='ew')
        self.song_title_button=ttk.Button(song,text='Save song name',command=self.save_song_name);self.song_title_button.grid(row=0,column=2,padx=(8,0))
        self.timeline=SongTimeline(frame,self);self.timeline.frame.grid(row=10,column=0,sticky='ew')
        order_holder=ttk.Frame(frame,style='Card.TFrame');self.order_holder=order_holder;order_holder.grid(row=11,column=0,sticky='ew');order_holder.columnconfigure(0,weight=1)
        self.order=ttk.Treeview(order_holder,columns=('part','length'),show='headings',height=5,selectmode='browse',style='Moment.Treeview')
        self.order.heading('part',text='Play in this order');self.order.heading('length',text='Length')
        self.order.column('part',width=470,minwidth=100);self.order.column('length',width=65,minwidth=50,stretch=False)
        self.order.grid(row=0,column=0,sticky='ew');self.order.bind('<MouseWheel>',lambda event:self._wheel(self.order,event))
        order_scroll=ttk.Scrollbar(order_holder,orient='vertical',command=self.order.yview);order_scroll.grid(row=0,column=1,sticky='ns');self.order.configure(yscrollcommand=order_scroll.set)
        self.order.bind('<<TreeviewSelect>>',self.song_selected)
        order_holder.grid_remove()
        arrange=ttk.Frame(frame,style='Card.TFrame');arrange.grid(row=12,column=0,sticky='w',pady=8)
        self.song_buttons={}
        for key,label,callback in (('up','Move left',lambda:self.move(-1)),('down','Move right',lambda:self.move(1)),('remove','Remove part',self.remove),('play','Play song',self.replay_song),('export','Export song WAV...',self.export)):
            b=ttk.Button(arrange,text=label,command=callback);b.pack(side='left',padx=(0,6));self.song_buttons[key]=b
        ttk.Button(arrange,text='List view',command=self.toggle_order).pack(side='left',padx=(6,0))
        ttk.Label(frame,text='Your edits save automatically. Undo brings them back. Original moments stay safe.',style='Hint.TLabel',wraplength=710).grid(row=13,column=0,sticky='ew')
        ttk.Label(frame,textvariable=self.play_status,style='CardAccent.TLabel',wraplength=710).grid(row=14,column=0,sticky='ew',pady=(10,4))
        final=ttk.Frame(frame,style='Card.TFrame');final.grid(row=15,column=0,sticky='w')
        ttk.Button(final,text='STOP / Esc',style='Stop.TButton',command=self.app.stop).pack(side='left',padx=(0,8))
        ttk.Button(final,text='Bring back my sound',command=self.app.restore_previous_sound).pack(side='left')
        ttk.Label(frame,textvariable=self.status,style='Hint.TLabel',wraplength=710).grid(row=16,column=0,sticky='ew',pady=(8,0))
        self.controls()

    def _key(self, callback):
        callback();return 'break'

    def _double_replay(self,event):
        identifier=self.tree.identify_row(event.y)
        if identifier:
            self.tree.selection_set(identifier);self.replay()
        return 'break'

    @staticmethod
    def _wheel(tree,event):
        if event.delta:tree.yview_scroll(-int(event.delta/120) or (-1 if event.delta>0 else 1),'units')
        return 'break'

    def selected_id(self):
        values=self.tree.selection()
        return values[0] if values else None

    def selected(self, event=None):
        identifier=self.selected_id();row=self.rows.get(identifier)
        if row is not None and identifier!=self._loaded:
            self._loaded=identifier;self.name.set(row.name);self.notes.set(row.notes)
            self.detail.set(f'{row.recorded} | {row.seconds:.2f} seconds | '+('MIDI included' if row.has_midi else 'MIDI missing')+' | '+('Saved sound included' if row.has_sound else 'Saved sound missing'))
        self.controls()

    def controls(self):
        if not hasattr(self,'action_buttons'):return
        busy=self.future is not None or self._closing
        row=self.rows.get(self.selected_id())
        for key,button in self.action_buttons.items():
            enabled=not busy and row is not None and (key!='sound' or row.has_sound)
            button.state(['!disabled'] if enabled else ['disabled'])
        chosen=self.order.selection()
        index=int(chosen[0]) if chosen else -1
        for key,button in self.song_buttons.items():
            enabled=bool(self.sketch.moments) and not busy
            if key in ('up','down','remove'):enabled=enabled and index>=0
            if key=='up':enabled=enabled and index>0
            if key=='down':enabled=enabled and index<len(self.sketch.moments)-1
            button.state(['!disabled'] if enabled else ['disabled'])
        self.song_title_button.state(['disabled'] if busy else ['!disabled'])
        self.refresh_button.state(['disabled'] if busy else ['!disabled'])
        self.timeline.state(not busy)

    def _submit(self, kind, function, *args):
        if self.future is not None or self._closing:return False
        self._kind=kind;self._replay_epoch=self._epoch
        self.future=self.executor.submit(function,*args)
        self.status.set({'scan':'Finding your moments...','rename':'Saving name and notes...','sound':'Loading the sound snapshot...','replay':'Preparing replay...','sketch':'Saving your song sketch...','export':'Saving your song as audio...','wave':'Showing your moment...'}[kind])
        self.controls();return True

    def refresh(self, preferred=None):
        if self._closing:return
        if preferred:self._preferred=preferred
        if self.future is not None:self._refresh_pending=True;return
        self._submit('scan',catalog,self.library)

    def filter(self):
        if not hasattr(self,'tree'):return
        selected=self._preferred or self.selected_id();query=self.search.get().strip().casefold()
        self.tree.delete(*self.tree.get_children())
        for identifier,row in self.rows.items():
            if query not in (row.name+' '+row.notes+' '+row.identifier).casefold():continue
            self.tree.insert('', 'end', iid=identifier, values=(row.name,clock_text(row.seconds),row.recorded))
        children=self.tree.get_children()
        if selected in children:self.tree.selection_set(selected);self.tree.see(selected)
        elif children:self.tree.selection_set(children[0])
        self._preferred=None;self.selected()

    def rename(self):
        identifier=self.selected_id()
        if identifier:self._submit('rename',self.library.rename,identifier,self.name.get(),self.notes.get())

    def recall(self):
        identifier=self.selected_id()
        if identifier:
            self.cancel_replay();self._submit('sound',self.library.sound,identifier)

    def replay(self):
        identifier=self.selected_id()
        if identifier:
            self._song_replay=False;self._replay((identifier,))

    def replay_song(self):
        self._song_replay=True;self._replay_offset=0;self._replay(self.sketch)

    def play_part(self):
        selected=self.order.selection()
        if selected:
            index=int(selected[0]);self._song_replay=True
            self._replay_offset=song_layout(self.sketch,self.rows)[index][0]
            self._replay(self.sketch.with_clips((self.sketch.clips[index],)))

    def _replay(self, ids):
        if self.future is not None:return
        self.app.stop(announce=False)
        self._loading_input_serial=self.app.live._input_serial
        self._submit('replay',self.library.prepare,ids)

    def cancel_replay(self):
        self._epoch+=1
        if self._kind=='replay':self.status.set('Replay cancelled.')

    def stop_song_replay(self):
        self.cancel_replay();self.app.live.moment_replay.stop();self._song_replay=False

    def save_timeline(self,sketch,history='edit'):
        if self.future is not None:return
        try:
            total=0
            for clip in sketch.clips:
                row=self.rows.get(clip.identifier)
                if row is not None:total+=clip.length(row.frames)
            if total>600*SR:raise ValueError('This song is over ten minutes. Export a section before building another.')
            if sketch==self.sketch:return
            if sketch.clips!=self.sketch.clips:self.stop_song_replay()
            self._history_action=history
            self._submit('sketch',self.library.save_sketch,sketch)
        except ValueError as error:self.status.set(str(error));self.timeline.update()

    def add(self):
        identifier=self.selected_id()
        if identifier:
            try:
                self._song_selection=len(self.sketch.clips)
                self.save_timeline(self.sketch.with_clips((*self.sketch.clips,TimelineClip(identifier))))
            except ValueError as error:self.status.set(str(error))

    def save_song_name(self):
        try:self.save_timeline(replace(self.sketch,name=self.song_name.get()))
        except ValueError as error:self.status.set(str(error))

    def change_part(self,index,clip):
        clips=list(self.sketch.clips);clips[index]=clip
        self.save_timeline(self.sketch.with_clips(clips))

    def reorder_part(self,index,target):
        clips=list(self.sketch.clips);clip=clips.pop(index);clips.insert(target,clip)
        self._song_selection=target;self.save_timeline(self.sketch.with_clips(clips))

    def move(self,direction):
        chosen=self.order.selection()
        if chosen:
            index=int(chosen[0]);target=index+direction
            if 0<=target<len(self.sketch.clips):self.reorder_part(index,target)

    def remove(self):
        chosen=self.order.selection()
        if chosen:
            index=int(chosen[0]);clips=list(self.sketch.clips);clips.pop(index)
            self._song_selection=min(index,len(clips)-1)
            self.save_timeline(self.sketch.with_clips(clips))

    def undo_song(self):
        if self._undo_song:self.save_timeline(self._undo_song[-1],'undo')

    def redo_song(self):
        if self._redo_song:self.save_timeline(self._redo_song[-1],'redo')

    def select_part(self,index):
        if 0<=index<len(self.sketch.clips):
            self.order.selection_set(str(index));self.order.see(str(index));self.song_selected()

    def song_selected(self,event=None):
        selected=self.order.selection();index=int(selected[0]) if selected else -1
        self.timeline.update(index)
        if index>=0 and self.future is None:self._song_selection=index
        if index>=0:
            identifier=self.sketch.clips[index].identifier
            if identifier not in self.timeline.waveforms:
                self._wave_request=identifier;self._load_wave()
        self.controls()

    def _load_wave(self):
        if self._wave_request and self.future is None and not self._closing:
            identifier,self._wave_request=self._wave_request,None
            self._submit('wave',self.library.waveform,identifier)

    def toggle_order(self):
        if self.order_holder.winfo_manager():self.order_holder.grid_remove()
        else:self.order_holder.grid()

    def _draw_song(self):
        self.order.delete(*self.order.get_children())
        for index,clip in enumerate(self.sketch.clips):
            row=self.rows.get(clip.identifier)
            try:duration=clock_text(clip.length(row.frames)/SR) if row else '?'
            except ValueError:duration='?'
            title=row.name if row else '[Missing moment]'
            if clip.repeats>1:title+=f' (plays {clip.repeats} times)'
            self.order.insert('','end',iid=str(index),values=(f'{index+1}. '+title,duration))
        selected=getattr(self,'_song_selection',len(self.sketch.clips)-1)
        if 0<=selected<len(self.sketch.clips):self.order.selection_set(str(selected));self.order.see(str(selected))
        self.song_selected()

    def export(self):
        if self.future is not None or not self.sketch.moments:return
        filename='MESI - '+re.sub(r'[<>:"/\\|?*]', '_', self.sketch.name).strip(' .')+'.wav'
        destination=filedialog.asksaveasfilename(parent=self.root,title='Export song sketch as WAV',defaultextension='.wav',filetypes=[('Stereo WAV','*.wav')],initialfile=filename)
        if destination:self._submit('export',self.library.export,self.sketch,destination)

    def poll(self):
        playing,title,elapsed,total=self.app.live.moment_replay.snapshot
        if getattr(self,'_song_replay',False) and total:self.timeline.playhead(self._replay_offset+elapsed)
        if playing:self.play_status.set('Replaying '+title+f' | {clock_text(elapsed/SR)} / {clock_text(total/SR)}')
        elif total:self.play_status.set('Replay finished. Your current sound is ready.')
        else:self.play_status.set((title+'. ' if title else '')+'Replay stopped. STOP / Esc always works.')
        if self.future is None or not self.future.done():return
        future,kind,epoch=self.future,self._kind,self._replay_epoch
        self.future=None;self._kind=None
        try:
            result=future.result()
            if kind in ('scan','rename'):
                rows,warnings=result[:2];self.rows={r.identifier:r for r in rows}
                if kind=='scan' and not self._song_loaded:
                    if result[2] is not None:
                        self.sketch=result[2];self.song_name.set(self.sketch.name);self._song_loaded=True
                    self._opened=True
                if kind=='rename':self._loaded=None
                self.filter();self._draw_song()
                self.status.set(f'{len(rows)} moments. '+(' | '.join(warnings[:2]) if warnings else 'Choose a moment, then Replay. Names and notes do not change recordings.'))
            elif kind=='sketch':
                if self._history_action=='undo':self._undo_song.pop();self._redo_song.append(self.sketch)
                elif self._history_action=='redo':self._redo_song.pop();self._undo_song.append(self.sketch)
                else:self._undo_song.append(self.sketch);self._undo_song=self._undo_song[-32:];self._redo_song.clear()
                self.sketch=result;self._song_loaded=True;self.song_name.set(result.name);self._draw_song();self.status.set('Song saved. Undo restores your previous edit.')
                if getattr(self.app,'first_song',None) is not None:self.app.first_song.song_finished()
            elif kind=='wave':
                identifier,frames,peaks=result;self.timeline.waveforms[identifier]=(frames,peaks)
                while len(self.timeline.waveforms)>64:
                    expired=next(i for i in self.timeline.waveforms if i not in self.sketch.moments)
                    del self.timeline.waveforms[expired];self.timeline._wave_levels.pop(expired,None)
                self.timeline.draw();self.status.set('Drag the START and END handles to keep the best bit. Press Play this part to hear it.')
            elif kind=='replay' and epoch==self._epoch and self._loading_input_serial==self.app.live._input_serial:
                self._replay_data=result
                if self.app.silent:self.status.set('Replay prepared in silent mode; no audio was played.')
                else:
                    self.app.live.ensure_output()
                    self.app.live.moment_replay.start(result,self.app.live._input_serial)
                    self.status.set('Replaying saved audio. Press STOP / Esc, or play a new key, to return to your instrument.')
            elif kind=='replay':self.status.set('Replay cancelled; live playing remains ready.')
            elif kind=='sound' and epoch==self._epoch:
                self.app.apply_pipeline(result)
                self.status.set('This sound is ready to play. Bring back my sound returns to your previous setup.')
            elif kind=='export':self.status.set('Song WAV saved: '+str(result))
        except (OSError, ValueError, RuntimeError) as error:
            self.status.set('Could not complete that action: '+str(error))
            if kind=='sketch' and getattr(self.app,'first_song',None) is not None:self.app.first_song.song_finished(error)
        if getattr(self.app,'first_song',None) is not None:self.app.first_song.browser_finished(kind)
        if hasattr(self,'timeline'):self.timeline.update()
        self.controls()
        if self._refresh_pending:
            self._refresh_pending=False;self.refresh()
        elif getattr(self,'_wave_request',None):self._load_wave()

    def close(self, wait=False):
        self._closing=True;self.cancel_replay()
        # Accepted metadata writes and exports must finish even if Close arrives
        # before the worker starts them. The application waits without blocking Tk.
        self.executor.shutdown(wait=wait, cancel_futures=False)
