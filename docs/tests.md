# SD-GUI test suite

How the headless suite works and what each section measures, one paragraph per line. The code carries a crumb naming the section.

## test_qt
File: `tests/test_qt.py`

**module**
Headless checks for the PySide6 rewrite.
Run with QT_QPA_PLATFORM=offscreen; nothing pops up on screen. The suite works in a throwaway workspace so it never touches the real profiles, output folder or history database.

**module**
A stand-in for sd-cli: prints a seed line and exits, so the run lifecycle can be exercised without a real binary.

**module**
Headless runs must not block on a modal confirm dialog.

**command_of**
The command as plain space-joined tokens, so substring checks read clearly.

### prompt box resize

**drag_grip**
Press the grip strip under a box and drag it by a whole number of text lines, the way a resize drag reaches the widget.

**module**
The drag is measured in screen coordinates, so the window has to be mapped before the grip drag can be read.

### word deletion in the prompt boxes

**press_key**
Sends Ctrl+key to a box with the focus, the way a key press reaches the widget.

### history

**seed_history**
The two rows every history check reads: cleared database, oldest first, newest row last so it lands in table row 0, and the table refreshed.

### inpaint canvas

**module**
The tool rows have to fit the pane: a row that needs more width than the pane has squeezes the pills until their labels clip.

**view_pos**
The point of the canvas frame that maps to a pixel of the full-resolution image.

**paint**
Press, drag and release through real mouse events, the way the app paints.

**wheel**
One wheel notch at a canvas point, the way the wheel reaches the view.

### gallery

**card_rows**
Which grid rows the cards are in, so a re-wrap is visible.

**clipped_cards**
Cards whose right edge is past the right edge of the tab pane.

### reference section controls

**module**
Only image and video rows have a preview cell; audio rows do not, as in Tk.

### custom size keeps a typed size

**module**
Custom + megapixel step scales the size, so the +/- buttons always do something.

### paired boxes

**module**
Every picklist is built like the profile box: an editable box, so a click chooses from the compact scrolling list and typing a fragment filters it, and the box is wide enough to show the chosen value.

### seconds / frames / fps linkage

**module**
Picking an aspect ratio recomputes the width and height boxes from the megapixel budget; "Custom" leaves a manually typed size alone.

### reference browse

**module**
The window is shown here so a hidden group really is hidden: in img_gen the video and audio reference groups are off, so their buttons must not answer clicks.

**module**
Put the reference rows back to one empty row each for the checks below.

**module**
Every pair: each box has the width of its column, so every box on the form is the same size, and each label sits right in front of its box: the gap between a label's right edge and its box is the row's spacing.

**module**
Expand every section, so each row is laid out and measured for real.

**module**
A box with a fixed width is a paired column box: exactly the column width. A box filling its row (picklist, long text value, path) is at least the column width.

**module**
The label directly in front of the box is the one it belongs to.

**module**
The box is the popup's width, so hugging its minimum (the widest entry plus the arrow) is what keeps a long picklist such as Art Style from opening a wide block.

**module**
Combo popups are the standard Qt dropdown, the same as the profile box: the combo's own list view, nothing pinned to a custom size, and the popup shows at most maxVisibleItems rows, so a long list scrolls with a scrollbar.

**module**
Picking a Generation Mode shows only the sections whose flags that mode reads.

**module**
A column box grows with the row, so typing a long value must not widen the column and shift the pair next to it.

### art styles and chips

**module**
The style list is long (77 styles), so the card is capped and scrolls: the tag categories below it stay on screen.

**module**
Scrolling the card brings the last style into view without moving the page.

### profiles

**module**
The profile box is editable so typing a fragment narrows the list to the profiles containing it. A fragment is not a profile, so typing one must not load anything.

### history keyboard and tab jump

**module**
selectRow adds to the selection in ExtendedSelection mode, so clearing first makes it clear which row the key is meant to delete.

### binary mode visibility

**module**
Picking the binary in the box is what switches the rows, as in the Tk app.

### combo type filtering

**module**
The model row is a path container, so the combo inside it is the one to check.

### lora picker

**module**
Loading a profile and adding a LoRA row write the state directly, not through a form field, so the command preview is refreshed by hand to match.

### run lifecycle

**module**
The run's configured name is not on disk, so the newest output file is previewed, the same fallback the Tk app uses.

### window resize

**module**
The handle width is `SPLIT_HANDLE` 10 and is taken out of the requested sizes, so the left pane lands a few pixels under 500. The check reads the constant rather than a literal.

### hover animation

**module**
A tight processEvents loop advances a QPropertyAnimation only a few milliseconds of its own clock, so the easing is checked by setting the animation's time directly. In the running window the event loop drives it. The blend endpoints come from `BG_INPUT` and `ACCENT` in the theme, not from colour literals, so a palette change does not break the checks, and the duration is read from `HOVER_MS` (120ms). The tab bar's hover is paint, not stylesheet: the checks assert `bar.styleSheet()` stays empty while the value eases, so a per-frame re-polish (the flicker) cannot come back.

### theme polish

**module**
The redesign is checked at the source of truth: the palette holds violet `#a78bfa` and mint `#2dd4bf` with teal terminal text, cards are rounder than fields (`CARD_RADIUS` 12, `CORNER_RADIUS` 8), the style sheet carries focus rings, the selected tab's accent underline, selection colours for fields and popup rows, a tinted hover row and tinted scrollbar handles, and the hover animation uses the named 120ms duration. These are string and constant checks; no screenshot or visual assertion is involved.
The universal `QWidget` rule keeps `background: transparent` so bare containers never repaint `#0a0e17` inside a card; the window background lives on `QWidget#rootShell` (the `MainWindow` object name), and `QDialog`, `QMessageBox`, `QMenu` and `QToolTip` carry their own `BG_MAIN` rules so popups stay dark. Checks assert the transparent rule, the root-shell rule plus the object name, and the three popup rules.
The section boxes are checked for equal insets: the first row's top minus `TITLE_ROOM` equals the gap below the last row, so no extra band sits above the first row. The form pane is checked to sit on the page background (`QWidget#sidebar` carries `BG_MAIN`).

### design system

**module**
The structural part of the overhaul is checked by object names rather than pixels: the form pane is `#sidebar`, the profile row is a `#profileCard`, and the Output tab has `#locationCard`, `#commandCard` and `#previewCard`. The status is a `#statusChip` with no inline colour left on it, so its look comes from the one sheet; the command box has a mono role in that sheet and the UI font stack is installed on the application. The action row is a hierarchy: Start is the primary accent pill with dark text, Stop is an outlined danger pill, Copy Command is secondary. The spacing constants are checked as the trio 12/8/8. A separate geometry check still asserts the command sits above the preview and the status chip above it, using mapped coordinates because the command now lives inside its card.

### toast

**module**
A toast is one reused QLabel, so the checks read its text and visibility rather than counting widgets. The new fade is checked by the presence of a `QGraphicsOpacityEffect` and by the animation duration matching `TOAST_FADE_MS`; the opacity itself is not sampled headlessly, since the value is driven by the event loop.

### GUI settings

**module**
The gear in the Profiles header jumps to a seventh tab, Settings, where the scale and theme combos live; the Output tab has no scale combo and the old menu is gone. Picking a scale saves it in settings.json as ui_scale; sd-gui.py puts that factor in QT_SCALE_FACTOR before Qt is built, so Qt scales the whole app by itself. Qt reads the factor only at startup, so the size lands at the next launch or after a Reload App, and the app itself never touches the environment. Picking a theme saves it as `theme` and restyles the running app immediately. The checks assert the gear opens the tab, the seven quarter steps from 0.5x to 2x with 3x absent, the saved size selected and persisted in a new window, the three theme names in order, a Teal pick reaching both the application sheet and the primary pill, a new window opening with the saved theme, and a switch back to Violet. Theme sync for code-painted hovers is checked too: after the Teal pick, `current_accent()` reads teal, the toast pill's style carries teal, and the tab bar grab — with the hover value set — contains a teal-tinted pixel.

### Reload App

**module**
The button replaces the old model-only Reload in the Profiles header. Restarting the real process would kill the suite, so the checks patch `os.execv` with a recorder, call `reload_app` with `close` stubbed out, and assert the executable is the running Python and the argument is the repository's `sd-gui.py`. The running-process confirmation is the same question dialog the suite already stubs.

### portability

**module**
The Qt package never reads the environment, so it never branches on the display server. The entry is the one place that writes QT_SCALE_FACTOR for the GUI Scale.

### quit confirmation

**module**
Last, because closing the window stops the event loop the other checks run on.

### report

**module**
Qt's QProcess notifier thread keeps the interpreter alive after the checks are done, so a plain script end leaves a spinning process on the machine. Exit hard.

