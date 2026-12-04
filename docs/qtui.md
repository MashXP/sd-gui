# SD-GUI Qt app

Every note the app keeps about how it is built, one paragraph per line. The code carries a one-line crumb naming the section it is about.
## sd-gui
File: `sd-gui.py`

**module**
Resolve path to the 'src' directory

**module**
Qt reads QT_SCALE_FACTOR only when QApplication is built, so the saved scale goes in the environment here, before Qt exists. The GUI Scale note in theme.py explains it.
## package
File: `src/qtui/__init__.py`

**module**
The Qt rewrite of the SD-CLI desktop manager.
## command
File: `src/qtui/command.py`

**module**
CLI command construction, shared by the live preview and the runner.
Port of DesktopManager.build_command_list to plain state, so it can be tested without any Qt widgets.
## main_window
File: `src/qtui/main_window.py`

**module**
The application shell and the coordinator between tabs: the profile sidebar and parameter form on the left, the notebook of run controls, terminal, gallery, history, prompt helper and inpaint canvas on the right, one shared `AppState`, the command preview, the process runner, and the history database.

**OutputPanel**
The Output tab: a card-based run view with the generated file, its command in a mono box, a primary/danger/secondary action row, the status chip and the preview card. GUI Scale and theme live in the Settings tab, opened by the gear in the Profiles header.

**OutputPanel.__init__**
The header is a 14pt panel title, a stretch, the status chip (`#statusChip`), and the Open File and Open Folder pills. The Location line is its own `#locationCard`: a caption and a clickable accent link with a pointing-hand cursor, `NoTextInteraction` so it cannot be selected, and `mousePressEvent` wired to open the file.

**OutputPanel.__init__**
The Generated Command box is a read-only `QPlainTextEdit` at `COMMAND_HEIGHT` inside a `#commandCard` with a caption above it. Its `#commandBox` role gives it the mono stack and teal-on-near-black colours from the application sheet, showing the command the builder produced for the current state.

**OutputPanel.__init__**
The action row is a button hierarchy, not two equally weighted pills: Start Generation is the primary (`#primary`) accent fill with dark text easing to a lighter violet, Stop Process is an outlined danger pill (`#danger`) with a red border and text on card background, and Copy Command is a secondary pill at the row's right edge. Stop starts disabled; the pair is enabled/disabled together by the run lifecycle.

**OutputPanel.__init__**
The preview is its own `#previewCard`, centred and clickable like the location link. The layout order is header, location card, command card, action row, then the preview with the row's stretch, so the preview takes the leftover height.

**OutputPanel.newest_output**
The most recently modified image or video in the output folder (png, jpg, jpeg, webp, mp4), or None. This is the fallback the Tk preview used: a server run or a batch run writes names the box does not describe, so the newest file on disk is what the user actually wants to see.

**OutputPanel.set_output**
Shows the finished file scaled to the panel. A relative path is joined with the workspace; when that file is not on disk, `newest_output()` is previewed instead; when there is no file at all, the path is shown as caption text with an empty pixmap. A pixmap that fails to load (a video) is caption text as well. The scale is `OUTPUT_PREVIEW_MAX` with `KeepAspectRatio` and `SmoothTransformation`.

**TerminalPanel**
The Terminal Logs tab: the process output in a read-only box with `TERMINAL_STYLE`, `Copy Logs` and `Clear Logs` pills, and `maximumBlockCount` at `MAX_LOG_LINES` 500, so a long run cannot grow the widget's memory unboundedly. `content()` is what the seed extractor and the copy action read.

**MainWindow**
The shell: it owns the state, the database, the capabilities, the runner, the six tabs, the status chip, the toast overlay and the timer, and it is the coordinator every tab calls back into.

**MainWindow.__init__**
The window is titled "SD-CLI Desktop Manager" and opens at `WINDOW_WIDTH` x `WINDOW_HEIGHT`, the Tk app's geometry. The workspace folders (profiles, output, models, lora) are created first, then state, the `record_history` flag from settings, the history database, `cli_capabilities.discover(CLI_PATH)` for the sampler/scheduler/cache lists, the runner with `line` and `finished` wired, the last seed loaded from the newest history row, the status chip in the Output header, then the panels and tabs in order: Output, Terminal Logs, Generator, Gallery, History, Prompt Helper, Inpaint, Settings. `build_ui` is called, the state watches `init_img`, models and profiles are scanned, the profile box is filled, the form is synced and the command preview is built. The toast is a hidden `QLabel` with `toast_style()`, a `QGraphicsOpacityEffect` and a 120ms `OutQuad` fade-in on show, and a single-shot timer; the tick timer drives the running clock. The saved theme is applied at the end of construction, so the app opens in the scheme the user last picked.

**MainWindow.__init__**
The order matters: the tabs are built before `build_ui` so the notebook has its widgets, `sync_from_state` runs before `refresh_command` so the preview reflects the loaded defaults, and `record_history` is read before the first run so the first finished generation is logged with the flag the user set.

**MainWindow.build_ui**
Left is the parameter form, right is the notebook, in a horizontal `QSplitter` with handle `SPLIT_HANDLE`, both panes non-collapsible, equal stretch, starting at `PANE_WIDTH` each. The notebook gets `AnimatedTabBar` as its tab bar so the tab colours ease on hover, and `NOTEBOOK_MIN_WIDTH` as its minimum so all six tab labels show at once. The tabs are added in order: Output, Terminal Logs, Output Gallery, Prompt Helper, Execution History, Inpaint. The outer layout margin is `PANEL_MARGIN`. The suite resizes the window and checks the splitter panes keep their share.

**MainWindow.build_tab_menu**
The tab bar's corner button is a "▼" pill at `ICON_WIDTH`, with one menu entry per tab; clicking opens the menu at the button's bottom-left and each entry sets the notebook's index. `Qt.TopRightCorner` is `QTabWidget`'s default corner, so no corner argument is needed. The suite drives the menu entries and checks the notebook's index changes.

### GUI settings

**MainWindow.open_settings**
The gear in the Profiles header jumps to the Settings tab, where the scale and theme controls live. There is no separate gear menu: each setting has one control in one place. The suite clicks the gear and checks the notebook index.

**MainWindow.apply_theme**
Applies a named theme live: rebuilds the application stylesheet with that accent, then recolours every `HoverButton` that paints its own pill. Primary, danger and default roles are handled separately, so Start follows the accent (its hover fill is `lighten(accent, 0.2)`, a lift that reads on every theme), Stop stays red and the rest follow the default palette. Called once at startup with `saved_theme()` and again whenever the Settings tab's theme combo changes; the suite switches Teal and back to check both the sheet and the primary pill.

**MainWindow.reload_app**
The full reload: if a generation is running it asks before killing it, closes the window, then `os.execv(sys.executable, [sys.executable, <repo>/sd-gui.py])` replaces the process, so everything is rebuilt from disk and a newly saved GUI Scale takes effect at once. It replaces the old model-only Reload button in the Profiles header; the workspace rescan method remains for the suite's dropdown checks. The suite patches `os.execv` and checks the executable and entry path.

### command preview

**MainWindow.refresh_command**
Writes `shlex.join(build_command(state))` into the Output tab's command box, so the preview is exactly the token list the runner will launch. Every field write ends with this call, which is why the form's write-through goes through `Form.changed_now`.

**MainWindow.copy_command**
Copies the joined command to the clipboard and shows the toast.

**MainWindow.sync_init_img**
Shows the same Input Image path in both boxes: the inpaint tab's picker and the Generator tab's Image-to-Image row. The state watch on `init_img` fires this, so picking the input image on one tab updates the other, and both writes are blocked at the box so the update does not loop back through state.

**MainWindow.copy_to_clipboard**
Qt's clipboard works on every platform with no display-server branch, so this is the only clipboard call in the app. `copy_logs` truncates to the last 50000 characters with a header line saying so, so a huge log does not blow up the clipboard.

### run lifecycle

**MainWindow.start_generation**
Builds the command, checks the binary exists on disk (and says where to build it if not), clears the terminal, writes the launching line, disables Start and enables Stop, resets the status to "0.0s" in accent, starts the 100ms tick timer, and hands the command to the runner with the workspace as the working directory. It returns immediately when a run is already in progress, so the Start pill cannot launch two processes.

**MainWindow.stop_generation**
Asks the runner to stop the process.

**MainWindow.tick**
While a run is in progress, writes the elapsed seconds to the status label, one decimal, every 100ms.

**MainWindow.on_line**
Appends a process line to the terminal panel. The runner emits `line` for both stdout and stderr, so the terminal is the single place process output lands.

**MainWindow.on_finished**
Restarts the controls (Start enabled, Stop disabled), stops the timer, writes "Finished in Ns" to the status chip, then records the run: the seed the process reported, the mode, steps, CFG, sampler, the output path (normalised to `output/…`), generation time, prompt, negative prompt, model and the full command, when `record_history` is on; the history table is refreshed, the gallery is refreshed, the Output tab shows the file, the notebook jumps to the Output tab, and the toast says the same as the status line. A database failure is reported in the terminal rather than as a dialog, so a finished generation is never lost to a logging error.

**MainWindow._extract_seed**
Finds the seed the process printed, searching the terminal text with the three patterns (`seed:`, `using seed`, `seed =`), case-insensitive, falling back to the box's value or "0". The actual seed, not the requested one, is what gets recorded, so a random-seed run can be reproduced from the history.

**MainWindow._load_last_seed**
The seed of the newest history row, read at startup so "apply previous seed" works in a fresh session. A row with a non-numeric seed is skipped, and a database that cannot be read returns None.

**MainWindow.roll_seed**
Picks a random seed up to `SEED_MAX` and syncs the form, so the box, the preview and the command all show the rolled seed. The Seed row's Random checkbox fires this when it is turned on.

**MainWindow.apply_previous_seed**
Reuses the last seed: writes it, turns random off, syncs the form, and says which seed was reused. Without a recorded seed it says so and does nothing.

### profiles and workspace

**MainWindow.on_profile_selected**
Loads the profile into state, syncs the form, refreshes the command and says which profile loaded. An empty name does nothing, so the profile box's blank entry is not a load.

**MainWindow.save_profile**
Saves the current state under the name in the box, then refreshes the profile list, refills the combo, selects the saved name and says so. An empty name is refused with a toast, matching the Tk app.

**MainWindow.rename_profile**
Renames the selected profile's `.env` file to the name in the box, refusing: no current profile, no new name, same name, missing file, and a name that already exists, each with its own toast. After a successful rename the list is refreshed, the combo shows the new name, and the name box follows.

**MainWindow.delete_profile**
Removes the selected profile's `.env` file, refreshing the list and clearing the combo and the name box. A missing file is reported, not silently ignored.

**MainWindow.reload_workspace**
Rescans models, LoRAs, profiles and the binary's own option lists from `sd-cli --help`, refills the profile box, the sampler, scheduler and cache picklists, the scanned path dropdowns, and refreshes the command, then reports how many models and LoRAs were found. A new model on disk becomes selectable without restarting the app.

**MainWindow.set_record_history**
Sets the flag and persists it, so the choice survives a restart.

**MainWindow.show_toast**
A small transient overlay near the bottom-centre of the window: the label is resized to its text, placed at the horizontal centre and `height - toast height - 40` from the top, raised above the tabs, and hidden by the single-shot timer after `duration` (1500ms by default). A `QGraphicsOpacityEffect` and a 120ms `OutQuad` `QPropertyAnimation` fade from 0 to 1 on each show, restarted when a message replaces a previous one; one overlay widget is reused for every message, so a burst replaces the text instead of stacking widgets. The fade is the only animation outside the hover eases: it runs once per message, on opacity alone, with no per-frame painting of the app.

**MainWindow.closeEvent**
Asks before killing a running generation, then stops the window's process: closing the window on an accidental click must not end a long run silently. The dialog's default button is Cancel, so the safe answer is the one a stray Enter takes; Cancel keeps the process running and the window open, Ok kills the process and closes. When no run is in progress, the close is accepted with no dialog. The suite replaces the question dialog with a canned answer and checks both directions, and this check is last because closing stops the event loop the other checks run on.

**run**
Entry point: build `QApplication`, install the theme, show the window, enter the loop. The GUI Scale is already in the environment from `sd-gui.py`, so Qt starts at that size; `run()` does not read the environment itself.
## profiles
File: `src/qtui/profiles.py`

**module**
Profile (.env) compatibility with the Tk app: the same keys and formats.

**load**
A profile saved without VIDEO_SECONDS still gets a Seconds value: it is derived from Frames / FPS, as the Tk app does, so the box is not left blank.
## runner
File: `src/qtui/runner.py`

**module**
QProcess wrapper for the sd-cli / sd-server run.
Signals replace the Tk queue + after() polling: output lines and the finished run are delivered straight to the window on the Qt event loop.

**ProcessRunner**
Runs one generation process at a time, merging stdout and stderr.

**ProcessRunner.stop**
Asks the process to terminate; it gets a kill after grace time.

**ProcessRunner.kill**
Kills the process and marks the run as over right away: on quit there is no point waiting for the finished signal, the window is closing.
## state
File: `src/qtui/state.py`

**module**
Cross-platform application state for the Qt UI.
Plain Python values instead of Tk StringVars: widgets read and write these attributes directly, so the command builder and profile code stay testable without a GUI.

**module**
Paths used by the models directory scanner.

**AppState**
All user-editable settings plus the two row lists.

**AppState.__init__**
keys: image, video, audio, video_audio

**AppState.__init__**
keys: attribute -> callbacks, run after that attribute is written by a widget

**AppState.notify**
Runs the watchers of an attribute, e.g. the inpaint tab watching init_img.

**AppState.scan_models**
Collects model paths relative to the workspace, for editable combos.
## tab_gallery
File: `src/qtui/tab_gallery.py`

**module**
Output gallery: the thumbnail grid over the output folder.

**columns_for**
How many cards fit side by side in a pane of this width. The grid fills the pane, so the number of columns follows its width: a fixed column count pushes the last cards past the right edge, which the pane cannot show.

**open_external**
Opens a file with the platform's default handler.

**Card**
One gallery tile: thumbnail plus filename. A click opens the file.

**GalleryTab.__init__**
The grid re-wraps when the pane is resized, so the cards always fit.

**GalleryTab.clear_grid**
Removes every card from the grid and from the screen.

**GalleryTab.relayout**
Places the cards in as many columns as the pane fits.

**GalleryTab.refresh_gallery**
Rebuilds the cards, newest file first.
## tab_generator
File: `src/qtui/tab_generator.py`

**module**
The Generator page: profiles, every parameter section, and the live command. It is the left pane of the window, a scrollable form of collapsible sections, every field bound to `AppState`, and the layout logic that shows only the sections the current mode can act on.

**module**
`REF_KINDS` maps each reference kind to (label, file filter, is-directory, has-preview-cell): image, video frames (a directory, no filter), audio, and video audio. `VIDEO_REF_KINDS` is the group that only applies to video generation. `THUMB` is `REF_THUMB`, the fixed preview cell. `BASE_SECTIONS` are the three sections every mode shows; `GENERATION_SECTIONS` are the eight sections a generation uses; `MODE_SECTIONS` maps each Generation Mode to the exact tuple of sections it uses, so `img_gen` and `adetailer` get the references, `vid_gen` adds Video & Flow, `upscale` gets the upscale section plus img2img, and `convert` and `metadata` get only sizes.

**module**
`MP_MIN` 0.1 and `MP_MAX` 16.0 are the megapixel budget the +/- buttons and the slider step through, the same range the Tk app used. `IMAGE_EXTS` is the frame-name list a video-directory preview cell looks for, the same list as the Tk app.

**preview_source**
The image a path previews: the file itself, or the alphabetically first frame when the path is a video frame directory; None when it is missing, as in Tk's `ref_preview_source`. A relative path is joined with the workspace. The row thumbnail and the preview window share this one function, so the cell and the popup never disagree about what the path points at. The suite seeds a frame directory and checks the cell shows the first frame.

**ThumbLabel**
A fixed preview cell of `REF_THUMB` square; a click opens the image in its own window. It is given a getter, not a value, so the picture follows the path in the row's box, and it shows "?" when a path is set but nothing readable is there, and nothing when the path is empty.

**ThumbLabel.open_preview**
The full path is captioned under the picture, word-wrapped to the image width, as in the Tk preview window; the caption is secondary text.

**ThumbLabel.open_preview**
Escape closes it, the same as Tk's binding, and the window is fixed to the picture plus the caption line (`preview.width + 2 x PREVIEW_PADDING` by `preview.height + CAPTION_ROOM`), so it opens exactly around the picture, centred at `PREVIEW_SIZE`.

### construction helpers

**GeneratorTab.field_label**
A form label in the shared label column, fixed at `LABEL_WIDTH`, so fields line up across every section.

**GeneratorTab.add_row**
A label, a widget, an optional extra, then a stretch, added as a layout row. The stretch keeps a fixed-size widget at its own width and pushes the leftover space to the right, which is how a row of icon buttons reads.

**GeneratorTab.section**
Registers a `Section` by title in `self.sections`, which is what `apply_mode` uses to show and hide whole sections.

**GeneratorTab.build_ui**
The form column has `FORM_MIN_WIDTH` as its minimum — the widest row plus the scroll bar — and the panel margin around it.

**GeneratorTab.build_left**
The header line is a 14pt "Profiles" panel title, a stretch, a "⚙" gear pill that jumps to the Settings tab, and a "Reload App" pill that restarts the process. Below it the profile row lives in a `#profileCard` frame with `INNER_MARGIN` padding: the editable profile combo, the profile-name box, and the Save, Rename and Delete pills. The left pane is a named `#sidebar` widget that sits on the page background like the rest of the window, so the section cards are the only boxes on it. The rest is a `QScrollArea` (widget-resizable) holding the form with `INNER_MARGIN` margins and `ROW_SPACING` between sections, so the form scrolls vertically and every section keeps its full width.

**GeneratorTab.build_left**
The profile combo is editable, so typing filters it, and its text is the profile to load: a change that names a known profile loads it, a typed fragment does not.

**GeneratorTab.build_form**
Base Generation starts expanded. Binary Mode is a non-editable picklist (`sd-cli` / `sd-server`) wired to the server/cli layout switch, and Generation Mode is a non-editable picklist of the six modes wired to `apply_mode`. Backend Execution, Art Style (`None` plus every `ART_STYLES` name) are non-editable picklists, so a picklist in a plain row keeps its own width.

**GeneratorTab.build_form**
Six model path rows share the scanned-models list: Diffusion Model, T5XXL, LLM, VAE, LLM Vision Tower, Audio VAE, each with the model filter and its own picker title. They are built in a loop so one row shape covers all six.

**GeneratorTab.build_form**
Prompts starts expanded: the prompt box, the Negative Prompt label and box, both `ResizableText` with the persisted line counts, and the word-delete shortcuts on both boxes. The negative-prompt label and box are registered as CLI-only widgets, because `sd-server` has no negative prompt flag.

**GeneratorTab.build_form**
Resolution & Sampling starts expanded. Width and Height are editable picklists with the usual sizes, both wired to the readout. Aspect Ratio is a non-editable picklist from `resolution.ASPECT_RATIO_LABELS` and drives the size recompute. The Megapixels row is the value box, the "-" and "+" icon buttons (0.1 per step, tooltips naming the direction), the slider (range 0.1-16.0 in tenths, `SLIDER_WIDTH`), and the "MP" label. The next row starts at the same x as the Megapixels box (spacing `LABEL_WIDTH + ROW_SPACING`) so the columns line up: the `/ step` box, then the readout at the row's right edge, as in Tk's packed row.

**GeneratorTab.build_form**
Steps and CFG share a paired row; Seed is a box plus the Random checkbox (turning it on rolls a seed); Max VRAM is a box; Batch Count and Begin Idx share a paired row; Output Filename is a path row. Batch and Output are registered as CLI-only. Listen IP and Port share a paired row and are registered as server-only, so the server layout shows them and hides batch, output, and the negative prompt.

**GeneratorTab.build_form**
Sample & Steps is a pair of picklists built from the capabilities read out of `sd-cli --help`: the sampling methods, and the schedulers with a leading blank entry. Video & Flow is one row of four labelled boxes (Flow, Sec, Frames, FPS) with the seconds/frames/fps linkage wired. Guidance & SLG is a Distilled Guidance box and a paired SLG Scale / Skip Layers row.

**GeneratorTab.build_form**
LoRA Configuration: the Enable LoRA checkbox and the Multiplier box, the Apply Mode picklist, a container for the rows, and the "+" and ">" pills, `ICON_WIDTH` and `PILL_WIDTH` with tooltips naming what they do. A row is added at build time, so the section is never empty.

**GeneratorTab.build_form**
Image-to-Image & Highres Fix: Input Image and End Image as path rows with preview cells, Denoise / Hires Fix box plus the Enable Hires Fix checkbox, paired Hires Scale / Denoise, Hires Steps, Hires Upscaler, paired Hires Width / Height, the upscaledirs path row, Hires Tile Size, Hires Sigmas.

**GeneratorTab.build_form**
Upscale is the ESRGAN model path row and a paired Repeats / Tile Size row. ControlNet is the model path, the control image path, the strength box, and the control video frames directory row.

**GeneratorTab.build_form**
VAE & Performance Flags is the VAE Tile Size box and six checkboxes: VAE Tiling, VAE Conv Direct, Offload to CPU, Diffusion FA, Circular Padding, Disable Metadata. Reference Conditioning (Ref2VA) is one group per kind: the kind's label, its "+" (add a row) and ">" (pick a file, add it as a row) pills, and a container of rows; each kind starts with one empty row. Cache Settings is the cache mode picklist (from the capabilities, with "none" first) and the cache options box. Advanced & Extra Flags is a path row with no picker button, so the box takes the whole row.

**GeneratorTab.build_form**
The last line of `build_form` is `apply_mode()`, so the form opens showing the sections the current mode uses, not the full list.

**GeneratorTab.apply_mode**
Shows the sections the current Generation Mode uses and hides the rest. The reference groups are additionally hidden for the video-only kinds unless the mode is `vid_gen`, so an image run never shows a video frames row. Hiding a row, not removing it, keeps every binding and every typed value in place: switching back to the mode shows them again. The command is refreshed because the set of visible fields is what the builder reads. The suite flips through the modes and checks which sections and which reference groups are visible.

**GeneratorTab.two_fields**
Two boxes on one row, each right next to its label: a grid with fixed column widths `LABEL_WIDTH`, `FIELD_WIDTH`, `LABEL2_WIDTH`, `FIELD_WIDTH` and a stretch column after them, so every paired row on the form has the same geometry, the boxes are the same size, and the label sits right in front of its box. A `None` second widget leaves the slot empty, which is how a single box keeps the paired geometry. Each box gets `pair_field`, so its width is fixed and it is marked as a column box. The suite expands every section, measures every column box, and checks that a fixed box is exactly the column width, a filling box is at least the column width, and the gap between a label's right edge and its box is the row's spacing.

**GeneratorTab.pair_label**
The label in front of the second box, fixed at `LABEL2_WIDTH`, one width for every row so the second boxes all start at the same x.

**GeneratorTab.field_row**
One field after its label, the way Tk's sticky column fills the row. `fill=True` puts the box in a filling column (so it takes the rest of the row); `fill=False` adds a stretch after the box, so a picklist keeps the width its widest item needs. The suite measures picklists and fills separately.

**GeneratorTab.path_row**
A path row, optionally with a preview cell in front of the box. The cell is given a getter for the state attribute, so it repaints when the box's text changes, and it is registered in `preview_thumbs` with its attribute so a profile load repaints it. `no_button` builds a plain filling line edit and registers the row's binding directly, for the Extra CLI Flags row, which has no picker.

**GeneratorTab.path_row**
The preview cell and the box share `path_inner`, so the box in a combo-based path row gets the same repaint wiring as a plain line edit row.

### state <-> widgets

**GeneratorTab.open_settings**
The gear button calls the window's `open_settings`, which selects the Settings tab. The button carries no menu or settings logic of its own.

**GeneratorTab.set_profiles**
Refills the profile list without triggering a profile load: clear, add the blank entry and the names, all under a `QSignalBlocker`, then set the minimum width to the widest name plus the arrow so the box shows a whole profile name, and select the state's profile. A refill must never load a profile, because loading a profile overwrites the form the user is editing.

**GeneratorTab.on_profile_text**
Loads a profile only when the box holds a complete profile name, so typing a fragment to filter the list does not load anything.

**GeneratorTab.update_option_lists**
Repopulates the sampler, scheduler and cache lists from `sd-cli --help` after a reload, keeping the current selection, under a blocker, so a reload does not write a new value into state.

**GeneratorTab.refresh_paths**
Re-seeds every scanned dropdown after a workspace rescan: the model boxes (through the form), the reference boxes, and each LoRA row's list, keeping the text in each box. LoRA lists always start with the "lora" directory prefix, so a relative path stays relative after a rescan.

**GeneratorTab._clamped_lines**
Reads a stored line count, falling back to the default on junk, clamped to `MIN_LINES` 1 and `MAX_LINES` 16, so a corrupt settings value gives the default box height.

**GeneratorTab.on_prompt_height**
Keeps the dragged prompt height in memory and writes `prompt_lines` when a drag is released.

**GeneratorTab.on_neg_height**
Keeps the dragged negative-prompt height, persisting `neg_prompt_lines` on release.

**GeneratorTab.res_multiple**
The latent multiple the sizes are rounded to: `int(float(...))` of the box, 8 when the box is empty or junk, clamped to at least 1, clamped the same way the Tk app clamps it.

**GeneratorTab.step_megapixels**
Nudges the megapixel budget by one step, clamped to 0.1-16.0 and rounded to 2, writes it as one decimal, and applies it to the size.

**GeneratorTab.on_mp_slider**
Dragging the megapixel slider writes the budget (the slider is in tenths), then applies it to the image size like the +/- buttons do.

**GeneratorTab.apply_megapixels**
Applies the current megapixel budget to the image size. In Custom mode the size is scaled in place to hit the budget at the current latent multiple, the boxes are synced, and the readout is refreshed; an unparseable budget leaves the boxes alone and only refreshes the readout. In a fixed aspect ratio mode the whole size is recomputed from the ratio, because the ratio determines both sides.

**GeneratorTab.update_readout**
Shows the size and the megapixels it produces, so the readout follows every size field as it changes, and keeps the megapixel slider in step with the budget the other size fields write. The slider is mirrored under a `QSignalBlocker`, because writing the value would otherwise fire the slider's own write-back. The suite types a custom size and checks the readout, the slider and the boxes.

**GeneratorTab.on_resolution_change**
Recomputes width and height from the aspect ratio and the megapixel budget, writes them, refreshes the readout last so it reflects the dimensions just written, syncs the boxes and refreshes the command. A custom or empty ratio does not recompute: the user's typed size stands.

**GeneratorTab.on_video_seconds_change**
Typing Seconds writes Frames (seconds x fps, at least 1), as the Tk app does, and writes an empty Frames when Seconds is emptied. The write is skipped when Frames already matches, so typing does not churn the box.

**GeneratorTab.on_video_frames_change**
Typing Frames writes Seconds (frames / fps, rounded to 2).

**GeneratorTab.on_fps_change**
A new frame rate re-derives whichever of Seconds and Frames is filled in, Seconds first, and refreshes the command when neither is. The suite drives all three boxes and checks the derived pairs.

**GeneratorTab.browse_lora_dir**
Adds a row for a LoRA file picked from anywhere on disk, stored as the workspace-relative path.

**GeneratorTab.build_lora_widget**
One LoRA row: enable checkbox, path combo (the scanned LoRA list with the "lora" prefix first), strength box at `SMALL_BOX_WIDTH`, the ">" picker, the "x" remove. The widgets write into the row dict, which is the same dict the command builder reads, so a row's widgets and its data can never disagree. The path combo is registered in `lora_combos` so a rescan re-seeds it.

**GeneratorTab.build_lora_widget**
The box is the only writer of the row's fields, so `row.update(...)` is the single place the row's path, strength and enabled values are set from the UI, and each write refreshes the command.

**GeneratorTab.build_lora_widget**
A LoRA row is not a `Form` binding: the rows come and go at runtime, so they keep their own wiring and the state's row list is the source of truth.

**GeneratorTab.add_ref_row**
Records a new row in the state and builds its widgets, so a row is added to state exactly once.

**GeneratorTab.build_ref_widget**
One reference row: preview cell (image and video kinds only), path box, remove. Used by `add_ref_row` and by `sync_from_state`, so rebuilding from the state never appends to it. The path box takes the extra width; the preview cell and the icon keep theirs. Editing a row's text finds the row's index in its container and writes the text at that index, so a row edit updates the same list index the command builder reads.

**GeneratorTab.build_ref_widget**
The preview cell is bound to the row's own path (a getter closure), so the cell repaints when the box's text changes, and shows the first frame of a frame directory.

**GeneratorTab.browse_ref_file**
Picks a reference file, or a frame directory for `--ref-video`, and adds the picked path as a new row, as Tk's browse button does. The directory kinds open `native_directory`, the file kinds the filter for that kind. The suite clicks the browse pill with the dialog stubbed and checks a row is added with the relative path.

**GeneratorTab.remove_ref_row**
Finds the row's index in its container, pops the state list at that index, and unparents the widget. Removing the widget before the pop would shift the indices, so the pop is by the widget's own position.

**GeneratorTab.set_init_img_text**
Updates the Input Image box and its thumbnail when the inpaint tab picks the same image. Signals are blocked, so the write does not loop back through state, which is what lets `sync_init_img` write both boxes from one state change.

**GeneratorTab.sync_from_state**
Refreshes everything from state after a profile or history load: the form's bindings, the Input Image box and thumbnail, both prompt boxes under blockers, the profile combo and the name box, the size readout, then rebuilds the LoRA rows and the reference rows from the state lists (the containers are emptied first, so a rebuild never appends), then applies the binary-mode layout and refreshes the command. Rebuilding rows from state is the invariant: a load must not create rows state does not have, and must not leave rows state has removed.

**GeneratorTab.update_layout_for_binary_mode**
`sd-server` shows the Listen IP / Port row and hides the CLI-only rows (negative prompt, batch count, begin index, output filename); `sd-cli` shows those and hides the server row. The command is refreshed after the switch, because the two binaries take different flags. The suite flips Binary Mode and checks which rows are visible, and checks the command preview follows.
## tab_history
File: `src/qtui/tab_history.py`

**module**
Execution history: the paginated table over the SQLite history database.
Row selection is the table's own selection model, so drag multi-select, Shift+Click range and Ctrl+Click toggle are Qt's built-in behaviour; the Tk checkbox column and its hand-rolled drag logic are not needed.

**module**
The columns Ctrl+C copies: Prompt and Seed, the same two Tk's binding gates on.

**HistoryTab.build_ui**
Ctrl+C copies the Prompt or Seed cell, the same gating as Tk's binding on the history tree, and Delete / Backspace delete the selected rows. The context is scoped to the table, so these keys in a text box never reach the history tab.

### table contents

**HistoryTab.refresh_table**
Rebuilds the current page and clamps the page index.

### actions

**HistoryTab.selected_ids**
The ids of the selected rows, taken from the table's own selection model.

**HistoryTab.copy_selection**
Ctrl+C copies the selected Prompt or Seed cell, the same gating as Tk: those are the cells worth copying, and the toast names which one was copied.

**HistoryTab.on_double_click**
Jump to the Generator so the loaded parameters are on screen, as Tk does.

**HistoryTab.paint_record**
Text and colours follow the recording state.
## tab_inpaint
File: `src/qtui/tab_inpaint.py`

**module**
The Inpaint tab: brush a mask on the img2img input image. Prompt, model, steps and output settings stay in the Generator tab; this tab owns only the mask. It paints at the input image's full resolution, keeps `state.mask` pointing at the PNG, and leaves the command builder to emit `--mask`. Colour and opacity are display-only overlay aesthetics: the saved mask stays a binary 0/255 PNG, so the overlay never changes what the binary sees. `MASK_FILENAME` is "inpaint_mask.png", the default name in the workspace.

**Swatch**
The clickable colour chip in front of the Color button, as Tk's swatch is: `SWATCH_WIDTH` x `SWATCH_HEIGHT`, pointing-hand cursor, a tooltip naming what it is, and a `clicked` signal so the chip and the pill share one action.

**Swatch.set_color**
Paints the chip with the overlay colour, so the chip is the only place the overlay colour is shown, and the Color pill keeps its resting colours.

**MaskCanvas**
Qt's graphics view: the input image and the mask overlay are scene items, so zoom, pan and fit come from the framework. The wheel zooms under the cursor, Shift + wheel pans horizontally, Ctrl + wheel pans vertically, and reset_zoom fits the image back in the frame. Strokes are painted into the full-resolution mask, so the saved PNG is always the image's own size.

**MaskCanvas.__init__**
The canvas is fixed at `CANVAS_MAX` square, painted the card colour, with antialiasing and smooth pixmap transform off so the brush edges stay pixel-exact, `AnchorUnderMouse` so a zoom keeps the point under the cursor in place, and `NoDrag` so the canvas never pans on a plain drag — dragging is the brush. The class constants are the interaction steps: `ZOOM_STEP` 1.25 per wheel notch, `MIN_ZOOM` 0.1, `MAX_ZOOM` 8.0, `PAN_STEP` 40 scene pixels. Resting values: colour `#ef4444`, opacity 43, brush 30, tool "brush".

**MaskCanvas.load**
Loads a full-resolution image, starts a blank mask of the same size, and fits the image into the frame. The mask is `Format_Grayscale8` filled with 0, so a saved mask is binary black/white; the cover and the tint are transparent pixmaps the same size as the image; the scene rect is set to the image's own size, so scene coordinates are image pixels. A null image clears every layer, emits `changed` and returns False.

**MaskCanvas.load**
Two layers of the same geometry: the mask is what gets saved (`white` = regenerate), the cover is what the overlay is cut from, and the tint is the flat colour layer drawn over the image. Keeping the saved mask and the display overlay in separate layers is what lets colour and opacity change without touching the file.

**MaskCanvas.reset_zoom**
Fits the whole image in the frame and centres it: reset the transform, take the smaller of the width and height ratios, clamp to the zoom range, scale, and centre on the image's middle. With no image, the zoom resets to 1.

**MaskCanvas.zoom_by**
Zooms by one wheel notch, clamped to the usable range, scaling by the ratio of the target to the current zoom. When the target is already the clamp, nothing is scaled, so a wheel at the limit does not move the view.

**MaskCanvas.pan_by**
Moves the view through its scrollbars. While the whole image fits the frame, the scrollbar range is empty (`maximum <= minimum`), so the keys do nothing: there is nothing to pan.

**MaskCanvas.wheelEvent**
The wheel's angle delta decides the direction: Shift pans horizontally, Ctrl pans vertically, plain wheel zooms by `ZOOM_STEP` up, its reciprocal down. A zero delta (a horizontal wheel) is ignored. The event is accepted so the scroll area does not also scroll.

**MaskCanvas.stroke**
One stroke: white on the mask for the brush, black for the eraser, and the same geometry on the cover, where the eraser erases the cover with `DestinationOut`. Overlapping strokes cannot darken the paint: repainting the same pixels is idempotent on both layers, because the tint is built from the coverage, not from the strokes.

**MaskCanvas._draw**
Draws one stroke on a painter: a round-capped, round-joined line of the brush width for a drag, and a filled disc of radius brush/2 for a single click. Qt paints nothing for a zero-length line, so a click has to be drawn as a disc.

**MaskCanvas.refresh_overlay**
The tint is one flat layer: the current colour at the current opacity, cut to the cover. Applying the opacity to the whole coverage at once is what keeps a stroke from stacking alpha where its segments overlap — painting the overlay per stroke with SourceOver would add alpha at every overlap. The mask is untouched, so the saved PNG does not change.

**MaskCanvas.refresh_overlay**
The compositing is `DestinationIn`: keep the tint colour, set its alpha to cover alpha x opacity. The alpha is `opacity * 255 / 100`, so the slider's 0-100 range maps to the pixmap's 0-255.

**MaskCanvas._clamped**
Scene coordinates are image pixels, so no display scale is involved: the view's transform is the scale, and `mapToScene` undoes it. The point is clamped to 0..width-1 and 0..height-1, so a stroke at the edge lands on the last pixel instead of off the image.

**MaskCanvas.mousePressEvent**
A press starts a stroke when a mask exists and the button is left or right; the point is mapped and clamped, `last` is set, and the stroke is a disc. Right-button and the eraser tool both erase, so the mouse gives a second way to erase without switching the radio.

**MaskCanvas.mouseMoveEvent**
While a press is held, each move draws the segment from `last` to the current point and moves `last` forward, so a drag is a chain of round-capped segments that join without gaps.

**MaskCanvas.mouseReleaseEvent**
Ends the stroke chain and emits `changed`, which is what writes the mask PNG.

**MaskCanvas.clear**
Fills the mask black, clears the cover, refreshes the overlay, emits `changed`.

**MaskCanvas.save**
Writes the mask PNG, False when there is no mask.

**CompareView**
Old on the left, new on the right, with a divider you drag: the same reveal as ComfyUI's Compare node. Slide the divider left to see more of the new image, right to see more of the old one. Both images are drawn in one frame, so they line up.

**CompareView.paintEvent**
Both images are scaled to the frame with `KeepAspectRatio` and centred, so the same content sits at the same place in both. The divider is the clip: everything to its right shows the new image. The divider is a 2px accent line with a round handle at its middle, drawn after the clip is released.

**CompareView.set_fraction**
The divider follows the pointer, clamped to 0..1 as a fraction of the frame's width, so the split position is resolution-independent.

### image and mask state

**InpaintTab.mask_name**
The mask file the box names; the app's default when the box is empty. The name is the whole definition of the path, so `--mask` and the saved PNG always agree.

**InpaintTab.build_ui**
The header is the 12pt title and the hint line, which states the wheel rules (wheel zooms, Shift + wheel pans left/right, Ctrl + wheel pans up/down) and the erase rules (Eraser radio or right-drag), so the interaction is written where the user needs it. The Input Image row is the shared label width and a `Form.path` row.

**InpaintTab.build_ui**
The tools row is Use mask, Brush, Eraser, the Size label, the size box (`SMALL_BOX_WIDTH`, centred), the size slider (1-200, `SLIDER_WIDTH`), Clear and Reset Zoom. The mask row is the Mask label, the name box (`MASK_NAME_WIDTH`), Save Mask and Compare. The style row is the Overlay label, the swatch, the Color pill, the Opacity label, the opacity slider (0-100, `SLIDER_WIDTH`) and its value label.

**InpaintTab.build_ui**
The canvas and the compare view sit in one row, top-aligned and horizontally centred, each with stretch 0 so they keep their fixed size; a trailing stretch puts the leftover space below the canvas, so the canvas does not stretch when the tab is resized.

**InpaintTab.build_ui**
Compare is a checkable pill: on, the canvas is hidden and the divider view is shown; off, the status line goes back to the mask status. The checkable pill is the only toggle, so the canvas and the compare view are never both visible.

**InpaintTab.set_input_text**
Writes the inpaint Input Image box from state, without firing its signal, so the Generator tab's box can be synced from the same write. `sync_init_img` writes both boxes, and blocking each one keeps the pair from looping.

**InpaintTab.load_image**
Loads the current Input Image. An unchanged path does not wipe a mask that is already drawn: the source path is remembered, and a state write that repeats the same path returns without touching the canvas. A successful load sets the status to "Mask: name (WxH)", saves the mask, and points `state.mask` at it. A missing image sets the status to "Set an Input Image first.", clears `state.mask` when Use mask is on, and refreshes the command, so the command never emits `--mask` for a file that does not exist.

**InpaintTab.save_mask**
Writes the mask PNG and points `state.mask` at it, so the checkbox always has a valid `--mask` path behind it. The canvas's `changed` signal is wired to this, so every stroke and every clear writes the file.

**InpaintTab.save_mask_named**
Save Mask writes the painted mask under the name in the box and says where it went, including the image's size. The box is the whole definition of the path, so this is the same write the auto-save does on every stroke, only reported.

**InpaintTab.on_name**
The box names the mask file, so `--mask` follows it while Use mask is on. Editing the name does not move the file on disk: the file is written on the next stroke, so the command and the file agree by name, and the write happens with the paint.

**InpaintTab.on_compare**
Compare mode swaps the canvas for the divider view: the image you painted on the left, the latest output on the right. The old image is the canvas's own base pixmap, so it is the exact image the mask was painted on, and the new image is the Output tab's current path (workspace-joined, only if it is a file). The status line says which side is which and that the divider is draggable.

**InpaintTab.on_toggle**
Use mask writes `state.mask_enabled`, and `state.mask` is the box's name when the mask exists and empty when it does not, so the command builder sees a valid path or none.

**InpaintTab.on_size_text**
Keep the brush size a usable number: the box is free text, as Tk's entry is, so a junk value is ignored and a valid one is clamped to 1-200. The canvas, the state field and the slider all follow, and the slider is written under a `QSignalBlocker` so the mirror does not fire the slider's own write-back.

**InpaintTab.on_size_slider**
Dragging the slider sets the brush size and writes the box next to it, under a blocker for the same reason.

**InpaintTab.sync_size**
A profile load writes `state.brush_size`: box, slider and canvas follow it, both mirrors blocked, so loading a profile sets the brush without firing the size writes.

**InpaintTab.on_opacity**
The opacity slider sets the canvas opacity and rebuilds the overlay, so the whole coverage changes alpha at once, exactly as `refresh_overlay` defines it.

**InpaintTab.paint_swatch**
The chip shows the overlay colour; the Color pill keeps its resting colours.

**InpaintTab.choose_color**
Qt's `QColorDialog` seeded with the current colour; a valid pick sets the canvas colour, rebuilds the overlay, and repaints the chip. Cancelling the dialog changes nothing.
## tab_prompt_helper
File: `src/qtui/tab_prompt_helper.py`

**module**
Prompt helper: art styles and tag chips that append to the prompt.

**build_chip_rows**
Pack chips into rows whose total width fits CHIP_WIDTH.

**ChipGrid**
One card of chips that wrap into rows fitting the pane.

**ChipGrid.__init__**
The chips live in their own widget so the card can cap them: the title stays put while a capped card scrolls its chips.

**ChipGrid.__init__**
The chips render at 9pt, so the wrap is measured with that font.

**ChipGrid.__init__**
The rows are measured to fit the pane, so only the height overflows.

**ChipGrid.set_selected**
Highlights the chosen art style chip, clears the others.

**PromptHelperTab.build_ui**
The same box as the profile box: editable, so the popup is the compact scrolling list and typing filters it, with the minimum width to show the widest style name plus its arrow.

**PromptHelperTab.build_ui**
Typing a fragment filters the list, and a fragment is not a style name, so the box snaps back to the chosen style when the typed text is not one of them.

**PromptHelperTab.build_ui**
Registered so a check can tell the capped card from the category cards.

**PromptHelperTab.build_ui**
The Generator form's Art Style combo writes the same field, so the helper's combo and chips re-highlight when the style is picked there, as Tk's trace on var_art_style does.

**PromptHelperTab.sync_art_style**
Follows an art_style write from anywhere: combo text and chip highlight.

**PromptHelperTab.apply_art_style**
Toggle the style; a second click on the selected chip clears it.
## tab_settings
File: `src/qtui/tab_settings.py`

**module**
A dedicated seventh tab for the two appearance settings, opened by the gear in the Profiles header. No menu, no duplicate controls: the GUI Scale combo and the theme combo are the only places those values change.

**SettingsTab.__init__**
A 14pt "Settings" panel title, a caption, and an expanded "Appearance" section with two rows: GUI Scale, a combo built from `SCALE_CHOICES` with the factor as item data, selected from `scale_label(saved_scale())` and with a tooltip saying the size applies at the next launch; Theme, a combo listing `THEMES` in order and selected from `saved_theme()`. A closing hint repeats the timing: size at next launch, theme immediately.

**SettingsTab.save_scale**
Writes the factor from the combo's item data into settings.json as `ui_scale`, the value `sd-gui.py` reads before Qt is built.

**SettingsTab.save_theme**
Writes the chosen theme name into settings.json and calls `MainWindow.apply_theme` so the accent changes on the running app without a restart.

## theme
File: `src/qtui/theme.py`

**module**
The dark theme is a design system in one Qt style sheet on the QApplication, plus every size the app draws with as a named constant. Surfaces are layered instead of flat: page `#0a0e17` — the form pane sits on it rather than on a distinct tone — cards `#151d2c`, fields `#1e2838`, border `#2a3850`; `#0e1420` survives only on the unselected tab chips. Text is `#eef2f9` with secondary `#94a3b8`. Violet `#a78bfa` is the single accent for selection, focus, the active tab, buttons and the slider fill, with a dark tint `#2f2947` behind the status chip; mint `#2dd4bf` is reserved for terminal and command text; red `#f43f5e` marks the danger button. Inter/Segoe UI is the UI stack and JetBrains Mono/Fira Code the command stack, with Qt falling back when neither is installed. No per-OS styling branch exists: one sheet styles every widget identically on Linux, Windows and macOS.

**module**
Widget-level style strings are now only the two that carry process output: `TERMINAL_STYLE` (teal on near-black, rounded) and `toast_style(name)` (padded rounded pill whose text colour follows the theme). The Output panel's location, command, status and preview used to be inline styles; each now carries an object name (`#locationCard`, `#commandBox`, `#statusChip`, `#previewCard`) styled by the one application sheet, so a theme change reaches them all. A style sheet set on a widget overrides the application sheet, which is why the terminal and toast keep their own values; `MainWindow.apply_theme` rebuilds both the sheet and the toast pill on every theme change.

### style sheet

**THEMES**
Violet, Teal and Amber, each mapping to a pair of accent and tinted chip background. Cards, spacing, typography and the danger/terminal colours stay the same, so switching themes is only a sheet rebuild, not a layout change. `DEFAULT_THEME` is Violet, and the Settings tab lists the three names in this order.

**style_sheet / STYLE**
`style_sheet(name)` builds the application sheet with that theme's accent and tint; `STYLE` is the default Violet build and is what the checks inspect. The design-system selectors are the structural part: `QWidget#sidebar` names the form pane on the page background, `QLabel#panelTitle` is 14pt semibold, `QLabel#caption` is a 9pt secondary label, and `QFrame#card`, `#profileCard`, `#locationCard`, `#commandCard` and `#previewCard` are rounded panels with a 1px border; `#statusChip` is a pill with a tinted background, `#pathLink` is the accent link, `#previewCard` is the framed image, and `#commandBox` is mono teal on near-black. The base rules: `QWidget` sets the UI font stack and violet text selection; `QGroupBox` is a card with `CARD_RADIUS` 12, a 26px title margin and 11pt accent title; fields have `CORNER_RADIUS` 8 with a 2px accent focus border; buttons have 6x12 padding, radius 8, accent hover and focus; popup rows use the accent for selection; scrollbars are 10px bars with a tinted handle; sliders get a 6px groove and an accent sub-page; tabs are rounded at the top with an accent underline on the selected one and a rounded pane below; tables have rounded corners, accent headers and a tinted hover row; the splitter handle is the border colour, accent on hover. Everything is a plain stylesheet state — no gradients, timers or per-frame painting — so the redesign costs nothing at render time.

**apply**
Installs a named sheet on a `QApplication` with `setStyleSheet`, at startup and again whenever the theme changes, and records the name as the running theme.

**current_accent**
The accent of the running theme, read at paint time by every widget that draws its own hover colour — the tab bar's tint and the combo's drop-down arrow. Reading it live is what keeps code-painted hovers in sync with a theme switch; a frozen constant would stay violet under Teal.

**lighten**
Blends a hex colour toward white by a fraction, used for the primary pill's hover fill: a filled accent button whose hover fill equalled its resting fill showed no hover at all, so the hover lifts the accent 20% toward white instead.

**saved_theme**
Reads the `theme` key from settings.json, falling back to Violet when it is missing or not one of `THEMES`, so a corrupt settings file cannot stop startup.

### GUI Scale

**SCALE_CHOICES**
The factors the Settings tab's GUI Scale combo offers, in quarter steps up to the largest size: 0.5x, 0.75x, 1x, 1.25x, 1.5x, 1.75x, 2x, each stored as (factor, label) so the combo carries the factor as item data and the label as text. 3x was dropped: at that factor the window is larger than the screen and the layout numbers grow past their intended sizes. `DEFAULT_SCALE` is 1.0, and the checks assert the list is exactly these seven steps.

**scale_label**
Turns a factor into the label Qt shows, using `%g` so 1.0 reads "1x" and 0.5 reads "0.5x" rather than "1.0x". The same function is used both directions: the Settings tab labels its entries with `scale_label(factor)` and selects the saved one with `scale_label(saved_scale())`, and the checks assert the labels carry the factors.

**saved_scale**
Reads the saved factor from settings.json under `ui_scale`, falling back to 1.0 when the key is missing or the stored value is not a number, so a corrupt settings file cannot stop the app from starting. `sd-gui.py` is the only place that acts on it: the entry writes `QT_SCALE_FACTOR` in the environment before Qt exists, because Qt reads the factor only once, when `QApplication` is built. The package never reads the environment (a check bans `os.environ` inside `src/qtui`), so the app never branches on the display server and the scaling is the framework's job, not the app's: pixels, points, popups and canvas all scale by the same factor, so 2x is exactly twice 1x. Because Qt reads the factor at startup, picking a new size in the Settings tab saves it and applies it at the next launch, which is what the combo's tooltip and the tab's hint say. The "Reload App" pill beside the gear restarts the process, so a saved size can be applied without closing the app by hand. Font sizes are in points, so the factor scales type with everything else.

### layout sizes

**module**
Every number the app draws with is one named constant, so a size change is a single edit that reaches the form, the gallery, the canvas and the run controls together. The tabs, widgets and the main window import these and never write a layout literal; the only literal left is the `setContentsMargins(0, 0, 0, 0)` used inside a row, which means "no margin here".

**module**
The window opens at `WINDOW_WIDTH` 1280 by `WINDOW_HEIGHT` 820, the Tk app's starting geometry.

**module**
Margins and gaps: `PANEL_MARGIN` 12 is the margin around a panel's content; `INNER_MARGIN` 8 is the margin inside a section, a card, a form, a scroll area and a path row; `ROW_SPACING` 8 is the gap between a label and its field and between widgets in a row; `TIGHT_SPACING` 4 is the gap between a text box and its grip strip and inside a LoRA group; `SPLIT_HANDLE` 10 is the splitter handle between the form and the notebook; `PANE_WIDTH` 640 is each half's starting width. `BORDER_WIDTH` 1 and `CORNER_RADIUS` 8 are the field and button stroke and corner, `CARD_RADIUS` 12 rounds group boxes and the Output cards, `CHIP_RADIUS` 16 rounds the status chip, `ARROW_SIZE` 4 the combo arrow, and `HATCH_STEPS` (4, 8, 12) the three lines drawn in the corner of a grip strip.

**module**
Animation lengths are named too: `HOVER_MS` 120 is the eased hover on buttons and tab bars, and `TOAST_FADE_MS` 120 is the one-shot opacity fade of a toast. Both are short enough to read as a state change rather than motion, and neither drives a layout pass.

**module**
Form columns and boxes: `LABEL_WIDTH` 154 is the label column, sized so the longest label fits it; `LABEL2_WIDTH` 78 is the label in front of a paired row's second box; `FIELD_WIDTH` 80 is the width of the box columns in a paired row; `MIN_FIELD_WIDTH` 48 is the smallest a value box gets before it grows with its text; `MIN_COMBO_WIDTH` 90 is the smallest picklist; `MIN_PATH_WIDTH` 120 is the smallest path box (it fills the rest of its row); `SMALL_BOX_WIDTH` 60 is a short number box such as LoRA strength, brush size, batch count; `SLIDER_WIDTH` 120 is every drag slider next to its value box; `ICON_WIDTH` 26 is a small square button like "+" or the tab menu button; `PILL_WIDTH` 40 is the ">" of a path row, which needs a wider box than an icon button once the row spacing grew; `DROP_WIDTH` 22 is the drop-down strip at the right edge of every combo, so a box is never sized narrower than its text plus its arrow; `GRIP_HEIGHT` 14 is the strip a resize grip is drawn on.

**module**
Panels, previews and cards: `COMMAND_HEIGHT` 110 is the command preview box; `NOTEBOOK_MIN_WIDTH` 470 is the tab bar width that shows all six tabs at once; `FORM_MIN_WIDTH` 432 is the form column's minimum, widest row plus scroll bar; `OUTPUT_PREVIEW_MAX` 520 caps the Output tab's preview; `CANVAS_MAX` 480 is the inpaint canvas frame; `REF_THUMB` 48 is a reference row's preview cell; `GALLERY_THUMB` 220 by `THUMB_HEIGHT` 200 is a gallery card's thumbnail, inside `CARD_WIDTH` 240 by `CARD_HEIGHT` 260 with `CARD_SPACING` 10 between cards; `ART_SCROLL_HEIGHT` 96 caps the Art Styles card at three rows of chips (28 px each with 6 px spacing), so the rest scrolls; `CHIP_WIDTH` 420 is a Prompt Helper chip button's width, `CHIP_PADDING` 34 the padding the chip adds around its text; `HELP_BUTTON_WIDTH` 30 is the History tab's help button.

**module**
The reference preview window: `PREVIEW_SIZE` 400 is the picture it opens at, `PREVIEW_PADDING` 10 the padding around it, `CAPTION_ROOM` 56 the caption line under that picture; `MASK_NAME_WIDTH` 140 is the mask file name box.

**module**
Fonts, in points so the GUI Scale factor scales them: `CHIP_FONT_SIZE` 9 is the Prompt Helper chip label, `TITLE_FONT_SIZE` 12 the panel titles.

**module**
Inpaint canvas: `CANVAS_MAX` 480 is the canvas frame (the canvas and the compare view are both fixed at it); `SWATCH_WIDTH` 28 by `SWATCH_HEIGHT` 24 is the colour chip. The canvas's own interaction steps (`ZOOM_STEP` 1.25, `MIN_ZOOM` 0.1, `MAX_ZOOM` 8.0, `PAN_STEP` 40) are class constants in `MaskCanvas`, because they belong to the view and not to the theme.
## widgets
File: `src/qtui/widgets.py`

**module**
The reusable pieces every tab is built from: collapsible section boxes, state-bound fields, the animated pill button, the animated tab bar, the combo with a painted arrow, the resizable text box with its grip strip, and the native file dialog used by every path field. Nothing here knows about the app's tabs, and nothing here touches the environment, so the package stays portable across display servers.

**module**
`FILL_POLICY` is `QSizePolicy(Ignored, Fixed)`: horizontally the widget may shrink below its size hint and grow into the row's leftover width, vertically it keeps its height. Every path box and every filling column box uses it, which reproduces Tk's sticky column fill: the value box takes the rest of the row and the fixed-width neighbours keep their own. The file filter strings (`IMAGE_FILTER`, `MODEL_FILTER`, `LORA_FILTER`, `UPSCALE_FILTER`, `AUDIO_FILTER`) are the patterns Qt's native dialog shows.

**mix**
Linear blend of two colours, alpha included, with `fraction` in 0..1. This is the arithmetic behind every hover animation: the widget keeps one eased 0..1 value, and the resting and hovering colours are the endpoints.

**fit_text**
Sizes a line edit to the text it holds: the greater of the minimum width and the text's pixel advance plus 16 for the frame and padding. A box marked with the `column` property is skipped: a paired column box keeps its fixed width no matter what it holds. `fixed=True` sets the fixed width; `fixed=False` sets a minimum, so the box can grow with its row. Measuring uses `QFontMetrics.horizontalAdvance`, so the width tracks the real font, which is why a scale factor and a font change both resize boxes correctly.

**fill_path**
Turns a line edit into a path field: `FILL_POLICY` plus `MIN_PATH_WIDTH`, so the box fills the rest of its row and never drops below the shortest readable path.

**pair_field**
Gives a box the fixed width of a paired row's column (`FIELD_WIDTH`) and marks it with the `column` property, which is what `fit_text` and the paired-box checks read.

**fill_column**
Puts a box in a column slot that fills: `FILL_POLICY`, minimum `FIELD_WIDTH`, maximum `16777215`. The maximum matters — Qt's size policy is capped by the widget's own maximum width, and a fixed-width neighbour takes the row's spare width, so a filling column box has to ask for unlimited width to actually fill. The `column` property marks it as a paired-row box.

**set_path_text**
Writes into a path box whatever it is: `setCurrentText` for an editable combo, `setText` for a line edit. A path row's inner widget is a combo when it has a scanned list, a line edit when it does not, so every write goes through this one function.

**path_inner**
Finds the text widget of a path row: the line edit itself, the combo itself, or the combo's internal line edit (a path row with a scanned list is a container widget holding a combo plus the ">" pill). `Form.sync`, the preview thumbnails, the inpaint tab, and the suite all read a path row through this, so there is one definition of "the box in a path row".

**add_word_deletion**
Gives a text box the word-delete keys the Tk app binds: Ctrl+Delete deletes the word in front of the cursor, Ctrl+BackSpace the word behind it. Qt's multi-line boxes already have Ctrl+A/C/V/X, so these two are the only missing keys. Each is a `QShortcut` (in `QtGui`) with context `Qt.WidgetWithChildrenShortcut`, so it fires only while that box has focus, and it moves the cursor by one word with `KeepAnchor` and removes the selection. The suite presses the keys on a box with a known sentence and checks that the right word disappears.

**HoverEasing**
The eased 0..1 hover value shared by every animated widget: one animation setup, one pointer cursor, one `_move`, and the `get_t` that `QPropertyAnimation` writes through the `t` property. `_init_hover` sets the value to 0, sets the pointing-hand cursor, and builds a `HOVER_MS` 120 `InOutQuad` animation on `t` — down from the 140ms Tk used, so the ease reads as a quick state change. `_move(target)` restarts from the current value, so a hover that is interrupted mid-fade continues from where it is instead of jumping. Each widget's own `set_t` decides what the value paints: a button blends its colours, the tab bar tints the hovered tab with `current_accent()` — painting, never a stylesheet rewrite, so the hover cannot flicker and always follows the running theme.

**HoverEasing.get_t**
The read side of the animation property.

**HoverButton**
The app's pill button with an animated hover: six colours (resting and hovering background, border, text), the two accent defaults resolved from `current_accent()` at construction so a pill built after a theme switch still hovers in that theme, `WA_Hover` so enter and leave fire, the shared easing mixin, and a `paintEvent` that draws the pill. `set_colors` recolours it, which is how `MainWindow.apply_theme` moves every pill onto the running accent.

**HoverButton.paintEvent**
Draws the pill: the rect inset by 1px so the border is not clipped, antialiasing on, a rounded rect of `CORNER_RADIUS` with a `BORDER_WIDTH` pen, the text centred. When the button is enabled the three colours are the blended values at the current hover value; when disabled it paints the resting border and background with secondary text, so the disabled look comes from the paint and not from the style sheet, and the animation stays stopped.

**AnimatedTabBar**
A `QTabBar` whose hovered tab eases into an accent tint. `set_t` stores the value and repaints; `paintEvent` overlays the hovered tab's rect with the running accent at 28% alpha scaled by the value — no stylesheet is touched per frame, which is what made the old hover rule flicker, and reading `current_accent()` at paint time is what keeps the tint on the theme. `mouseMoveEvent` asks `tabAt` for the tab under the pointer: a tab index sets the value to 1, the gaps between tabs (index -1) set it to 0, so hovering a gap fades out. `leaveEvent` fades out.

**Combo**
A combo box with a visible drop-down arrow and live type-to-filter popups, and a pointing-hand cursor. All the app's picklists are built like the Profiles box: editable, with the standard scrolling list as the popup, `FILL_POLICY`, a minimum width of the widest item plus the arrow, and a snap-back on `editingFinished` when the typed text is not one of the items. No popup machinery is added: the framework's list is the popup.

**Combo.setEditable**
When a combo becomes editable, a `QCompleter` is installed on its line edit over the combo's own model, with `MatchContains`, case-insensitive, `PopupCompletion`. That is what makes typing a fragment filter the list, which is the behaviour every picklist in the app needs: the model is shared, so the popup reflects the list as it is now. The line edit exists only after `setEditable(True)`, so this override is the hook.

**Combo.paintEvent**
After the normal paint, draws the arrow as a triangle centred at `rect.right() - DROP_WIDTH / 2`, `ARROW_SIZE` half-width, the running accent (`current_accent()`) when the mouse is over the combo, primary text otherwise. Qt's style sheet sizes the drop-down strip but the arrow inside it is platform-dependent, so the widget paints its own arrow and the strip is styled by the sheet.

**native_file**
Qt's own file dialog: `QFileDialog.getOpenFileName` with the filter string. No GTK, no zenity, no `DISPLAY`-based helper, so the picker works on every platform Qt supports. The suite asserts the package calls `QFileDialog.getOpenFileName` and bans `zenity`, `gi.repository`, `tkinter`, `DISPLAY` and `WAYLAND` in the package and the entry.

**native_directory**
The same for a folder: `QFileDialog.getExistingDirectory`, used by every "… Directory" row and by the video frame picker.

**GripStrip**
The strip under a text box, the whole width, so the grip never has to be aimed at: `GRIP_HEIGHT` tall, `SizeVerCursor`, and three hatch marks in the bottom-right corner drawn with `HATCH_STEPS`, the same marks Tk's resize grip shows. Press, drag, release and double-click are handed to callbacks; the double-click (a `QEvent.MouseButtonDblClick`, which Qt sends as a press event) is the reset.

**ResizableText**
A text box with a drag-to-resize grip, the same behaviour as the Tk app's prompt box: press the strip under the box, drag vertically to change the height in text lines, double-click the strip to go back to the default height. `on_height(lines, committed)` fires on every change, with `committed=True` when a drag is released, so the chosen height can be persisted. The box and the strip sit in a vertical layout with zero margins and `TIGHT_SPACING` between them.

**ResizableText.line_height**
Pixels per text line, measured from the box's own font, so the drag is counted in text lines and the height is correct at any scale factor.

**ResizableText.extra_height**
The frame and document margins the box adds around its text lines: `frameWidth() * 2` plus `documentMargin() * 2`. The fixed height is lines x line height plus this, so the box's text area is exactly the number of lines asked for.

**ResizableText.apply_lines**
Sets the box's fixed height for a line count, clamped to `MIN_LINES` 1 and `MAX_LINES` 16, and returns the clamped count.

**ResizableText.set_lines**
Applies a line count and reports it, only when the height changed.

**ResizableText._release**
Ends a drag: the drag anchor is cleared and the height is reported with `committed=True`, which is the hook the prompt boxes use to write `prompt_lines` and `neg_prompt_lines` into settings.json. The drag measures global y, so the delta is `round((y - start_y) / line_height)` — a drag of one line height adds one line. The suite presses the strip and drags by a whole number of line heights, and checks the box's line count and the persisted setting.

**Section**
A checkable group box whose body is shown only when expanded: the body is a widget with its own layout at `INNER_MARGIN` margins and spacing, the outer layout keeps tight margins (`INNER_MARGIN`, bottom `ROW_SPACING`) because every pixel here counts against the form column's width, the body starts hidden, and `toggled` is wired straight to `body.setVisible`. `row()` builds a label (`LABEL_WIDTH`) plus the widget plus an optional extra plus a stretch.

**Form**
Binds widgets to `AppState` attributes and refreshes them on a profile load. `bindings` is the list of (widget, attribute, kind) with kind one of `text`, `combo`, `check`, `path`; `path_combos` is the list of scanned-list dropdowns so a rescan can re-seed them. The form's write-through is one direction: widget change writes the state field, notifies watchers, and refreshes the command preview.

**Form.changed_now**
Notifies watchers of the field, then refreshes the command preview, so a single edit updates the preview once.

**Form.line**
A line edit seeded from the state attribute. A filling box becomes a path field; a value box records its minimum width as the `min_width` property (used by `fit_text` and the paired-box checks) and refits itself on every keystroke. The box writes through to state and the command preview. `bind=False` returns the widget unbound, which is how the inner box of a path row is built: the row container is bound once, as a `path`.

**Form.combo**
A picklist: editable, `FILL_POLICY`, minimum width of the greatest of the width argument, `MIN_COMBO_WIDTH`, and the widest item plus `DROP_WIDTH` measured with the combo's own font, so the box always shows the whole value plus its arrow. The value is seeded from state, every change writes through, and `editingFinished` snaps back to the state value when the typed text is not in the list — typing is filtering, not a value.

**Form.path**
A path box plus the ">" pill that opens the OS's native picker. The inner box is an editable combo seeded from a `values` callable when one is given (the scanned model, LoRA and reference lists), a plain line edit otherwise; the pill is `PILL_WIDTH` wide and its tooltip names what it opens, because the glyph alone does not. The pick is written as the workspace-relative path, so the box shows what the command builder will emit. Rows with a scanned list are registered in `path_combos` so a rescan can re-seed the dropdown without touching the text.

**Form.refresh_paths**
Re-seeds every scanned-list dropdown after a workspace rescan, keeping the text the user has in the box: clear, refill, restore, all under a `QSignalBlocker`, so re-seeding does not fire the write-through and does not refresh the command for a rescan. This is the same trick Tk's `refresh_lora_combos` used.

**Form.sync**
Refreshes every widget from state after a profile or history load, under a per-widget `QSignalBlocker` so a load does not write back into state. Path rows go through `path_inner` and `set_path_text`; checkboxes read the truthiness, combos the text, line edits the text and then refit to their recorded minimum width, so a loaded profile resizes the boxes to their loaded values.
