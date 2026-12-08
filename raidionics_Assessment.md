---                                                                                                                                                                                                                              
  # Raidionics — Codebase Quality Assessment                                                                                                                                                                                       
                                                                                                                                                                                                                                   
  _Branch: fix | Date: 2026-04-13_                                                                                                                                                                                                 
                                                                                                                                                                                                                                   
  ---                                                                                                                                                                                                                              
                                                                                                                                                                                                                                   
  ## Legend       
           
  | Tag | Meaning |
  |-----|---------|
  | `[BUG]` | Incorrect behaviour or potential crash |
  | `[STABILITY]` | Concurrency, race condition, or data integrity risk |
  | `[PERF]` | Unnecessary work, blocking, or memory overhead |                                                                                                                                                                    
  | `[QUALITY]` | Design smell, dead code, inconsistency |                                                                                                                                                                         
  | `[MEMORY]` | Object leaks or unclosed resources |                                                                                                                                                                              
                                                                                                                                                                                                                                   
  Severity: **Critical → High → Medium → Low**                                                                                                                                                                                     
                                                                                                                                                                                                                                   
  ---                                                                                                                                                                                                                              
                                                                                                                                                                                                                                   
  ## 1. utils/backend_logic.py
                              
  ### [BUG] Critical — Missing `return` after early `queue.put` (line 103)
                                                                                                                                                                                                                                   
  ```python
  if pipeline == {}:                                                                                                                                                                                                               
      queue.put((1, results))
  # ← no return — execution continues past this point
                                                     
  When create_pipeline returns an empty dict, a failure result is put in the queue                                                                                                                                                 
  (the caller unblocks) but the thread keeps running, calls collect_results({}),                                                                                                                                                   
  likely crashes in the except block, and puts a second item into the queue.                                                                                                                                                       
  The queue now has a stale unretrievable item and the cleanup code runs twice.                                                                                                                                                    
  Fix: add return immediately after queue.put((1, results)).                                                                                                                                                                       
                                                                                                                                                                                                                                   
  [STABILITY] Critical — q.get() blocks the caller's thread indefinitely (line 46)                                                                                                                                                 
                  
  q = queue.Queue()                                                                                                                                                                                                                
  run_segmentation_thread.daemon = True
  run_segmentation_thread.start()                                                                                                                                                                                                  
  return q.get()        # ← blocks with no timeout
                                                                                                                                                                                                                                   
  run_pipeline itself calls mp.Pool.map_async(...).result.get() (line 131) — also                                                                                                                                                  
  without a timeout. If the subprocess hangs (e.g., model inference stalls, OOM kill),
  the daemon thread never calls queue.put, and q.get() blocks forever, freezing                                                                                                                                                    
  whatever thread called pipeline_main_wrapper. The GUI thread itself calls this via                                                                                                                                               
  a worker, but the worker's thread is then frozen permanently.                                                                                                                                                                    
  Fix: use q.get(timeout=N) with a sensible timeout and propagate queue.Empty                                                                                                                                                      
  as an error to the GUI.                                                                                                                                                                                                          
                                                                                                                                                                                                                                   
  [QUALITY] Medium — Cleanup code duplicated between except and success path                                                                                                                                                       
                                                                                                                                                                                                                                   
  (lines 151–160 and 164–173)                                                                                                                                                                                                      
   
  The same five os.remove/shutil.rmtree calls appear verbatim in both the except                                                                                                                                                   
  block and after it. Should be factored into a finally block or a _cleanup_pipeline_files
  helper, which would also guarantee cleanup if an exception occurs during the post-try                                                                                                                                            
  cleanup itself.                                                                                                                                                                                                                  
                                                                                                                                                                                                                                   
  ---                                                                                                                                                                                                                              
  2. utils/data_structures/PatientParametersStructure.py
                                                                                                                                                                                                                                   
  [BUG] High — set_output_directory calls property as a method (lines 146–152)
                                                                                                                                                                                                                                   
  # DEPRECATED method set_output_directory():
  self.mri_volumes[im].output_patient_folder(self._output_folder)   # TypeError                                                                                                                                                    
  self._annotation_volumes[an].output_patient_folder(self._output_folder)                                                                                                                                                          
  self._atlas_volumes[at].output_patient_folder(self._output_folder)
                                                                                                                                                                                                                                   
  output_patient_folder is a @property with a @setter; calling it as a function                                                                                                                                                    
  raises TypeError at runtime. This is inside a method marked DEPRECATED, but if                                                                                                                                                   
  it is ever called (e.g., if renaming patients), it will crash silently.                                                                                                                                                          
  Fix: change to assignment syntax: self.mri_volumes[im].output_patient_folder = …                                                                                                                                                 
                                                                                                                                                                                                                                   
  [QUALITY] Medium — assert in production path (line 162)                                                                                                                                                                          
                                                                                                                                                                                                                                   
  def get_active_investigation_timestamp(self):                                                                                                                                                                                    
      assert self.get_active_investigation_timestamp_uid() in list(...)
                                                                                                                                                                                                                                   
  Python's -O flag disables assert, turning this into a silent None return                                                                                                                                                         
  followed by a confusing AttributeError downstream.                                                                                                                                                                               
  Fix: replace with an explicit if … raise ValueError(…).                                                                                                                                                                          
                                                                                                                                                                                                                                   
  ---                                                                                                                                                                                                                              
  3. utils/data_structures/MRIVolumeStructure.py                                                                                                                                                                                   
                                                
  [BUG] High — get_resampled_minimum/maximum_intensity ignore None (lines 332–335)
                                                                                                                                                                                                                                   
  def get_resampled_minimum_intensity(self) -> int:
      return np.min(self._resampled_input_volume)   # crashes if None                                                                                                                                                              
  def get_resampled_maximum_intensity(self) -> int:                                                                                                                                                                                
      return np.max(self._resampled_input_volume)   # crashes if None
                                                                                                                                                                                                                                   
  After release_from_memory() or before the first load_in_memory(), these methods                                                                                                                                                  
  raise TypeError. They are called from GUI contrast widgets. With lazy loading now
  in place, this timing is more likely to occur.                                                                                                                                                                                   
  Fix: add a None guard (or trigger lazy load) before the np.min/max call.                                                                                                                                                         
                                                                                                                                                                                                                                   
  [PERF] Medium — Full deepcopy on every contrast slider tick (lines 614, 622)                                                                                                                                                     
                                                                                                                                                                                                                                   
  image_res = deepcopy(display_volume)
  ...                                                                                                                                                                                                                              
  self._display_volume = deepcopy(image_res)
                                                                                                                                                                                                                                   
  Each call to __apply_contrast_scaling_to_display_volume deep-copies the entire                                                                                                                                                   
  3D float64 array twice. For a 256×256×256 volume this is ~256 MB of copying per
  slider event.                                                                                                                                                                                                                    
  Fix: display_volume.copy() (a shallow array copy) is sufficient here since
  you immediately overwrite the array values. Better: keep a _base_volume and apply                                                                                                                                                
  the contrast mapping in-place into _display_volume.                                                                                                                                                                              
                                                                                                                                                                                                                                   
  [QUALITY] Low — Class-level mutable defaults (lines 41–61)                                                                                                                                                                       
                  
  All fields are declared at class scope first, then re-initialised in __reset().                                                                                                                                                  
  This pattern works only because __reset() is always called from __init__, but
  any subclass that forgets to call super().__init__(), or any code that accesses an                                                                                                                                               
  attribute before __init__ finishes, sees shared class state.                                                                                                                                                                     
  Recommendation: declare all attributes directly in __init__ (or in __reset()                                                                                                                                                     
  called first) without the class-level declarations.                                                                                                                                                                              
                                                                                                                                                                                                                                   
  ---                                                                                                                                                                                                                              
  4. utils/data_structures/AtlasStructure.py                                                                                                                                                                                       
                                            
  [BUG] Medium — get_class_opacity_by_name will raise on missing label (line 275)
                                                                                                                                                                                                                                   
  def get_class_opacity_by_name(self, name: str):
      label = int(self._class_description.loc[...]['label'].index.values[0])                                                                                                                                                       
                                                                                                                                                                                                                                   
  .index.values[0] returns the DataFrame index (row number), not the label value.                                                                                                                                                  
  The intent is to get the label integer, which should be .values[0], not                                                                                                                                                          
  .index.values[0]. When the name is not found, .values is empty and [0] raises                                                                                                                                                    
  IndexError. The adjacent method get_structure_index_by_name handles this                                                                                                                                                         
  correctly — get_class_opacity_by_name should follow the same pattern.                                                                                                                                                            
                                                                                                                                                                                                                                   
  [BUG] Medium — get_class_display_color_by_label / get_class_opacity_by_label                                                                                                                                                     
                                                                                                                                                                                                                                   
  raise ValueError silently (lines 252–254, 270–272)                                                                                                                                                                               
                  
  def get_class_display_color_by_label(self, label: int):
      index = self._visible_class_labels.index(label)   # ValueError if absent                                                                                                                                                     
   
  If label is not present in _visible_class_labels (e.g., a structure absent                                                                                                                                                       
  in this patient's specific atlas volume), Python raises ValueError. Callers
  assume a valid return.                                                                                                                                                                                                           
  Fix: add a guard (if label not in self._visible_class_labels: return None)
  or use get_structure_index_by_name which already returns -1 for missing items.                                                                                                                                                   
                  
  [STABILITY] Medium — visible_class_labels derived from two different sources                                                                                                                                                     
                  
  During __init__ / __reload_from_disk, _visible_class_labels remains []                                                                                                                                                           
  (it is populated lazily). After load_in_memory(), it is derived from
  np.unique(volume) — the set of labels actually present in that patient's                                                                                                                                                         
  volume. But the GUI widget (AtlasSingleLayerCollapsibleGroupBox) populates                                                                                                                                                       
  visible_labels from the CSV at init time (all possible labels). These two                                                                                                                                                        
  sets can diverge (a structure absent from this patient is in the CSV but not                                                                                                                                                     
  in the volume), causing index mismatches when GUI events reach                                                                                                                                                                   
  get_class_display_color_by_label.                                                                                                                                                                                                
                                                                                                                                                                                                                                   
  ---                                                                                                                                                                                                                              
  5. utils/software_config.py
                             
  [STABILITY] Medium — _patient_load_lock only covers set_active_patient
                                                                                                                                                                                                                                   
  (lines 70, 145–179)
                                                                                                                                                                                                                                   
  load_patient() and add_new_empty_patient() both write to patients_parameters                                                                                                                                                     
  without acquiring _patient_load_lock. If a PatientLoadWorker thread calls
  set_active_patient while the main thread is simultaneously calling load_patient                                                                                                                                                  
  (e.g., user imports a patient while a switch is in progress), the dict can be
  modified from two threads without synchronisation.                                                                                                                                                                               
  Fix: lock all writes to patients_parameters with the same mutex, or use a                                                                                                                                                        
  thread-safe data structure.                                                                                                                                                                                                      
                                                                                                                                                                                                                                   
  [QUALITY] Low — Identity check uses == instead of is (lines 36, 41)                                                                                                                                                              
                  
  if SoftwareConfigResources.__instance == None:   # should be: is None                                                                                                                                                            
  if SoftwareConfigResources.__instance != None:   # should be: is not None                                                                                                                                                        
                                                                                                                                                                                                                                   
  [QUALITY] Low — is_study_list_empty verbose pattern (lines 407–411)                                                                                                                                                              
                                                                                                                                                                                                                                   
  if len(self.study_parameters.keys()) == 0:                                                                                                                                                                                       
      return True 
  else:                                                                                                                                                                                                                            
      return False
                                                                                                                                                                                                                                   
  Simplify to return len(self.study_parameters) == 0 (no .keys() needed).                                                                                                                                                          
   
  [QUALITY] Low — Small UID space for patients/studies (lines 131, 293)                                                                                                                                                            
                  
  np.random.randint(0, 100000) provides only 100 000 possible UIDs. With many                                                                                                                                                      
  patients the while-loop retries grow; more importantly the tiny space makes accidental
  collision plausible. Replace with str(uuid.uuid4()).                                                                                                                                                                             
                                                                                                                                                                                                                                   
  ---                                                                                                                                                                                                                              
  6. utils/data_structures/UserPreferencesStructure.py                                                                                                                                                                             
                                                                                                                                                                                                                                   
  [STABILITY] Low — Singleton getInstance() is not thread-safe
                                                                                                                                                                                                                                   
  The check-then-create pattern without a lock means two threads calling                                                                                                                                                           
  getInstance() simultaneously before the singleton is set could both enter the                                                                                                                                                    
  constructor. In practice this only occurs at startup, but the same                                                                                                                                                               
  double-checked-locking concern applies to SoftwareConfigResources.                                                                                                                                                               
                                                                                                                                                                                                                                   
  ---                                                                                                                                                                                                                              
  7. gui/RaidionicsMainWindow.py                                                                                                                                                                                                   
                                
  [BUG] Medium — closeEvent and __on_exit_software have inconsistent dialog
                                                                                                                                                                                                                                   
  return code semantics (lines 76, 101)                                                                                                                                                                                            
                                                                                                                                                                                                                                   
  # closeEvent:                                                                                                                                                                                                                    
  if code == 0:   # Operation cancelled → ignore event (correct)
                                                                                                                                                                                                                                   
  # __on_exit_software:
  if code == 1:   # Operation approved → exit                                                                                                                                                                                      
                                                                                                                                                                                                                                   
  SavePatientChangesDialog.exec() returns QDialog.Accepted (1) or QDialog.Rejected                                                                                                                                                 
  (0). In closeEvent, code 0 cancels the close — correct. In __on_exit_software,                                                                                                                                                   
  code 1 exits — also correct, but the surrounding logic differs: closeEvent does                                                                                                                                                  
  NOT exit on approval (it just lets the event propagate), while __on_exit_software                                                                                                                                                
  explicitly calls sys.exit(). If the user has unsaved changes and accepts to discard                                                                                                                                              
  them via the File > Quit path, the changes are discarded without saving. This mirrors                                                                                                                                            
  closeEvent behaviour, but it is inconsistent with the dialog's label ("Save and                                                                                                                                                  
  exit" vs "Discard and exit") — worth auditing.                                                                                                                                                                                   
                                                                                                                                                                                                                                   
  [QUALITY] Medium — Double log handler setup (main.py:46, software_config.py:64)                                                                                                                                                  
                  
  SoftwareConfigResources.__setup() adds a FileHandler to the root logger (line 64                                                                                                                                                 
  of software_config.py). Then main() adds a second FileHandler to the same
  logger pointing to the same file (lines 46–51 of main.py). Every log line is written                                                                                                                                             
  twice. The first handler uses mode='a', the second uses mode='w' (truncating the                                                                                                                                                 
  file), so starting the GUI wipes whatever SoftwareConfigResources logged during                                                                                                                                                  
  setup.                                                                                                                                                                                                                           
  Fix: remove the handler setup from main() — the one in SoftwareConfigResources                                                                                                                                                   
  is sufficient (and logically belongs there). Or consolidate to one place.                                                                                                                                                        
                                                                                                                                                                                                                                   
  [QUALITY] Low — WorkerThread.run() indentation artifact (lines 34–43)                                                                                                                                                            
                                                                                                                                                                                                                                   
  class WorkerThread(QThread):                                                                                                                                                                                                     
      def run(self):
          sys.stdout = self

      time.sleep(0.01)   # ← executed at class definition time, not inside run()                                                                                                                                                   
   
  time.sleep(0.01) is at class body level. It runs once when the module is imported,                                                                                                                                               
  adding an invisible 10 ms delay at startup.
                                                                                                                                                                                                                                   
  [MEMORY] Low — LogReaderThread not joined on close (lines 78–80)                                                                                                                                                                 
                                                                                                                                                                                                                                   
  self.logs_thread.stop() is called in closeEvent but there is no .wait() call                                                                                                                                                     
  afterward. If the Qt event loop exits before the thread terminates, the thread may be
  killed mid-write, corrupting the log file on Windows (where file locks are enforced).                                                                                                                                            
                                                                                                                                                                                                                                   
  ---
  8. gui/SinglePatientComponent/CentralDisplayArea/CustomQGraphicsView.py                                                                                                                                                          
                                                                                                                                                                                                                                   
  [MEMORY] Medium — Annotation dicts never cleared on patient switch (lines 31–35)
                                                                                                                                                                                                                                   
  self.original_annotations = {}
  self.display_annotations = {}                                                                                                                                                                                                    
  self.overlaid_items = {}
  self.overlaid_items_display_parameters = {}
                                                                                                                                                                                                                                   
  These dicts accumulate np.ndarray slices and QGraphicsPixmapItem objects across                                                                                                                                                  
  patient switches. When a new patient is loaded, old annotation arrays remain                                                                                                                                                     
  referenced. Over many patient switches (batch mode), this leaks significant memory.                                                                                                                                              
  Fix: clear these dicts in the on_patient_selected / reset_central_viewer handler.                                                                                                                                                
                                                                                                                                                                                                                                   
  [STABILITY] Low — self.slice not bounds-checked before index use                                                                                                                                                                 
                                                                                                                                                                                                                                   
  self.slice is initially None and set by scroll/click events. Scattered access                                                                                                                                                    
  sites assume it is a valid integer. If a signal fires between patient deselection
  and new selection, an out-of-bounds slice index could cause an IndexError inside                                                                                                                                                 
  the display_* methods. A guard if self.slice is None: return at the top of each                                                                                                                                                  
  rendering method would close this window.                                                                                                                                                                                        
                                                                                                                                                                                                                                   
  ---                                                                                                                                                                                                                              
  9. gui/SinglePatientComponent/LayersInteractorSidePanel/AtlasLayersInteractor/AtlasSingleLayerCollapsibleGroupBox.py                                                                                                             
                                                                                                                                                                                                                                   
  [BUG] Low — toggle_all_structures silently no-ops on unpopulated widgets
                                                                                                                                                                                                                                   
  (line 136)      
                                                                                                                                                                                                                                   
  def toggle_all_structures(self, state):
      items = (self.content_layout.itemAt(i) for i in reversed(...))                                                                                                                                                               
      for i in items:                                                                                                                                                                                                              
          ...                                                                                                                                                                                                                      
                                                                                                                                                                                                                                   
  If the user has never expanded this group box, _widgets_populated is False and                                                                                                                                                   
  content_layout is empty. The atlas-level eye button calls this method — nothing
  happens. Fix: call self.ensure_widgets_populated() at the top of                                                                                                                                                                 
  toggle_all_structures.                                                                                                                                                                                                           
                                                                                                                                                                                                                                   
  ---                                                                                                                                                                                                                              
  10. gui/SinglePatientComponent/PatientResultsSidePanel/PatientResultsSinglePatientSidePanelWidget.py
                                                                                                                                                                                                                                   
  [QUALITY] Low — setStyleSheet called twice on patient_list_scrollarea
                                                                                                                                                                                                                                   
  (lines 110–113 and 143–215)
                                                                                                                                                                                                                                   
  The first call (lines 110–113) sets a minimal stylesheet that is immediately                                                                                                                                                     
  overwritten by the second call (lines 143–215). The first call is unreachable
  dead code; remove it.                                                                                                                                                                                                            
                  
  ---                                                                                                                                                                                                                              
  11. Integration Tests (integration_tests/)
                                                                                                                                                                                                                                   
  [QUALITY] Medium — Older tests still use bare sleep() instead of waitSignal
                                                                                                                                                                                                                                   
  test_patient_reloading_from_raidionics and test_patient_raidionics_annotation_edit                                                                                                                                               
  use sleep(5) / sleep(1) to wait for async operations. This makes them:                                                                                                                                                           
  - slow (always waits full duration even if operation finishes in 200 ms)                                                                                                                                                         
  - flaky (fails on slow CI runners, passes locally)                                                                                                                                                                               
                                                                                                                                                                                                                                   
  The new tests (test_patient_atlas_panel_population, test_patient_async_switch)                                                                                                                                                   
  correctly use qtbot.waitSignal(…, timeout=15000). The older tests should be                                                                                                                                                      
  updated to match.                                                                                                                                                                                                                
                                                                                                                                                                                                                                   
  [QUALITY] Low — window fixture has no teardown                                                                                                                                                                                   
                  
  @pytest.fixture                                                                                                                                                                                                                  
  def window():   
      window = RaidionicsMainWindow()                                                                                                                                                                                              
      ...
      return window   # ← never closed                                                                                                                                                                                             
                  
  Use yield + window.close() to guarantee the window is destroyed after each test,                                                                                                                                                 
  preventing state leaking between tests and resource warnings on the test runner.
                                                                                                                                                                                                                                   
  ---             
  Summary                                                                                                                                                                                                                          
                  
  ┌──────────┬───────┬──────────────────────────────────────────────────────────────────────────────────────────────────┐
  │ Severity │ Count │                                          Key locations                                           │
  ├──────────┼───────┼──────────────────────────────────────────────────────────────────────────────────────────────────┤                                                                                                          
  │ Critical │     2 │ backend_logic.py (missing return, blocking queue)                                                │
  ├──────────┼───────┼──────────────────────────────────────────────────────────────────────────────────────────────────┤                                                                                                          
  │ High     │     3 │ PatientParametersStructure.py, MRIVolumeStructure.py, AtlasStructure.py                          │
  ├──────────┼───────┼──────────────────────────────────────────────────────────────────────────────────────────────────┤                                                                                                          
  │ Medium   │    10 │ AtlasStructure, software_config, backend_logic, RaidionicsMainWindow, CustomQGraphicsView, tests │
  ├──────────┼───────┼──────────────────────────────────────────────────────────────────────────────────────────────────┤                                                                                                          
  │ Low      │     9 │ Throughout                                                                                       │
  └──────────┴───────┴──────────────────────────────────────────────────────────────────────────────────────────────────┘                                                                                                          
                  
  Top-priority fixes (in order)                                                                                                                                                                                                    
                  
  1. backend_logic.py:103 — add return after queue.put((1, results))                                                                                                                                                               
  when pipeline == {}.
  2. backend_logic.py:46,131 — add timeouts to both q.get() and                                                                                                                                                                    
  result.get() to prevent permanent GUI hangs.                                                                                                                                                                                     
  3. PatientParametersStructure.py:146–152 — fix property-called-as-method in                                                                                                                                                      
  set_output_directory.                                                                                                                                                                                                            
  4. MRIVolumeStructure.py:332–335 — guard _resampled_input_volume before
  calling np.min/max.                                                                                                                                                                                                              
  5. AtlasStructure.py:274–276 — fix .index.values[0] bug in
  get_class_opacity_by_name; add guards to get_class_display_color_by_label                                                                                                                                                        
  and get_class_opacity_by_label.                                                                                                                                                                                                  
  6. main.py + software_config.py — remove duplicate log handler setup.                                                                                                                                                            
  7. CustomQGraphicsView — clear annotation dicts on patient switch.                                                                                                                                                               
  8. Integration tests — replace sleep() with qtbot.waitSignal; add fixture teardown.
