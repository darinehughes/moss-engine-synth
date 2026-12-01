"""Song shelf/controller checks with fake widgets and temporary files only."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import tempfile
from threading import Event, get_ident
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from synth_workshop.engine import SR
from synth_workshop.moments import MomentLibrary, SongSketch, TimelineClip
from synth_workshop.moments_panel import MomentsPanel, catalog, change_project
from synth_workshop.song_projects import SongProjects
from synth_workshop.song_bundle import BundleCancelled, BundleResult


A = 'Keep-20261201-010203-1234abcd'
B = 'Keep-20261201-010204-5678abcd'


class Value:
    def __init__(self, value=''):
        self.value=value;self.thread=get_ident()

    def get(self):
        assert get_ident()==self.thread, 'Worker accessed a UI variable'
        return self.value

    def set(self,value):
        assert get_ident()==self.thread, 'Worker changed a UI variable'
        self.value=value


class Picker:
    def __init__(self):self.index=-1;self.options={}
    def current(self,index=None):
        if index is not None:self.index=index
        return self.index
    def configure(self,**options):self.options.update(options)


class SongProjectsPanelTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name)
        panel=self.panel=MomentsPanel.__new__(MomentsPanel)
        panel.library=MomentLibrary(self.base/'takes')
        panel.projects=SongProjects(panel.library.directory/'songs')
        panel.executor=ThreadPoolExecutor(max_workers=1)
        self.addCleanup(lambda:panel.close(wait=True))
        panel.future=None;panel._kind=None;panel._epoch=0;panel._replay_epoch=0
        panel._closing=False;panel._song_loaded=True;panel._opened=True
        panel._active_project=None;panel._project_action=None;panel._projects={};panel._project_ids=[]
        panel._refresh_pending=False;panel._wave_request=None;panel._song_replay=False
        panel._undo_song=[];panel._redo_song=[];panel._undo_project_ids=[];panel._redo_project_ids=[]
        panel._history_action='edit';panel._preferred=None
        panel.sketch=SongSketch('First idea',clips=(TimelineClip(A,11,48000,2),),bpm=93,snap=True)
        self.first=panel.sketch
        panel.song_name=Value(panel.sketch.name);panel.status=Value();panel.play_status=Value()
        panel.project_choice=Value();panel.project_status=Value();panel.project_picker=Picker()
        panel.timeline=Mock();panel._draw_song=Mock();panel.filter=Mock();panel.controls=Mock()
        replay=SimpleNamespace(snapshot=(False,'',0,0),stop=Mock())
        panel.app=SimpleNamespace(live=SimpleNamespace(moment_replay=replay),first_song=None)
        panel.rows={A:SimpleNamespace(frames=48007),B:SimpleNamespace(frames=96000)}
        panel.library.save_sketch(panel.sketch)

    def finish(self):
        future=self.panel.future
        self.assertIsNotNone(future)
        try:future.result(timeout=5)
        except (OSError,ValueError,RuntimeError):pass
        self.panel.poll()
        self.assertIsNone(self.panel.future)

    def add_saved(self,name='Second idea',clips=None):
        sketch=SongSketch(name,clips=clips or (TimelineClip(B,100,64000,3),),bpm=110,snap=False)
        project=self.panel.projects.save(sketch)
        self.panel._draw_projects(self.panel.projects.list()[0],project.identifier)
        return project

    def test_new_named_song_runs_off_ui_thread_and_changes_state_only_after_success(self):
        panel=self.panel;gate=Event();self.addCleanup(gate.set)
        panel.executor.submit(gate.wait,5)
        threads=[];write=panel.library.save_sketch
        def save(sketch):threads.append(get_ident());return write(sketch)
        panel.song_name.set('Moonlit chorus')
        with patch.object(panel.library,'save_sketch',side_effect=save):
            panel.save_project()
            self.assertEqual(panel.sketch,self.first)
            self.assertEqual(panel._undo_song,[])
            gate.set();self.finish()
        self.assertTrue(threads);self.assertNotIn(get_ident(),threads)
        self.assertEqual(panel.sketch.name,'Moonlit chorus')
        project=panel.projects.load(panel._active_project)
        self.assertEqual(project.sketch,panel.sketch)
        self.assertEqual(panel.library.read_sketch(),panel.sketch)
        self.assertEqual(panel._undo_song,[self.first])
        self.assertIn('saved on your song shelf',panel.status.get())

    def test_busy_and_not_yet_loaded_actions_do_not_submit_or_change_history(self):
        panel=self.panel
        panel._song_loaded=False;panel.save_project();self.assertIsNone(panel.future)
        panel._song_loaded=True
        gate=Event();self.addCleanup(gate.set)
        panel.executor.submit(gate.wait,5)
        panel.save_project();accepted=panel.future
        panel.new_project();panel.update_project()
        self.assertIs(panel.future,accepted)
        self.assertEqual(panel._project_action,'save')
        self.assertEqual(panel._undo_song,[])
        gate.set();self.finish()

    def test_timeline_edits_leave_named_version_unchanged_until_explicit_update(self):
        panel=self.panel;panel.save_project();self.finish()
        identifier=panel._active_project
        path=panel.projects.directory/(identifier+'.json');before=path.read_bytes()
        revised=replace(panel.sketch,name='Revised verse',bpm=100)
        panel.save_timeline(revised);self.finish()
        self.assertEqual(path.read_bytes(),before)
        self.assertEqual(panel.library.read_sketch(),revised)
        panel.update_project();self.finish()
        self.assertEqual(panel._active_project,identifier)
        self.assertEqual(panel.projects.load(identifier).sketch,revised)
        self.assertEqual(len(panel.projects.list()[0]),1)

    def test_open_keeps_outgoing_draft_and_undo_redo_restore_project_associations(self):
        panel=self.panel;incoming=self.add_saved()
        previous_edit=replace(self.first,name='Earlier version')
        panel._undo_song=[previous_edit];panel._undo_project_ids=[None]
        panel.open_project();self.finish()
        self.assertEqual(panel.sketch,incoming.sketch)
        self.assertEqual(panel._active_project,incoming.identifier)
        self.assertEqual(panel.library.read_sketch(),incoming.sketch)
        self.assertEqual(panel._undo_song,[previous_edit,self.first])
        self.assertIn(self.first,[p.sketch for p in panel.projects.list()[0]])
        panel.undo_song();self.finish()
        self.assertEqual(panel.sketch,self.first)
        self.assertIsNone(panel._active_project)
        self.assertEqual(panel._undo_song,[previous_edit])
        panel.redo_song();self.finish()
        self.assertEqual(panel.sketch,incoming.sketch)
        self.assertEqual(panel._active_project,incoming.identifier)
        self.assertEqual(panel._undo_song,[previous_edit,self.first])

    def test_open_clean_saved_song_does_not_make_redundant_backup(self):
        panel=self.panel;panel.save_project();self.finish()
        old=panel._active_project;self.add_saved()
        panel.open_project();self.finish()
        self.assertEqual(len(panel.projects.list()[0]),2)
        self.assertEqual(panel._undo_project_ids[-1],old)

    def test_equal_arrangement_project_switch_has_its_own_undo_and_redo(self):
        panel=self.panel;panel.save_project();self.finish()
        original_id=panel._active_project
        duplicate=panel.projects.save(panel.sketch)
        panel._draw_projects(panel.projects.list()[0],duplicate.identifier)
        prior_history=list(panel._undo_song)
        panel.open_project();self.finish()
        self.assertEqual(panel.sketch,self.first)
        self.assertEqual(panel._active_project,duplicate.identifier)
        self.assertEqual(panel._undo_song,prior_history+[self.first])
        panel.undo_song();self.finish()
        self.assertEqual(panel.sketch,self.first)
        self.assertEqual(panel._active_project,original_id)
        self.assertEqual(panel._undo_song,prior_history)
        panel.redo_song();self.finish()
        self.assertEqual(panel._active_project,duplicate.identifier)
        self.assertEqual(panel._undo_song,prior_history+[self.first])

    def test_open_same_project_after_typing_title_preserves_that_title_in_undo(self):
        panel=self.panel;panel.save_project();self.finish()
        identifier=panel._active_project
        panel.song_name.set('Title I was typing')
        panel.open_project();self.finish()
        self.assertEqual(panel.sketch,self.first)
        self.assertEqual(panel._active_project,identifier)
        panel.undo_song();self.finish()
        self.assertEqual(panel.sketch,replace(self.first,name='Title I was typing'))
        self.assertEqual(panel._active_project,identifier)
        panel.redo_song();self.finish()
        self.assertEqual(panel.sketch,self.first)

    def test_open_unchanged_current_project_is_explicit_noop_without_false_undo_promise(self):
        panel=self.panel;panel.save_project();self.finish()
        prior_history=list(panel._undo_song)
        panel.open_project();self.finish()
        self.assertEqual(panel._undo_song,prior_history)
        self.assertIn('already open',panel.status.get())
        self.assertNotIn('Undo',panel.status.get())

    def test_make_alternate_opens_independent_copy_without_changing_original(self):
        panel=self.panel;original=self.add_saved(name='Angler chorus')
        original_path=panel.projects.directory/(original.identifier+'.json');before=original_path.read_bytes()
        panel.alternate_project();self.finish()
        self.assertNotEqual(panel._active_project,original.identifier)
        self.assertEqual(panel.sketch.name,'Angler chorus (alternate)')
        self.assertEqual(panel.sketch.clips,original.sketch.clips)
        self.assertEqual(original_path.read_bytes(),before)
        self.assertIn(self.first,[p.sketch for p in panel.projects.list()[0]])

    def test_keep_and_start_new_preserves_draft_after_restart_and_has_undo(self):
        panel=self.panel;panel.new_project();self.finish()
        self.assertFalse(panel.sketch.clips)
        self.assertEqual((panel.sketch.bpm,panel.sketch.snap),(self.first.bpm,self.first.snap))
        self.assertIsNone(panel._active_project)
        self.assertEqual(panel.library.read_sketch(),panel.sketch)
        reopened=SongProjects(panel.projects.directory)
        self.assertEqual(reopened.list()[0][0].sketch,self.first)
        self.assertEqual(panel._undo_song,[self.first])
        panel.undo_song();self.finish()
        self.assertEqual(panel.sketch,self.first)

    def test_empty_named_song_and_unapplied_title_are_also_preserved_on_switch(self):
        panel=self.panel
        panel.sketch=SongSketch('Future waltz',bpm=87,snap=True)
        panel.library.save_sketch(panel.sketch)
        panel.song_name.set('Future waltz · chorus idea')
        self.add_saved();panel.open_project();self.finish()
        saved=[p.sketch for p in panel.projects.list()[0] if not p.sketch.clips]
        self.assertEqual(saved,[SongSketch('Future waltz · chorus idea',bpm=87,snap=True)])
        panel.undo_song();self.finish()
        self.assertEqual(panel.sketch,saved[0])
        self.assertEqual(panel.song_name.get(),'Future waltz · chorus idea')

    def test_fresh_default_empty_song_does_not_claim_nonexistent_shelf_copy(self):
        panel=self.panel;panel.sketch=SongSketch();panel.song_name.set(panel.sketch.name)
        panel.new_project();self.finish()
        self.assertEqual(panel.projects.list()[0],[])
        self.assertNotIn('on the saved-song shelf',panel.status.get())
        self.assertIn('Undo',panel.status.get())

    def test_corrupt_incoming_project_never_changes_working_song_or_undo(self):
        panel=self.panel;incoming=self.add_saved()
        (panel.projects.directory/(incoming.identifier+'.json')).write_text('{broken')
        panel._undo_song=[SongSketch('Earlier')];panel._undo_project_ids=[None]
        before=(panel.library.directory/'song-sketch.json').read_bytes()
        with patch.object(panel.library,'save_sketch',wraps=panel.library.save_sketch) as write:
            panel.open_project();self.finish()
        write.assert_not_called()
        self.assertEqual(panel.sketch,self.first)
        self.assertEqual(panel._undo_song,[SongSketch('Earlier')])
        self.assertIsNone(panel._active_project)
        self.assertEqual((panel.library.directory/'song-sketch.json').read_bytes(),before)
        self.assertIn('Could not complete',panel.status.get())

    def test_failed_working_write_keeps_ui_history_and_original_bytes(self):
        panel=self.panel;self.add_saved()
        panel._undo_song=[SongSketch('Earlier')];panel._undo_project_ids=[None]
        before=(panel.library.directory/'song-sketch.json').read_bytes()
        with patch.object(panel.library,'save_sketch',side_effect=OSError('working song locked')):
            panel.open_project();self.finish()
        self.assertEqual(panel.sketch,self.first)
        self.assertEqual(panel._undo_song,[SongSketch('Earlier')])
        self.assertEqual(panel._redo_song,[])
        self.assertIsNone(panel._active_project)
        self.assertEqual((panel.library.directory/'song-sketch.json').read_bytes(),before)
        self.assertIn('working song locked',panel.status.get())
        self.assertNotIn('Opened',panel.status.get())
        self.assertIn(self.first,[p.sketch for p in panel.projects.list()[0]])

    def test_failed_backup_cannot_replace_working_song(self):
        panel=self.panel;self.add_saved()
        with patch.object(panel.projects,'save',side_effect=OSError('shelf locked')), \
                patch.object(panel.library,'save_sketch',wraps=panel.library.save_sketch) as write:
            panel.open_project();self.finish()
        write.assert_not_called()
        self.assertEqual(panel.library.read_sketch(),self.first)
        self.assertEqual(panel.sketch,self.first)
        self.assertEqual(panel._undo_song,[])
        self.assertIn('shelf locked',panel.status.get())

    def test_full_shelf_backup_failure_cannot_replace_working_song(self):
        panel=self.panel;self.add_saved()
        with patch('synth_workshop.song_projects.MAX_ENTRIES',1):
            panel.open_project();self.finish()
        self.assertEqual(panel.library.read_sketch(),self.first)
        self.assertEqual(panel.sketch,self.first)
        self.assertEqual(panel._undo_song,[])
        self.assertIn('1-file limit',panel.status.get())

    def test_working_write_failure_does_not_create_or_replace_named_song(self):
        panel=self.panel;panel.save_project();self.finish()
        identifier=panel._active_project
        path=panel.projects.directory/(identifier+'.json');before=path.read_bytes()
        history=list(panel._undo_song)
        panel.song_name.set('Must not replace saved version')
        with patch.object(panel.library,'save_sketch',side_effect=OSError('working song locked')):
            panel.update_project();self.finish()
            panel.save_project();self.finish()
        self.assertEqual(path.read_bytes(),before)
        self.assertEqual(len(panel.projects.list()[0]),1)
        self.assertEqual(panel.sketch,self.first)
        self.assertEqual(panel._undo_song,history)
        self.assertEqual(panel._active_project,identifier)

    def test_partial_named_save_failure_keeps_persisted_working_title_and_reports_error(self):
        panel=self.panel;panel.song_name.set('Named rescue copy')
        with patch.object(panel.projects,'save',side_effect=OSError('song shelf locked')):
            panel.save_project();self.finish()
        renamed=replace(self.first,name='Named rescue copy')
        self.assertEqual(panel.sketch,renamed)
        self.assertEqual(panel.library.read_sketch(),renamed)
        self.assertIsNone(panel._active_project)
        self.assertEqual(panel._undo_song,[self.first])
        self.assertEqual(panel.projects.list()[0],[])
        self.assertIn('Could not complete',panel.status.get())
        self.assertIn('working arrangement is saved',panel.status.get())
        self.assertIn('named song could not be saved',panel.status.get())
        self.assertIn('song shelf locked',panel.status.get())
        panel.undo_song();self.finish()
        self.assertEqual(panel.sketch,self.first)

    def test_invalid_name_and_update_without_active_project_leave_working_song(self):
        panel=self.panel;panel.song_name.set('')
        panel.save_project();self.assertIsNone(panel.future)
        self.assertEqual(panel.library.read_sketch(),self.first)
        panel.song_name.set(self.first.name)
        panel.update_project();self.finish()
        self.assertIn('save this as a new song first',panel.status.get())
        self.assertEqual(panel.projects.list()[0],[])
        self.assertEqual(panel._undo_song,[])

    def test_missing_sources_can_be_recovered_but_known_oversize_song_is_not_opened(self):
        panel=self.panel
        incoming=self.add_saved(clips=(TimelineClip(B,repeats=11),))
        panel.rows={B:SimpleNamespace(frames=60*SR)}
        panel.open_project();self.finish()
        self.assertIn('ten minutes',panel.status.get())
        self.assertEqual(panel.sketch,self.first)
        self.assertEqual(panel.library.read_sketch(),self.first)
        panel.rows={}
        with patch('synth_workshop.moments.sf.SoundFile',side_effect=AssertionError('No audio reads expected')):
            panel.open_project();self.finish()
        self.assertEqual(panel.sketch,incoming.sketch)
        self.assertEqual(panel.library.read_sketch(),incoming.sketch)

    def test_refresh_adds_shelf_warnings_and_never_reloads_current_working_edit(self):
        panel=self.panel;saved=self.add_saved()
        broken=panel.projects.directory/('Song-'+'e'*32+'.json');broken.write_text('{broken')
        original=catalog(panel.library)
        self.assertEqual(len(original),3)
        expanded=catalog(panel.library,panel.projects)
        self.assertEqual(expanded[3],[saved]);self.assertEqual(len(expanded[1]),1)
        panel._active_project=saved.identifier
        panel.library.save_sketch(SongSketch('External change'))
        panel.refresh();self.finish()
        self.assertEqual(panel.sketch,self.first)
        self.assertEqual(panel._active_project,saved.identifier)
        self.assertIn(saved.identifier,panel._projects)

    def test_controls_distinguish_saved_snapshot_and_unsaved_changes(self):
        panel=self.panel;panel.save_project();self.finish()
        panel.action_buttons={};panel.song_buttons={};panel.song_title_button=Mock();panel.refresh_button=Mock();panel.song_name_entry=Mock()
        panel.selected_id=lambda:None;panel.order=Mock();panel.order.selection.return_value=()
        panel.project_buttons={key:Mock() for key in ('save','open','update','alternate','fresh')}
        MomentsPanel.controls(panel)
        panel.project_buttons['update'].state.assert_called_with(['disabled'])
        panel.song_name_entry.state.assert_called_with(['!disabled'])
        self.assertIn('is saved',panel.project_status.get())
        panel.song_name.set('Different title')
        MomentsPanel.controls(panel)
        panel.project_buttons['update'].state.assert_called_with(['!disabled'])
        self.assertIn('Update saved song keeps',panel.project_status.get())
        panel._closing=True;MomentsPanel.controls(panel)
        for button in panel.project_buttons.values():button.state.assert_called_with(['disabled'])
        panel.song_name_entry.state.assert_called_with(['disabled'])
        self.assertEqual(panel.project_picker.options['state'],'disabled')

    def test_accepted_project_work_finishes_when_close_arrives_before_worker_start(self):
        panel=self.panel;gate=Event();self.addCleanup(gate.set)
        panel.executor.submit(gate.wait,5)
        panel.save_project();accepted=panel.future
        panel.close();gate.set()
        result=accepted.result(timeout=5)
        self.assertEqual(panel.projects.load(result[0].identifier).sketch,self.first)
        self.assertEqual(panel.library.read_sketch(),self.first)

    def test_backup_snapshots_pending_title_off_ui_thread_without_changing_working_song(self):
        panel=self.panel;panel.root=Mock();panel.song_name.set('Title in my backup')
        target=self.base/'song.mesi-song.zip';calls=[]
        def export(library,sketch,destination,cancel):
            calls.append((get_ident(),library,sketch,destination,cancel))
            return BundleResult(Path(destination),1,7,456,())
        with patch('synth_workshop.moments_panel.filedialog.asksaveasfilename',return_value=str(target)) as dialog, \
                patch('synth_workshop.moments_panel.export_song_bundle',side_effect=export), \
                patch.object(panel.library,'save_sketch',wraps=panel.library.save_sketch) as write:
            panel.backup_song();self.finish()
        self.assertNotEqual(calls[0][0],get_ident())
        self.assertEqual(calls[0][2],replace(self.first,name='Title in my backup'))
        self.assertFalse(dialog.call_args.kwargs['confirmoverwrite'])
        self.assertEqual(panel.sketch,self.first)
        self.assertEqual(panel.song_name.get(),'Title in my backup')
        self.assertEqual(panel._undo_song,[]);self.assertIsNone(panel._active_project)
        self.assertIsNone(panel._bundle_cancel)
        write.assert_not_called();panel.app.live.moment_replay.stop.assert_not_called()
        self.assertIn('README',panel.status.get());self.assertIn('fresh data folder',panel.status.get())

    def test_backup_cancelled_dialog_busy_and_invalid_title_never_submit(self):
        panel=self.panel;panel.root=Mock()
        with patch('synth_workshop.moments_panel.filedialog.asksaveasfilename',return_value='') as dialog:
            panel.backup_song();self.assertIsNone(panel.future)
            panel.song_name.set('');panel.backup_song();self.assertIsNone(panel.future)
            self.assertEqual(dialog.call_count,1)
            panel.song_name.set(self.first.name)
            gate=Event();self.addCleanup(gate.set)
            panel.executor.submit(gate.wait,5);panel.save_project()
            panel.backup_song();self.assertEqual(dialog.call_count,1)
            gate.set();self.finish()

    def test_cancel_backup_keeps_current_song_history_and_reports_cancellation(self):
        panel=self.panel;panel.root=Mock()
        def export(library,sketch,destination,cancel):
            if cancel.wait(3):raise BundleCancelled('Backup cancelled. Your original moments and song are unchanged.')
            raise AssertionError('Test failed to cancel backup')
        with patch('synth_workshop.moments_panel.filedialog.asksaveasfilename',return_value=str(self.base/'backup.zip')), \
                patch('synth_workshop.moments_panel.export_song_bundle',side_effect=export):
            panel.backup_song();panel.cancel_backup();self.finish()
        self.assertIn('Backup cancelled',panel.status.get())
        self.assertNotIn('Could not complete',panel.status.get())
        self.assertEqual(panel.sketch,self.first);self.assertEqual(panel._undo_song,[])
        self.assertEqual(panel.library.read_sketch(),self.first)

    def test_backup_collision_reports_choose_new_filename_without_claiming_success(self):
        panel=self.panel;panel.root=Mock()
        destination=self.base/'existing.zip';destination.write_bytes(b'Previous backup')
        with patch('synth_workshop.moments_panel.filedialog.asksaveasfilename',return_value=str(destination)):
            panel.backup_song();self.finish()
        self.assertIn('Choose a new filename',panel.status.get())
        self.assertNotIn('Song backup saved',panel.status.get())
        self.assertEqual(destination.read_bytes(),b'Previous backup')
        self.assertEqual(panel.sketch,self.first);self.assertEqual(panel._undo_song,[])

    def test_closing_cancels_queued_bundle_without_cancelling_other_metadata(self):
        panel=self.panel;panel.root=Mock();gate=Event();self.addCleanup(gate.set)
        panel.executor.submit(gate.wait,5)
        with patch('synth_workshop.moments_panel.filedialog.asksaveasfilename',return_value=str(self.base/'cancelled.zip')):
            panel.backup_song();accepted=panel.future
            panel.close();gate.set()
            with self.assertRaises(BundleCancelled):accepted.result(timeout=5)
        self.assertFalse((self.base/'cancelled.zip').exists())
        self.assertEqual(panel.library.read_sketch(),self.first)


if __name__=='__main__':unittest.main()
