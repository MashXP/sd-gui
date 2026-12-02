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
The handle width is taken out of the requested sizes, so the left pane lands a few pixels under 500.

### hover animation

**module**
A tight processEvents loop advances a QPropertyAnimation only a few milliseconds of its own clock, so the easing is checked by setting the animation's time directly. In the running window the event loop drives it.

### GUI Scale

**module**
The scale is a dropdown of factors. Picking one saves the factor in settings.json as ui_scale; sd-gui.py puts that factor in QT_SCALE_FACTOR before Qt is built, so Qt scales the whole app by itself. Qt reads the factor only at startup, so the size lands at the next launch and the app itself never touches the environment. The checks assert the seven labels match the factors, the steps run by quarters from 0.5x to 2x with 3x absent, a pick persists, saved_scale() reads it back, and a second window opens on the saved size.

### portability

**module**
The Qt package never reads the environment, so it never branches on the display server. The entry is the one place that writes QT_SCALE_FACTOR for the GUI Scale.

### quit confirmation

**module**
Last, because closing the window stops the event loop the other checks run on.

### report

**module**
Qt's QProcess notifier thread keeps the interpreter alive after the checks are done, so a plain script end leaves a spinning process on the machine. Exit hard.

