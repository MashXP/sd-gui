"""Headless checks for the PySide6 rewrite."""

import glob
import json
import os
import sys
import tempfile
import time

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
sys.path.insert(0, SRC)

TMP = tempfile.mkdtemp(prefix="sdgui-qt-test-")
os.makedirs(os.path.join(TMP, "output"), exist_ok=True)
os.makedirs(os.path.join(TMP, "profiles"), exist_ok=True)
os.makedirs(os.path.join(TMP, "models"), exist_ok=True)
os.makedirs(os.path.join(TMP, "lora"), exist_ok=True)

# Full prose: docs/tests.md#test_qt
FAKE_CLI = os.path.join(TMP, "fake_cli.sh")
with open(FAKE_CLI, "w") as fh:
    fh.write("#!/bin/sh\necho 'using seed 12345'\nexit 0\n")
os.chmod(FAKE_CLI, 0o755)

import qtui.state as state_module
state_module.WORKSPACE_DIR = TMP
state_module.PROFILES_DIR = os.path.join(TMP, "profiles")
state_module.OUTPUT_DIR = os.path.join(TMP, "output")
state_module.DB_PATH = os.path.join(TMP, "data.db")
state_module.CLI_PATH = FAKE_CLI
state_module.SERVER_PATH = FAKE_CLI

import settings_store
settings_store.SETTINGS_PATH = os.path.join(TMP, "settings.json")

from PySide6.QtWidgets import QApplication, QMessageBox

# Headless runs must not block on a modal confirm dialog.
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: None)

from qtui.command import build_command
from qtui.main_window import MainWindow
from qtui.theme import apply

app = QApplication([])
apply(app)

results = []

def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    sys.stderr.write(f"{'ok ' if ok else 'FAIL'} {name} {detail}\n")

def command_of(window):
    """The command as plain space-joined tokens, so substring checks read clearly."""
    return " ".join(build_command(window.state))

def preview_of(window):
    return window.output_panel.command.toPlainText()

window = MainWindow()

# ---------- shell ----------

check("window title", window.windowTitle() == "SD-CLI Desktop Manager", window.windowTitle())
check("seven notebook tabs, Settings last", window.notebook.count() == 7,
      str([window.notebook.tabText(i) for i in range(window.notebook.count())]))
check("sections built", len(window.generator_tab.sections) >= 12,
      str(sorted(window.generator_tab.sections)))
check("model scan", len(window.state.scanned_models) == 0, str(window.state.scanned_models))

# ---------- one empty row is ready to type into ----------

check("one empty LoRA row from the start",
      len(window.state.lora_rows) == 1 and window.state.lora_rows[0]["path"] == "",
      str(window.state.lora_rows))
check("one empty reference row per kind",
      all(len(window.state.ref_rows[kind]) == 1 for kind in window.state.ref_rows),
      str(window.state.ref_rows))

from qtui.theme import ICON_WIDTH, PILL_WIDTH
from qtui.widgets import HoverButton

icons = [button for button in window.generator_tab.findChildren(HoverButton)
         if button.text() in ("+", ">", "x")]
check("row buttons are icon-sized and labelled by tooltip",
      all(button.toolTip() and button.maximumWidth()
          == (PILL_WIDTH if button.text() == ">" else ICON_WIDTH) for button in icons),
      str([(button.text(), button.maximumWidth(), button.toolTip()) for button in icons[:4]]))
check("no long Add label", not any(button.text().startswith("+ Add")
                                   for button in window.generator_tab.findChildren(HoverButton)))

# ---------- command preview ----------

import shlex

base = preview_of(window)
check("preview matches builder", base == shlex.join(build_command(window.state)), base[:80])
check("default command", "-M img_gen" in base and "-o output/output_%03d.png" in base, base)
check("fake binary wired", FAKE_CLI in base, base)

window.state.prompt = "a red fox"
window.generator_tab.prompt_edit.setPlainText("a red fox")
check("prompt reaches command", "-p a red fox" in command_of(window), command_of(window))

# ---------- prompt box resize ----------

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from qtui.widgets import DEFAULT_PROMPT_LINES, DEFAULT_NEG_LINES, MAX_LINES, MIN_LINES

def drag_grip(box, lines, start_lines=None):
    """Press the grip strip under a box and drag it by a whole number of text lines, the way a resize drag reaches the widget."""
    line_px = box.line_height()
    start = box.lines if start_lines is None else start_lines
    QTest.mousePress(box.grip, Qt.LeftButton, pos=QPoint(60, 7))
    QTest.mouseMove(box.grip, QPoint(60, 7 + lines * line_px))
    QTest.mouseRelease(box.grip, Qt.LeftButton, pos=QPoint(60, 7 + lines * line_px))
    app.processEvents()

prompt_box = window.generator_tab.prompt_box
neg_box = window.generator_tab.neg_box
# Full prose: docs/tests.md#prompt-box-resize
window.show()
app.processEvents()
check("the prompt box is a text box with a drag grip under it",
      prompt_box.text is window.generator_tab.prompt_edit
      and prompt_box.grip.height() > 0 and prompt_box.grip.width() > 0,
      f"lines={prompt_box.lines} grip={prompt_box.grip.width()}x{prompt_box.grip.height()}")
check("the boxes start at the app's default heights",
      prompt_box.lines == DEFAULT_PROMPT_LINES and neg_box.lines == DEFAULT_NEG_LINES,
      f"prompt={prompt_box.lines} neg={neg_box.lines}")
start = prompt_box.lines
drag_grip(prompt_box, 2)
check("dragging the grip grows the box by whole text lines",
      prompt_box.lines == start + 2
      and prompt_box.text.height() == (start + 2) * prompt_box.line_height()
      + prompt_box.extra_height(),
      f"lines={prompt_box.lines} height={prompt_box.text.height()}")
check("the dragged height is persisted",
      json.load(open(os.path.join(TMP, "settings.json"))).get("prompt_lines") == start + 2,
      str(window.generator_tab._prompt_lines))
drag_grip(prompt_box, -2)
check("dragging up shrinks the box", prompt_box.lines == start, str(prompt_box.lines))
prompt_box.set_lines(MAX_LINES + 10)
check("the box stops at the tallest height", prompt_box.lines == MAX_LINES,
      str(prompt_box.lines))
prompt_box.set_lines(MIN_LINES - 5)
check("the box stops at the shortest height", prompt_box.lines == MIN_LINES,
      str(prompt_box.lines))
prompt_box.set_lines(DEFAULT_PROMPT_LINES)
QTest.mouseDClick(prompt_box.grip, Qt.LeftButton, pos=QPoint(60, 7))
app.processEvents()
check("double-clicking the grip resets to the default height",
      prompt_box.lines == DEFAULT_PROMPT_LINES, str(prompt_box.lines))
drag_grip(neg_box, 3)
check("the negative prompt box resizes the same way", neg_box.lines == DEFAULT_NEG_LINES + 3,
      str(neg_box.lines))
check("the prompt text survives a resize",
      window.generator_tab.prompt_edit.toPlainText() == "a red fox"
      and "-p a red fox" in command_of(window), window.state.prompt)

# ---------- word deletion in the prompt boxes ----------

def put_cursor(edit, position):
    cursor = edit.textCursor()
    cursor.setPosition(position)
    edit.setTextCursor(cursor)

def press_key(edit, key):
    """Sends Ctrl+key to a box with the focus, the way a key press reaches the widget."""
    edit.setFocus(Qt.OtherFocusReason)
    app.processEvents()
    QTest.keyClick(edit, key, Qt.ControlModifier)
    app.processEvents()

window.generator_tab.prompt_edit.setPlainText("a red fox")
put_cursor(window.generator_tab.prompt_edit, 2)
press_key(window.generator_tab.prompt_edit, Qt.Key_Delete)
check("Ctrl+Delete deletes the word in front of the cursor",
      window.generator_tab.prompt_edit.toPlainText() == "a fox",
      window.generator_tab.prompt_edit.toPlainText())
window.generator_tab.neg_edit.setPlainText("blurry, watermark")
put_cursor(window.generator_tab.neg_edit, len("blurry, watermark"))
press_key(window.generator_tab.neg_edit, Qt.Key_Backspace)
check("Ctrl+BackSpace deletes the word behind the cursor",
      window.generator_tab.neg_edit.toPlainText().rstrip() == "blurry,",
      window.generator_tab.neg_edit.toPlainText())

# ---------- LoRA rows ----------

lora_file = os.path.join(TMP, "lora", "my_lora.safetensors")
open(lora_file, "w").write("x")

window.state.lora_enabled = True
window.generator_tab.add_lora_row("lora/my_lora.safetensors", "1.2", True)
lora_cmd = command_of(window)
check("lora tag in prompt", "<lora:my_lora:1.2>" in lora_cmd, lora_cmd)
check("lora model dir", "--lora-model-dir lora" in lora_cmd, lora_cmd)

window.state.lora_rows[-1]["enabled"] = False
window.generator_tab.sync_from_state()
check("disabled lora drops out", "<lora:" not in command_of(window), command_of(window))

# ---------- reference rows ----------

window.state.ref_rows["image"] = ["models/ref.png"]
window.generator_tab.sync_from_state()
check("reference row", "-r models/ref.png" in command_of(window), command_of(window))

# ---------- reference section controls ----------

from PySide6.QtGui import QImage
from qtui import tab_generator as qtg
from qtui.tab_generator import ThumbLabel

def row_thumbs(kind):
    holder = window.generator_tab.ref_containers[kind]
    return sum(len(row.widget().findChildren(ThumbLabel)) for row in
               (holder.itemAt(i) for i in range(holder.count())) if row.widget())

# Only image and video rows have a preview cell; audio rows do not, as in Tk.
check("preview cell only for image and video rows",
      all(row_thumbs(kind) == 1 for kind in ("image", "video"))
      and all(row_thumbs(kind) == 0 for kind in ("audio", "video_audio")),
      {kind: row_thumbs(kind) for kind in ("image", "video", "audio", "video_audio")})

# ---------- megapixel stepping ----------

window.state.aspect_ratio = "1:1 (Square)"
window.state.megapixels = "1.0"
window.generator_tab.on_resolution_change()
first = (window.state.width, window.state.height)
window.generator_tab.step_megapixels(+0.1)
check("megapixel step grows", int(window.state.width) > int(first[0]),
      f"{first} -> {window.state.width}x{window.state.height}")

# ---------- custom size keeps a typed size ----------

import resolution

window.state.aspect_ratio = resolution.CUSTOM
window.state.width, window.state.height = "1280", "720"
window.generator_tab.on_resolution_change()
check("Custom aspect ratio keeps the typed size",
      (window.state.width, window.state.height) == ("1280", "720"),
      f"{window.state.width}x{window.state.height}")

# Custom + megapixel step scales the size, so the +/- buttons always do something.

window.state.width, window.state.height = "1024", "1024"
window.state.megapixels = "1.0"
window.state.res_multiple = "8"
window.generator_tab.step_megapixels(+0.1)
check("Custom step scales the size to the new budget",
      (window.state.megapixels, window.state.width, window.state.height) == ("1.1", "1072", "1072"),
      f"{window.state.megapixels} MP -> {window.state.width}x{window.state.height}")

check("scale keeps the ratio and rounds to the multiple",
      resolution.scale_to_megapixels(832, 1216, 1.0, 8) == (848, 1240),
      str(resolution.scale_to_megapixels(832, 1216, 1.0, 8)))

# ---------- paired boxes ----------

widgets = {attr: widget for widget, attr, kind in window.generator_tab.form.bindings}
pairs = (("width", "height"), ("steps", "cfg"), ("hires_scale", "hires_denoise"))
pair_rows = all(widgets[a].parentWidget() is widgets[b].parentWidget() for a, b in pairs)
check("paired boxes share their row", pair_rows,
      str([(a, widgets[a].parentWidget() is widgets[b].parentWidget()) for a, b in pairs]))

combos = {attr: widget for widget, attr, kind in window.generator_tab.form.bindings
          if kind == "combo"}
# Full prose: docs/tests.md#paired-boxes
PICKLISTS = ("binary", "mode", "backend", "art_style", "aspect_ratio",
             "sampler", "scheduler", "lora_apply_mode", "cache")
picklist_ok = all(combos[a].isEditable()
                  and combos[a].fontMetrics().horizontalAdvance(combos[a].currentText())
                  <= combos[a].width() - 22
                  for a in PICKLISTS)
check("picklists are profile-style boxes showing their value", picklist_ok,
      str([(a, combos[a].isEditable(), combos[a].width(),
            combos[a].fontMetrics().horizontalAdvance(combos[a].currentText())) for a in PICKLISTS]))
combos["width"].setCurrentText("1024")
combos["height"].setCurrentText("1024")
check("readout follows the size boxes", window.generator_tab.readout.text() == "1024x1024 = 1.00 MP",
      window.generator_tab.readout.text())

# ---------- seconds / frames / fps linkage ----------

window.state.fps = "24"
window.state.video_seconds = "5"
window.generator_tab.on_video_seconds_change()
check("seconds fills frames", window.state.video_frames == "120", window.state.video_frames)

window.state.video_frames = "48"
window.generator_tab.on_video_frames_change()
check("frames fills seconds", window.state.video_seconds == "2.0", window.state.video_seconds)

window.state.fps = "12"
window.generator_tab.on_fps_change()
check("fps re-derives frames from seconds", window.state.video_frames == "24",
      f"{window.state.video_seconds}s x {window.state.fps}fps = {window.state.video_frames}")

# Full prose: docs/tests.md#seconds--frames--fps-linkage
combos = {attr: widget for widget, attr, kind in window.generator_tab.form.bindings
          if kind == "combo"}
window.state.megapixels = "1.0"
window.state.res_multiple = "8"
combos["aspect_ratio"].setCurrentText("16:9 (Widescreen)")
expect = tuple(str(v) for v in resolution.resolution_from_megapixels("16:9 (Widescreen)", "1.0", 8))
check("aspect ratio sets width and height",
      (window.state.width, window.state.height) == expect
      and combos["width"].currentText() == window.state.width
      and combos["height"].currentText() == window.state.height,
      (window.state.width, window.state.height, expect))
combos["width"].setCurrentText("1000")
combos["aspect_ratio"].setCurrentText("Custom")
check("Custom aspect ratio keeps a typed size", window.state.width == "1000",
      window.state.width)

# ---------- megapixel slider ----------

from PySide6.QtCore import Qt

tab = window.generator_tab
slider = tab.mp_slider
mp_box = [widget for widget, attr, kind in tab.form.bindings if attr == "megapixels"][0]

combos["aspect_ratio"].setCurrentText("Custom")
window.state.megapixels = "1.0"
tab.form.sync()
slider.setValue(10)
check("the megapixel budget is a draggable slider, like the inpaint Opacity slider",
      slider.orientation() == Qt.Horizontal and slider.minimum() == 1
      and slider.maximum() == 160 and slider.toolTip() == "Drag to change the megapixel budget",
      (slider.orientation(), slider.minimum(), slider.maximum(), slider.toolTip()))

before = (window.state.width, window.state.height)
slider.setValue(20)
scaled = tuple(str(v) for v in resolution.scale_to_megapixels(before[0], before[1], 2.0, 8))
check("dragging the slider writes the budget and scales the size",
      window.state.megapixels == "2.0"
      and (window.state.width, window.state.height) == scaled
      and mp_box.text() == "2.0",
      (window.state.megapixels, window.state.width, window.state.height, mp_box.text(), scaled))

mp_box.setText("3.0")
check("typing megapixels moves the slider", slider.value() == 30, slider.value())

tab.step_megapixels(+0.1)
check("the + button moves the slider too",
      window.state.megapixels == "3.1" and slider.value() == 31,
      (window.state.megapixels, slider.value()))

combos["aspect_ratio"].setCurrentText("16:9 (Widescreen)")
slider.setValue(15)
expect = tuple(str(v) for v in resolution.resolution_from_megapixels("16:9 (Widescreen)", "1.5", 8))
check("the slider drives a preset ratio",
      (window.state.width, window.state.height) == expect,
      (window.state.width, window.state.height, expect))

# ---------- fields hug their labels ----------

from PySide6.QtCore import QPoint
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QComboBox, QLineEdit, QSizePolicy, QWidget
from qtui.theme import FIELD_WIDTH

window.resize(1280, 820)
window.show()
app.processEvents()

hug = all(widget.width() >= FIELD_WIDTH if widget.property("column")
          else widget.width() == max(widget.property("min_width"),
                                     QFontMetrics(widget.font()).horizontalAdvance(widget.text()) + 16)
          for widget, attr, kind in window.generator_tab.form.bindings
          if kind == "text" and widget.property("min_width"))
check("value boxes hug their text, column boxes fill the column", hug)

# ---------- reference browse ----------
# Full prose: docs/tests.md#reference-browse

picked = os.path.join(TMP, "ref_pick.png")
QImage(64, 64, QImage.Format_RGB32).save(picked)
real_file, real_dir = qtg.native_file, qtg.native_directory
qtg.native_file = lambda parent, title, pattern: picked
qtg.native_directory = lambda parent, title: TMP
combos["mode"].setCurrentText("vid_gen")
refs_section = window.generator_tab.sections["Reference Conditioning (Ref2VA)"]
refs_section.setChecked(True)
app.processEvents()
before = {kind: len(window.state.ref_rows[kind]) for kind in window.state.ref_rows}
for kind in ("image", "audio", "video"):
    window.generator_tab.ref_browse[kind].click()
check("browse + adds the picked path as a row in vid_gen",
      window.state.ref_rows["image"][-1] == window.state.relative_path(picked)
      and len(window.state.ref_rows["audio"]) == before["audio"] + 1
      and len(window.state.ref_rows["video"]) == before["video"] + 1,
      {kind: window.state.ref_rows[kind] for kind in ("image", "audio", "video")})
qtg.native_file, qtg.native_directory = real_file, real_dir
before = len(window.state.ref_rows["image"])
window.generator_tab.ref_add["image"].click()
check("add + appends an empty row",
      len(window.state.ref_rows["image"]) == before + 1
      and window.state.ref_rows["image"][-1] == "", window.state.ref_rows["image"])
# Put the reference rows back to one empty row each for the checks below.
window.state.ref_rows = {kind: [""] for kind in window.state.ref_rows}
window.generator_tab.sync_from_state()
tab = window.generator_tab
# Expand every section, so each row is laid out and measured for real.
for section in tab.sections.values():
    section.setChecked(True)
app.processEvents()
boxes = [(attr, widget.mapTo(tab, QPoint(0, 0)).x(), widget.width())
         for widget, attr, kind in window.generator_tab.form.bindings
         if widget.property("column") and widget.isVisible()]
fixed = [(attr, width) for widget, attr, kind in window.generator_tab.form.bindings
         if widget.property("column") and widget.isVisible()
         and widget.sizePolicy().horizontalPolicy() == QSizePolicy.Fixed
         and width != FIELD_WIDTH]
check("paired boxes are the column width", not fixed, fixed)

gaps = []
for widget, attr, kind in window.generator_tab.form.bindings:
    if not widget.isVisible():
        continue
    lay = widget.parentWidget().layout()
    if lay is None:
        continue
    labels = [lay.itemAt(i).widget() for i in range(lay.count())]
    # The label directly in front of the box is the one it belongs to.
    labels = [lay.itemAt(i).widget() for i in range(lay.count())
              if lay.itemAt(i).widget() is not None and lay.itemAt(i).widget().inherits("QLabel")]
    items = [lay.itemAt(i).widget() for i in range(lay.count())]
    if widget not in items:
        continue
    labels = [w for w in items[:items.index(widget)] if w.inherits("QLabel")]
    labels = [labels[-1]] if labels else []
    for label in labels:
        gap = widget.mapTo(tab, QPoint(0, 0)).x() - (label.mapTo(tab, QPoint(0, 0)).x() + label.width())
        if gap > 0:
            gaps.append((attr, label.text(), gap))
check("labels sit right in front of their boxes",
      all(gap <= 8 for _, _, gap in gaps), gaps)

picklists = ["binary", "mode", "backend", "art_style", "sampler", "scheduler",
             "cache", "aspect_ratio", "lora_apply_mode"]
from qtui.theme import DROP_WIDTH

combo_widths = {attr: (widget.width(), widget.minimumWidth())
                for widget, attr, kind in tab.form.bindings if kind == "combo"}
widest = {attr: max(QFontMetrics(w.font()).horizontalAdvance(w.itemText(i))
                    for i in range(w.count()))
          for w, attr, kind in tab.form.bindings if kind == "combo"}
check("picklists show their widest entry",
      all(combo_widths[a][0] >= widest[a] + 20 for a in picklists),
      {a: (combo_widths.get(a), widest[a]) for a in picklists})
check("picklists hug their text",
      all(combo_widths[a][0] == combo_widths[a][1]
          and combo_widths[a][1] >= widest[a] + DROP_WIDTH for a in picklists),
      {a: (combo_widths.get(a), widest[a]) for a in picklists})
combos = {attr: widget for widget, attr, kind in tab.form.bindings if kind == "combo"}
combos["profile"] = tab.profile_combo
combos["helper_art"] = window.prompt_helper_tab.combo_art_style

check("every combo uses the standard dropdown view",
      all(combo.view().inherits("QComboBoxListView") for combo in combos.values()),
      str([(attr, combo.view().metaObject().className())
           for attr, combo in list(combos.items())[:4]]))
check("no combo popup is pinned to a custom size",
      all(combo.view().maximumWidth() == 16777215 and combo.view().maximumHeight() == 16777215
          and combo.view().minimumWidth() == 0 and combo.view().minimumHeight() == 0
          for combo in combos.values()),
      str([(attr, combo.view().maximumWidth(), combo.view().maximumHeight())
           for attr, combo in list(combos.items())[:4]]))
check("a long list scrolls at the default 10 rows, the same as the profile box",
      all(combo.maxVisibleItems() == 10 for combo in combos.values()),
      str([(attr, combo.maxVisibleItems()) for attr, combo in list(combos.items())[:4]]))
check("every popup row is the profile box's row height",
      all(combo.view().sizeHintForRow(0) == tab.profile_combo.view().sizeHintForRow(0)
          for combo in combos.values()),
      str([(attr, combo.view().sizeHintForRow(0))
           for attr, combo in list(combos.items())[:4]]
          + [("profile", tab.profile_combo.view().sizeHintForRow(0))]))

# Picking a Generation Mode shows only the sections whose flags that mode reads.
sections = window.generator_tab.sections
visible = lambda: sorted(t for t, section in sections.items() if section.isVisible())
combos["mode"].setCurrentText("vid_gen")
check("vid_gen shows the video section",
      sections["Video & Flow"].isVisible() and sections["Prompts"].isVisible()
      and not sections["Upscale"].isVisible(), visible())
ref_groups = window.generator_tab.ref_groups
check("vid_gen shows every reference kind",
      all(ref_groups[kind].isVisible() for kind in ref_groups),
      [kind for kind in ref_groups if not ref_groups[kind].isVisible()])
combos["mode"].setCurrentText("upscale")
check("upscale hides the whole reference section",
      all(not ref_groups[kind].isVisible() for kind in ref_groups),
      [kind for kind in ref_groups if ref_groups[kind].isVisible()])
combos["mode"].setCurrentText("upscale")
check("upscale shows Upscale and drops sampling",
      sections["Upscale"].isVisible() and not sections["Sample & Steps"].isVisible()
      and not sections["Video & Flow"].isVisible(), visible())
combos["mode"].setCurrentText("convert")
check("convert keeps the model and flags, hides prompts",
      sections["Base Generation"].isVisible() and not sections["Prompts"].isVisible()
      and not sections["Cache Settings"].isVisible(), visible())
combos["mode"].setCurrentText("img_gen")
check("img_gen is back to the generation sections",
      sections["Prompts"].isVisible() and not sections["Upscale"].isVisible()
      and not sections["Video & Flow"].isVisible(), visible())
check("img_gen keeps the image reference and hides the video and audio ones",
      ref_groups["image"].isVisible()
      and not ref_groups["video"].isVisible()
      and not ref_groups["audio"].isVisible()
      and not ref_groups["video_audio"].isVisible(),
      [kind for kind in ref_groups if ref_groups[kind].isVisible()])

steps = dict((attr, widget) for widget, attr, kind in window.generator_tab.form.bindings)
before = steps["cfg"].width()
steps["cfg"].setText("123456789012345678901234567890")
check("typing a long value does not shift the columns",
      steps["cfg"].width() == before and steps["cfg"].mapTo(tab, QPoint(0, 0)).x()
      == steps["cfg"].mapTo(tab, QPoint(0, 0)).x(),
      f"cfg width {steps['cfg'].width()} x {steps['cfg'].mapTo(tab, QPoint(0, 0)).x()}")
steps["cfg"].setText("7")

window.notebook.setCurrentIndex(0)
app.processEvents()
notebook_page = window.notebook.widget(0)
pos = notebook_page.mapTo(window, notebook_page.rect().topLeft())
page_right = pos.x() + notebook_page.width()
clipped = [widget.__class__.__name__ for widget in notebook_page.findChildren(QWidget)
           if widget.isVisible() and widget.mapTo(window, widget.rect().topLeft()).x()
           + widget.width() > page_right]
check("nothing is clipped in the form pane", not clipped, str(clipped[:6]))

from PySide6.QtWidgets import QComboBox
from qtui.theme import MIN_PATH_WIDTH

path_rows = [(attr, widget, widget if isinstance(widget, (QLineEdit, QComboBox))
              else widget.findChild(QComboBox) or widget.findChild(QLineEdit))
             for widget, attr, kind in window.generator_tab.form.bindings if kind == "path"]
check("path boxes fill their rows",
      all(inner.width() >= MIN_PATH_WIDTH
          and container.sizePolicy().horizontalPolicy() == QSizePolicy.Ignored
          for attr, container, inner in path_rows),
      str([(attr, inner.width()) for attr, container, inner in path_rows[:5]]))

# ---------- art styles and chips ----------

from qtui.theme import ART_SCROLL_HEIGHT

helper = window.prompt_helper_tab
window.notebook.setCurrentIndex(window.notebook.indexOf(helper))
app.processEvents()
first_style = helper.art_grid.tags[0]
helper.apply_art_style(first_style)
check("art style selected", window.state.art_style == first_style, window.state.art_style)
check("style chip highlighted", helper.art_grid.buttons[first_style].text().startswith("✓"))
helper.apply_art_style(first_style)
check("style toggles off", window.state.art_style == "None", window.state.art_style)

# Full prose: docs/tests.md#art-styles-and-chips
art_scroll = helper.art_grid.chip_scroll
check("the art style card is capped to its scroll height",
      art_scroll is not None and art_scroll.height() == ART_SCROLL_HEIGHT,
      str(art_scroll.height() if art_scroll else None))
check("the style chips scroll inside the card",
      art_scroll.verticalScrollBar().maximum() > 0,
      str(art_scroll.verticalScrollBar().maximum()))
check("the first style chip is visible in the capped card",
      0 <= helper.art_grid.buttons[first_style].mapTo(art_scroll.viewport(),
          helper.art_grid.buttons[first_style].rect().topLeft()).y() <= art_scroll.viewport().height(),
      str(helper.art_grid.buttons[first_style].mapTo(art_scroll.viewport(),
          helper.art_grid.buttons[first_style].rect().topLeft()).y()))
check("the last style chip is below the cap and reached by scrolling",
      helper.art_grid.buttons[helper.art_grid.tags[-1]].mapTo(art_scroll.viewport(),
          helper.art_grid.buttons[helper.art_grid.tags[-1]].rect().topLeft()).y() > art_scroll.viewport().height(),
      str(helper.art_grid.buttons[helper.art_grid.tags[-1]].mapTo(art_scroll.viewport(),
          helper.art_grid.buttons[helper.art_grid.tags[-1]].rect().topLeft()).y()))
check("the tag category cards are not capped",
      all(grid.chip_scroll is None for grid in helper.tag_grids),
      str([grid.chip_scroll is not None for grid in helper.tag_grids]))

# Scrolling the card brings the last style into view without moving the page.
art_scroll.verticalScrollBar().setValue(art_scroll.verticalScrollBar().maximum())
app.processEvents()
last = helper.art_grid.buttons[helper.art_grid.tags[-1]]
check("scrolling the style card reaches the last chip",
      0 <= last.mapTo(art_scroll.viewport(), last.rect().topLeft()).y() <= art_scroll.viewport().height(),
      str(last.mapTo(art_scroll.viewport(), last.rect().topLeft()).y()))
check("the chips stay inside the pane while the card scrolls",
      all(button.mapTo(window, button.rect().topLeft()).x() + button.width()
          <= window.notebook.mapTo(window, window.notebook.rect().topLeft()).x()
          + window.notebook.width() for button in helper.art_grid.buttons.values()),
      str(max(button.mapTo(window, button.rect().topLeft()).x() + button.width()
              for button in helper.art_grid.buttons.values())))
art_scroll.verticalScrollBar().setValue(0)
app.processEvents()

window.state.prompt = "a red fox"
window.generator_tab.prompt_edit.setPlainText("a red fox")
helper.append_tag("8k resolution")
check("tag chip appends", window.state.prompt.endswith("8k resolution"), window.state.prompt)

# ---------- profiles ----------

window.state.model = "models/test.safetensors"
window.state.steps = "24"
window.save_profile() if False else None
window.generator_tab.save_name.setText("unittest")
window.save_profile()
profile_path = os.path.join(TMP, "profiles", "unittest.env")
check("profile saved", os.path.isfile(profile_path))
check("profile in list", window.generator_tab.profile_combo.currentText() == "unittest",
      window.generator_tab.profile_combo.currentText())

window.state.steps = "20"
window.state.model = ""
window.generator_tab.sync_from_state()
window.on_profile_selected("unittest")
check("profile restores model", window.state.model == "models/test.safetensors", window.state.model)
model_row = dict((attr, widget) for widget, attr, kind in window.generator_tab.form.bindings
                 if kind == "path")["model"]
model_inner = model_row.findChild(QComboBox) or model_row.findChild(QLineEdit)
check("restore keeps the path box filling",
      model_inner.width() >= MIN_PATH_WIDTH and model_inner.minimumWidth() >= MIN_PATH_WIDTH
      and model_inner.currentText() == window.state.model,
      f"{model_inner.width()} px, min {model_inner.minimumWidth()}, text {model_inner.currentText()!r}")
check("profile restores steps", window.state.steps == "24", window.state.steps)
check("profile fills widgets", window.generator_tab.form.bindings and
      preview_of(window).count("models/test.safetensors") == 1,
      preview_of(window))

# Full prose: docs/tests.md#profiles
from PySide6.QtWidgets import QCompleter

profile_combo = window.generator_tab.profile_combo
profile_inner = profile_combo.lineEdit()
completer = profile_inner.completer()
check("the profile box filters what the user types",
      profile_combo.isEditable() and completer is not None
      and completer.filterMode() == Qt.MatchContains
      and completer.caseSensitivity() == Qt.CaseInsensitive
      and completer.completionMode() == QCompleter.PopupCompletion,
      str((profile_combo.isEditable(), completer is not None,
           completer.filterMode() if completer else None)))

window.state.steps = "20"
window.generator_tab.sync_from_state()
profile_inner.setText("unit")
app.processEvents()
check("typing a fragment does not load a profile", window.state.steps == "20",
      window.state.steps)
check("the fragment stays in the box as typed", profile_combo.currentText() == "unit",
      profile_combo.currentText())

check("the profile box shows its widest profile name",
      profile_combo.width() >= max(QFontMetrics(profile_combo.font())
                                   .horizontalAdvance(profile_combo.itemText(i))
                                   for i in range(profile_combo.count())) + 20,
      f"{profile_combo.width()} px, widest "
      f"{max(QFontMetrics(profile_combo.font()).horizontalAdvance(profile_combo.itemText(i)) for i in range(profile_combo.count()))}")
check("the profile row fits inside the pane",
      profile_combo.mapTo(window, profile_combo.rect().topLeft()).x() + profile_combo.width()
      <= window.generator_tab.mapTo(window, window.generator_tab.rect().topLeft()).x()
      + window.generator_tab.width(),
      str(profile_combo.mapTo(window, profile_combo.rect().topLeft()).x() + profile_combo.width()))

window.rename_profile()
check("no rename to same name", os.path.isfile(os.path.join(TMP, "profiles", "unittest.env")))

# ---------- rescan seeds the scanned dropdowns ----------

for name in ("sd3_medium.safetensors", "detail.safetensors"):
    open(os.path.join(TMP, "models", name), "w").close()
open(os.path.join(TMP, "lora", "add_detail.safetensors"), "w").close()

window.reload_workspace()
model_items = [model_inner.itemText(i) for i in range(model_inner.count())]
check("rescan seeds the model dropdown and keeps the text",
      "models/sd3_medium.safetensors" in model_items
      and model_inner.currentText() == window.state.model,
      f"{model_items[:3]} text {model_inner.currentText()!r}")

lora_combo = window.generator_tab.lora_combos[0]
lora_items = [lora_combo.itemText(i) for i in range(lora_combo.count())]
check("rescan seeds the LoRA dropdown",
      "lora" in lora_items and "lora/add_detail.safetensors" in lora_items,
      str(lora_items[:4]))

# ---------- preview cell follows a restored path ----------

from PySide6.QtGui import QPixmap

os.makedirs(os.path.join(TMP, "images"), exist_ok=True)
img_path = os.path.join(TMP, "images", "thumb.png")
QPixmap(64, 64).save(img_path)
window.state.init_img = "images/thumb.png"
window.generator_tab.sync_from_state()
thumbs = dict(window.generator_tab.preview_thumbs)
check("restore refreshes the preview thumbnail",
      not thumbs["init_img"].pixmap().isNull() and thumbs["init_img"].text() == "",
      f"pixmap {thumbs['init_img'].pixmap().size()} text {thumbs['init_img'].text()!r}")

# ---------- Random re-rolls the seed ----------

checks = {attr: widget for widget, attr, kind in window.generator_tab.form.bindings if kind == "check"}
checks["random_seed"].setChecked(False)
before = window.state.seed
checks["random_seed"].setChecked(True)
check("checking Random re-rolls the seed",
      window.state.seed != before and window.state.seed.isdigit(),
      f"{before} -> {window.state.seed}")

# ---------- history ----------

def seed_history():
    """The two rows every history check reads: cleared database, oldest first, newest row last so it lands in table row 0, and the table refreshed."""
    window.db.clear()
    window.db.add_entry("models/a.safetensors", "fox", "bad", 768, 768, "999",
                        "output/a.png", "sd-cli -p fox", 3.5, "img_gen", 20, 6.0, "euler")
    window.db.add_entry("models/b.safetensors", "cat", "bad", 512, 512, "111",
                        "output/b.png", "sd-cli -p cat", 2.0, "img_gen", 12, 7.0, "dpm2")
    window.history_tab.refresh_table()

seed_history()
check("history rows shown", window.history_tab.table.rowCount() == 2,
      str(window.history_tab.table.rowCount()))

window.history_tab.table.selectRow(0)
window.history_tab.on_double_click(window.history_tab.table.item(0, 0))
check("double-click loads prompt", window.state.prompt == "cat", window.state.prompt)
check("double-click loads size", (window.state.width, window.state.height) == ("512", "512"),
      f"{window.state.width}x{window.state.height}")

window.history_tab.table.selectAll()
window.history_tab.delete_selected()
check("delete clears rows", window.history_tab.table.rowCount() == 0,
      str(window.history_tab.table.rowCount()))

# ---------- history keyboard and tab jump ----------

from qtui.tab_history import COPY_COLUMNS

prompt_col, seed_col = COPY_COLUMNS
seed_history()
app.clipboard().setText("")
window.history_tab.table.setCurrentCell(0, prompt_col)
window.history_tab.copy_shortcut.activated.emit()
check("Ctrl+C copies the Prompt cell", app.clipboard().text() == "cat", app.clipboard().text())
check("the toast names the column copied", window.toast.text() == "Copied Prompt: cat",
      window.toast.text())
window.history_tab.table.setCurrentCell(0, seed_col)
window.history_tab.copy_shortcut.activated.emit()
check("Ctrl+C copies the Seed cell",
      app.clipboard().text() == "111" and window.toast.text() == "Copied Seed: 111",
      f"{app.clipboard().text()} / {window.toast.text()}")
app.clipboard().setText("")
window.history_tab.table.setCurrentCell(0, 0)
window.history_tab.copy_shortcut.activated.emit()
check("Ctrl+C on the ID column copies nothing", app.clipboard().text() == "",
      app.clipboard().text())

# Full prose: docs/tests.md#history-keyboard-and-tab-jump
window.history_tab.table.clearSelection()
window.history_tab.table.selectRow(1)
window.history_tab.delete_shortcut.activated.emit()
check("Delete removes the selected row", window.db.count_all() == 1, str(window.db.count_all()))
window.history_tab.table.clearSelection()
window.history_tab.table.selectRow(0)
window.history_tab.backspace_shortcut.activated.emit()
check("Backspace removes the selected row", window.db.count_all() == 0, str(window.db.count_all()))

window.db.add_entry("models/b.safetensors", "cat", "bad", 512, 512, "111",
                    "output/b.png", "sd-cli -p cat", 2.0, "img_gen", 12, 7.0, "dpm2")
window.history_tab.refresh_table()
window.notebook.setCurrentIndex(1)
window.history_tab.on_double_click(window.history_tab.table.item(0, 3))
check("double-click jumps to the Generator tab", window.notebook.currentIndex() == 0,
      str(window.notebook.currentIndex()))

window.state.record_history = True
window.set_record_history(False)
check("recording setting persists",
      json.load(open(os.path.join(TMP, "settings.json"))).get("record_history") is False)
window.set_record_history(True)

# ---------- inpaint canvas ----------

from PySide6.QtCore import QPoint, QPointF, Qt, QCoreApplication
from PySide6.QtGui import QImage, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel

canvas = window.inpaint_tab.canvas

# Full prose: docs/tests.md#inpaint-canvas
window.notebook.setCurrentIndex(window.notebook.indexOf(window.inpaint_tab))
app.processEvents()
pane_right = window.notebook.mapTo(window, window.notebook.rect().topLeft()).x() + window.notebook.width()
squished = [button.text() for button in window.inpaint_tab.findChildren(HoverButton)
            if button.width() < button.sizeHint().width()]
past_edge = [button.text() for button in window.inpaint_tab.findChildren(HoverButton)
             if button.mapTo(window, button.rect().topLeft()).x() + button.width() > pane_right]
check("the tool rows keep every pill's text width", not squished, str(squished))
check("the tool rows fit inside the pane", not past_edge, str(past_edge))

source = os.path.join(TMP, "input.png")
image = QImage(900, 600, QImage.Format_RGB32)
image.fill(0xFF00FF00)
image.save(source)

window.state.init_img = "input.png"
window.state.notify("init_img")
canvas.show()
app.processEvents()
check("canvas loaded", not canvas.mask.isNull() and canvas.base.width() == 900
      and canvas.mask.width() == 900 and canvas.mask.height() == 600,
      f"base={canvas.base.width()}x{canvas.base.height()} mask={canvas.mask.width()}x{canvas.mask.height()}")
check("the canvas is one fixed frame with the image fitted inside it",
      canvas.width() == 480 and canvas.zoom < 1.0,
      f"frame={canvas.width()} zoom={round(canvas.zoom, 3)}")

def view_pos(sx, sy):
    """The point of the canvas frame that maps to a pixel of the full-resolution image."""
    return canvas.viewport().mapFrom(canvas, canvas.mapFromScene(QPoint(sx, sy)))

def paint(sx, sy, ex, ey, button=Qt.LeftButton):
    """Press, drag and release through real mouse events, the way the app paints."""
    start, end = view_pos(sx, sy), view_pos(ex, ey)
    QTest.mousePress(canvas.viewport(), button, pos=start)
    QTest.mouseMove(canvas.viewport(), end)
    QTest.mouseRelease(canvas.viewport(), button, pos=end)
    app.processEvents()

paint(300, 150, 600, 300)
mask_png = os.path.join(TMP, "inpaint_mask.png")
check("mask png written", os.path.isfile(mask_png))
saved = QImage(mask_png)
check("the mask stays at the image's full resolution",
      saved.width() == 900 and saved.height() == 600, f"{saved.width()}x{saved.height()}")
check("a drag paints the mask under the cursor",
      canvas.mask.pixelColor(350, 175).green() == 255 and canvas.mask.pixelColor(50, 50).green() == 0,
      f"{canvas.mask.pixelColor(350, 175).green()} at (350,175), "
      f"{canvas.mask.pixelColor(50, 50).green()} at (50,50)")

paint(700, 420, 700, 420)
check("a single click paints a dot", canvas.mask.pixelColor(700, 420).green() == 255,
      str(canvas.mask.pixelColor(700, 420).green()))

def wheel(delta, modifiers, sx=240, sy=240):
    """One wheel notch at a canvas point, the way the wheel reaches the view."""
    target = canvas.viewport()
    pos = QPoint(sx, sy)
    event = QWheelEvent(QPointF(pos), QPointF(target.mapToGlobal(pos)), QPoint(0, 0),
                        QPoint(0, delta), Qt.NoButton, modifiers,
                        Qt.ScrollPhase.NoScrollPhase, False)
    QCoreApplication.sendEvent(target, event)
    app.processEvents()

before = canvas.zoom
wheel(120, Qt.NoModifier)
check("the wheel zooms in", canvas.zoom > before, f"{round(before, 3)} -> {round(canvas.zoom, 3)}")
wheel(120, Qt.NoModifier)
hbar, vbar = canvas.horizontalScrollBar(), canvas.verticalScrollBar()
check("zooming in exposes a pan range",
      hbar.maximum() > 0 and vbar.maximum() > 0, f"hmax={hbar.maximum()} vmax={vbar.maximum()}")
value = hbar.value()
wheel(-120, Qt.ShiftModifier)
check("Shift + wheel pans horizontally", hbar.value() != value, f"{value} -> {hbar.value()}")
value = vbar.value()
wheel(-120, Qt.ControlModifier)
check("Ctrl + wheel pans vertically", vbar.value() != value, f"{value} -> {vbar.value()}")
canvas.reset_zoom()
fit = min(canvas.viewport().width() / 900, canvas.viewport().height() / 600)
check("Reset Zoom refits the image in the frame",
      abs(canvas.zoom - fit) < 1e-9 and hbar.value() == 0 and vbar.value() == 0,
      f"zoom={round(canvas.zoom, 3)} fit={round(fit, 3)}")
for _ in range(20):
    wheel(120, Qt.NoModifier)
check("zooming in stops at the ceiling", canvas.zoom == canvas.MAX_ZOOM, str(canvas.zoom))
for _ in range(30):
    wheel(-120, Qt.NoModifier)
check("zooming out stops at the floor", canvas.zoom == canvas.MIN_ZOOM, str(canvas.zoom))
canvas.reset_zoom()

window.inpaint_tab.on_toggle(True)
check("mask flag", "--mask inpaint_mask.png" in command_of(window), command_of(window))
check("mask enabled state", window.state.mask_enabled is True)

canvas.tool = "eraser"
paint(300, 150, 600, 300)
check("eraser clears the mask", canvas.mask.pixelColor(350, 175).green() == 0,
      str(canvas.mask.pixelColor(350, 175).green()))
canvas.tool = "brush"
paint(300, 150, 600, 300)
check("brush paints again", canvas.mask.pixelColor(350, 175).green() == 255,
      str(canvas.mask.pixelColor(350, 175).green()))
paint(300, 150, 600, 300, button=Qt.RightButton)
check("right-drag erases", canvas.mask.pixelColor(350, 175).green() == 0,
      str(canvas.mask.pixelColor(350, 175).green()))

window.inpaint_tab.canvas.clear()
check("canvas clear button", QImage(mask_png).pixelColor(350, 175).green() == 0,
      str(QImage(mask_png).pixelColor(350, 175).green()))

# ---------- inpaint controls ----------

from PySide6.QtWidgets import QLineEdit, QSlider
from qtui.tab_inpaint import Swatch

tab = window.inpaint_tab
check("brush size is a styled text box", isinstance(tab.size_box, QLineEdit),
      tab.size_box.__class__.__name__)
tab.size_box.setText("45")
check("size box sets brush and state", canvas.brush == 45 and window.state.brush_size == "45",
      f"brush={canvas.brush} state={window.state.brush_size}")
tab.size_box.setText("999")
check("size box clamps to the usable range", canvas.brush == 200, str(canvas.brush))
check("brush size has a slider", isinstance(tab.size_slider, QSlider),
      tab.size_slider.__class__.__name__)
tab.size_slider.setValue(60)
check("dragging the slider sets brush, state and the box",
      canvas.brush == 60 and window.state.brush_size == "60" and tab.size_box.text() == "60",
      f"brush={canvas.brush} box={tab.size_box.text()}")
tab.size_box.setText("90")
check("typing the size moves the slider", tab.size_slider.value() == 90,
      str(tab.size_slider.value()))
window.state.brush_size = "120"
window.state.notify("brush_size")
check("a profile load moves the box and the slider",
      canvas.brush == 120 and tab.size_box.text() == "120" and tab.size_slider.value() == 120,
      f"brush={canvas.brush} box={tab.size_box.text()} slider={tab.size_slider.value()}")
check("the mask name box starts at the app's mask file", tab.name_box.text() == "inpaint_mask.png",
      tab.name_box.text())
tab.name_box.setText("custom_mask.png")
check("state.mask follows the name in the box", window.state.mask == "custom_mask.png",
      f"state.mask={window.state.mask}")
tab.save_mask_named()
named = os.path.join(TMP, "custom_mask.png")
check("Save Mask writes the painted mask under the typed name", os.path.isfile(named),
      tab.status.text())
check("--mask uses the name in the box once the file exists",
      "--mask custom_mask.png" in command_of(window), command_of(window))
check("the named mask is at the image's full resolution",
      QImage(named).width() == 900 and QImage(named).height() == 600,
      f"{QImage(named).width()}x{QImage(named).height()}")
paint(200, 100, 400, 200)
check("a stroke auto-saves under the typed name",
      QImage(named).pixelColor(300, 150).green() == 255,
      str(QImage(named).pixelColor(300, 150).green()))
tab.name_box.setText("inpaint_mask.png")
check("the name box moves --mask back",
      window.state.mask == "inpaint_mask.png" and "--mask inpaint_mask.png" in command_of(window),
      f"state.mask={window.state.mask}")
check("opacity is a slider", isinstance(tab.opacity_box, QSlider),
      tab.opacity_box.__class__.__name__)
tab.opacity_box.setValue(70)
check("slider sets opacity and its readout",
      canvas.opacity == 70 and tab.opacity_label.text() == "70",
      f"opacity={canvas.opacity} label={tab.opacity_label.text()}")
check("colour chip shows the overlay colour", isinstance(tab.swatch, Swatch)
      and tab.swatch.styleSheet().startswith("background:"), tab.swatch.styleSheet())

# ---------- inpaint Input Image shares the Generator tab's ----------

from qtui.widgets import path_inner

gen_inner = path_inner([widget for widget, attr, kind in window.generator_tab.form.bindings
                        if attr == "init_img" and kind == "path"][0])
inp_inner = path_inner(tab.input_widget)
check("inpaint tab has its own Input Image picker on the same field",
      inp_inner.text() == "input.png" and gen_inner.text() == "input.png",
      f"inpaint={inp_inner.text()} generator={gen_inner.text()}")
inp_inner.setText("models/other.png")
check("picking in the inpaint tab writes the Generator tab's box",
      window.state.init_img == "models/other.png" and gen_inner.text() == "models/other.png",
      f"state={window.state.init_img} generator={gen_inner.text()}")
window.state.init_img = "input.png"
window.state.notify("init_img")
check("the Generator tab's Input Image fills the inpaint box", inp_inner.text() == "input.png",
      inp_inner.text())

# ---------- gallery ----------

QImage(64, 64, QImage.Format_RGB32).save(os.path.join(TMP, "output", "one.png"))
QImage(64, 64, QImage.Format_RGB32).save(os.path.join(TMP, "output", "two.png"))
window.gallery_tab.refresh_gallery()
count = len(glob.glob(os.path.join(TMP, "output", "*.png")))
check("gallery cards", window.gallery_tab.grid.count() == count >= 2,
      f"grid={window.gallery_tab.grid.count()} files={count}")

from qtui.tab_gallery import columns_for

check("the card count follows the pane width",
      columns_for(617) == 2 and columns_for(996) == 4,
      f"{columns_for(617)} {columns_for(996)}")

def card_rows():
    """Which grid rows the cards are in, so a re-wrap is visible."""
    grid = window.gallery_tab.grid
    return len({grid.getItemPosition(grid.indexOf(card))[0]
                for card in window.gallery_tab.cards})

def clipped_cards():
    """Cards whose right edge is past the right edge of the tab pane."""
    page = window.notebook
    right = page.mapTo(window, page.rect().topLeft()).x() + page.width()
    return [card.text()[:12] for card in window.gallery_tab.cards
            if card.mapTo(window, card.rect().topLeft()).x() + card.width() > right]

for name in ("three", "four", "five", "six", "seven", "eight"):
    QImage(64, 64, QImage.Format_RGB32).save(os.path.join(TMP, "output", f"{name}.png"))
window.gallery_tab.refresh_gallery()

gallery_index = window.notebook.indexOf(window.gallery_tab)
window.notebook.setCurrentIndex(gallery_index)
window.resize(1000, 820)
app.processEvents()
rows_narrow = card_rows()
check("the cards fit inside the pane", not clipped_cards(), str(clipped_cards()))
window.resize(1600, 820)
app.processEvents()
rows_wide = card_rows()
check("a wider pane wraps the cards into fewer rows",
      rows_wide < rows_narrow, f"narrow={rows_narrow} wide={rows_wide}")
check("the cards fit after the window is widened", not clipped_cards(), str(clipped_cards()))
window.resize(1280, 820)
app.processEvents()

# ---------- compare mode ----------

window.output_panel.set_output("output/one.png")
tab.compare_button.click()
check("Compare shows the divider view and hides the canvas",
      not tab.compare.isHidden() and tab.canvas.isHidden(),
      f"compare hidden={tab.compare.isHidden()} canvas hidden={tab.canvas.isHidden()}")
check("the input image is the left side", tab.compare.old.width() == 900,
      str(tab.compare.old.width()))
check("the latest output is the right side", tab.compare.new.width() == 64,
      str(tab.compare.new.width()))
QTest.mousePress(tab.compare, Qt.LeftButton, pos=QPoint(120, 240))
QTest.mouseMove(tab.compare, QPoint(400, 240))
QTest.mouseRelease(tab.compare, Qt.LeftButton, pos=QPoint(400, 240))
app.processEvents()
check("dragging the divider moves the reveal", abs(tab.compare.fraction - 400 / 480) < 1e-6,
      str(round(tab.compare.fraction, 3)))
QTest.mousePress(tab.compare, Qt.LeftButton, pos=QPoint(20, 240))
QTest.mouseRelease(tab.compare, Qt.LeftButton, pos=QPoint(20, 240))
check("dragging left reveals more of the new image", tab.compare.fraction < 0.5,
      str(round(tab.compare.fraction, 3)))
tab.compare_button.click()
check("Compare off puts the canvas back", not tab.canvas.isHidden() and tab.compare.isHidden(),
      f"canvas hidden={tab.canvas.isHidden()} compare hidden={tab.compare.isHidden()}")
check("the status line goes back to the mask", tab.status.text() == tab.mask_status,
      tab.status.text())

# ---------- binary mode visibility ----------

window.state.binary = "sd-server"
window.generator_tab.update_layout_for_binary_mode()
check("server rows visible", all(not w.isHidden() for w in window.generator_tab.server_widgets))
check("cli output row hidden", all(w.isHidden() for w in window.generator_tab.cli_widgets))
window.state.binary = "sd-cli"
window.generator_tab.update_layout_for_binary_mode()
check("server rows hidden", all(w.isHidden() for w in window.generator_tab.server_widgets))
check("cli output row back", all(not w.isHidden() for w in window.generator_tab.cli_widgets))

# Picking the binary in the box is what switches the rows, as in the Tk app.
window.generator_tab.binary_combo.setCurrentText("sd-server")
app.processEvents()
check("choosing sd-server hides negative prompt, batch and output",
      window.generator_tab.neg_box.isHidden() and window.generator_tab.neg_label.isHidden()
      and window.generator_tab.batch_row.isHidden()
      and window.generator_tab.output_row.isHidden(),
      f"neg={window.generator_tab.neg_box.isHidden()} batch={window.generator_tab.batch_row.isHidden()} out={window.generator_tab.output_row.isHidden()}")
check("choosing sd-server shows Listen IP / Port",
      not window.generator_tab.listen_row.isHidden())
check("the command drops the CLI-only flags", "-o output/" not in command_of(window),
      command_of(window))
window.generator_tab.binary_combo.setCurrentText("sd-cli")
app.processEvents()
check("sd-cli brings the CLI rows back",
      not window.generator_tab.neg_box.isHidden()
      and not window.generator_tab.batch_row.isHidden()
      and not window.generator_tab.output_row.isHidden()
      and window.generator_tab.listen_row.isHidden())

# ---------- combo type filtering ----------

from PySide6.QtWidgets import QComboBox, QCompleter

# The model row is a path container, so the combo inside it is the one to check.
model_row = next(w for (w, attr, kind) in window.generator_tab.form.bindings
                 if attr == "model")
model_combo = model_row.findChild(QComboBox)
check("model dropdowns filter as you type",
      model_combo.lineEdit().completer().filterMode() == Qt.MatchContains
      and model_combo.lineEdit().completer().completionMode() == QCompleter.PopupCompletion,
      f"filter={model_combo.lineEdit().completer().filterMode()}")

# ---------- art style follows the form ----------

from art_styles import ART_STYLES

style = ART_STYLES[0][0]
art_combo = next(w for (w, attr, kind) in window.generator_tab.form.bindings
                 if attr == "art_style" and isinstance(w, QComboBox))
art_combo.setCurrentText(style)
app.processEvents()
check("the helper's art combo follows the form",
      window.prompt_helper_tab.combo_art_style.currentText() == style,
      window.prompt_helper_tab.combo_art_style.currentText())
check("the art chip is re-highlighted", window.prompt_helper_tab.art_grid.buttons[style].text() == f"✓ {style}",
      window.prompt_helper_tab.art_grid.buttons[style].text())
art_combo.setCurrentText("None")
app.processEvents()
check("the chip highlight clears", window.prompt_helper_tab.art_grid.buttons[style].text() == f"+ {style}",
      window.prompt_helper_tab.art_grid.buttons[style].text())

# ---------- clipboard ----------

window.copy_command()
check("clipboard copy", app.clipboard().text() == shlex.join(build_command(window.state)),
      app.clipboard().text()[:60])

# ---------- toast ----------

# Full prose: docs/tests.md#toast
window.show_toast("hello toast")
check("toast text", window.toast.text() == "hello toast", window.toast.text())
check("toast shown", not window.toast.isHidden())
from PySide6.QtWidgets import QGraphicsOpacityEffect
from qtui.theme import TOAST_FADE_MS
check("the toast fades in", isinstance(window.toast.graphicsEffect(), QGraphicsOpacityEffect)
      and window.toast_fade.duration() == TOAST_FADE_MS,
      str(window.toast_fade.duration()))

# ---------- output preview fallback ----------

old_png = os.path.join(TMP, "output", "old_out.png")
new_png = os.path.join(TMP, "output", "new_out.png")
QPixmap(40, 30).save(old_png)
QPixmap(60, 50).save(new_png)
now = time.time()
os.utime(old_png, (now - 1000, now - 1000))
os.utime(new_png, (now + 1000, now + 1000))
window.output_panel.set_output("output/missing.png")
check("the preview falls back to the newest output file",
      window.output_panel.path == new_png, str(window.output_panel.path))
check("the location shows the fallback path",
      window.output_panel.label_path.text() == new_png, window.output_panel.label_path.text())
check("the fallback is previewed", not window.output_panel.preview.pixmap().isNull())

opened = []
window.output_panel.open_file = lambda: opened.append(1)
QTest.mouseClick(window.output_panel.label_path, Qt.LeftButton)
check("the location label opens the file on click",
      opened and window.output_panel.label_path.cursor().shape() == Qt.PointingHandCursor,
      f"clicked={len(opened)} cursor={window.output_panel.label_path.cursor().shape()}")

# ---------- video reference preview ----------

from qtui.tab_generator import ThumbLabel, preview_source

frames_dir = os.path.join(TMP, "ref_video")
os.makedirs(frames_dir, exist_ok=True)
QPixmap(40, 30).save(os.path.join(frames_dir, "frame_001.png"))
QPixmap(40, 30).save(os.path.join(frames_dir, "frame_002.png"))
check("a video directory previews its first frame",
      preview_source("ref_video") == os.path.join(frames_dir, "frame_001.png"),
      str(preview_source("ref_video")))
check("a missing path has no preview source", preview_source("no_such_dir") is None)
thumb = ThumbLabel(lambda: "ref_video")
thumb.set_path("ref_video")
check("the reference cell shows the frame",
      not thumb.pixmap().isNull() and thumb.text() == "",
      f"pixmap={not thumb.pixmap().isNull()} text={thumb.text()!r}")

# ---------- profile seconds derivation ----------

import qtui.profiles as profiles

with open(os.path.join(TMP, "profiles", "nosec.env"), "w") as fh:
    fh.write("MODE=vid_gen\nVIDEO_FRAMES=48\nFPS=24\n")
profiles.load(window.state, "nosec")
check("a profile without VIDEO_SECONDS derives Seconds from Frames/FPS",
      window.state.video_seconds == "2.0", window.state.video_seconds)

# ---------- lora picker ----------

import qtui.tab_generator as gen_module

picked_lora = os.path.join(TMP, "lora", "picked.safetensors")
open(picked_lora, "w").write("x")
rows_before = len(window.state.lora_rows)
real_native_file = gen_module.native_file
gen_module.native_file = lambda parent, title, pattern="": picked_lora
window.generator_tab.browse_lora_dir()
check("the > pill adds a row for the picked file",
      len(window.state.lora_rows) == rows_before + 1
      and window.state.lora_rows[-1]["path"] == "lora/picked.safetensors",
      str([r["path"] for r in window.state.lora_rows]))
check("the > pill is in the LoRA head",
      any(b.text() == ">" for b in window.generator_tab.findChildren(HoverButton)),
      str([b.text() for b in window.generator_tab.findChildren(HoverButton)]))
gen_module.native_file = real_native_file
# Full prose: docs/tests.md#lora-picker
window.refresh_command()

# ---------- run lifecycle ----------

window.db.clear()
window.start_generation()
check("start disables button", not window.output_panel.btn_start.isEnabled())
check("stop enabled", window.output_panel.btn_stop.isEnabled())
guard = 0
while window.runner.is_running and guard < 4000:
    app.processEvents()
    guard += 1
check("run finished", not window.runner.is_running, f"loop={guard}")
check("timer text", window.status_label.text().startswith("Finished"), window.status_label.text())
check("seed captured", window.last_seed == window.state.seed,
      f"last={window.last_seed} field={window.state.seed}")
window.terminal_panel.clear()
window.terminal_panel.append("nothing here\nusing seed 12345\n")
check("seed read from cli output", window._extract_seed() == "12345", window._extract_seed())
check("history recorded", window.db.count_all() == 1, str(window.db.count_all()))
# Full prose: docs/tests.md#run-lifecycle
check("output panel shows the newest output file", window.output_panel.path == new_png,
      str(window.output_panel.path))
check("log pane has output", "using seed 12345" in window.terminal_panel.content(),
      window.terminal_panel.content()[:120])

# ---------- command on the Output tab ----------

from PySide6.QtWidgets import QSplitter

check("command shows on the Output tab too",
      window.output_panel.command.toPlainText() == shlex.join(build_command(window.state)),
      "panel %s | shlex %s" % (window.output_panel.command.toPlainText(),
                              shlex.join(build_command(window.state))))
window.state.steps = "30"
window.refresh_command()
check("Output tab command follows a field change",
      "--steps 30" in window.output_panel.command.toPlainText(),
      window.output_panel.command.toPlainText()[:60])
cmd_y = window.output_panel.command.mapTo(window.output_panel, QPoint(0, 0)).y()
prev_y = window.output_panel.preview.mapTo(window.output_panel, QPoint(0, 0)).y()
status_y = window.status_label.mapTo(window.output_panel, QPoint(0, 0)).y()
check("command sits under the location line, preview after it", cmd_y < prev_y,
      f"{cmd_y} {prev_y}")
check("status line sits above the preview", status_y < prev_y, f"{status_y} {prev_y}")
check("run controls live on the Output tab",
      all(button.parent() is window.output_panel
          for button in (window.output_panel.btn_start, window.output_panel.btn_stop,
                         window.output_panel.copy_button)))
check("no command pane left in the Generator tab", not hasattr(window.generator_tab, "cmd_preview"))
check("the middle pane is gone", len(window.findChildren(QSplitter)) == 1,
      str(len(window.findChildren(QSplitter))))

# ---------- window resize ----------

outer = window.findChild(QSplitter)
window.show()
app.processEvents()
left, right = outer.sizes()
check("the two panes split 50/50", abs(left - right) <= 16, str(outer.sizes()))
from qtui.theme import SPLIT_HANDLE
check("the handle is wide enough to grab", outer.handleWidth() == SPLIT_HANDLE,
      str(outer.handleWidth()))
check("neither pane can be collapsed",
      not outer.isCollapsible(0) and not outer.isCollapsible(1))
outer.setSizes([500, 760])
app.processEvents()
# Full prose: docs/tests.md#window-resize
check("the panes can be resized by dragging",
      500 - outer.handleWidth() <= outer.sizes()[0] <= 500, str(outer.sizes()))
check("the window itself is resizable",
      window.minimumSize() != window.maximumSize(),
      f"{window.minimumSize().width()}x{window.minimumSize().height()} "
      f"{window.maximumSize().width()}x{window.maximumSize().height()}")
window.resize(1600, 900)
app.processEvents()
grown = outer.sizes()
check("resizing the window grows both panes", grown[0] > 500 and grown[1] > 760, str(grown))
window.resize(1280, 820)
app.processEvents()

# ---------- hover animation ----------

from PySide6.QtCore import QAbstractAnimation
from PySide6.QtWidgets import QMenu
from qtui.theme import ACCENT, BG_INPUT, HOVER_MS, TEXT_PRIMARY
from qtui.widgets import AnimatedTabBar, HoverButton, mix

# Full prose: docs/tests.md#hover-animation
start = window.output_panel.btn_start
check("start button is an animated pill", isinstance(start, HoverButton))
start._move(1.0)
check("hover starts the animation", start._anim.state() == QAbstractAnimation.Running,
      f"state={start._anim.state()}")
check("hover eases all the way", start._anim.endValue() == 1.0, f"end={start._anim.endValue()}")
start._anim.setCurrentTime(140)
check("hover reaches the accent", start.t > 0.99, f"t={start.t:.2f}")
start._move(0.0)
start._anim.setCurrentTime(140)
check("leaving eases back", start.t < 0.01, f"t={start.t:.2f}")
check("chips animate too",
      isinstance(window.prompt_helper_tab.art_grid.buttons[first_style], HoverButton))
check("paint buttons animate too", isinstance(window.inpaint_tab.color_button, HoverButton))
check("blend at rest", mix(BG_INPUT, ACCENT, 0.0).name() == BG_INPUT)
check("blend at hover", mix(BG_INPUT, ACCENT, 1.0).name() == ACCENT)
check("blend midway", mix("#000000", "#ffffff", 0.5).name() == "#7f7f7f")

bar = window.notebook.tabBar()
check("tab bar animates too", isinstance(bar, AnimatedTabBar))
check("tab bar opts into hover tracking",
      bar.testAttribute(Qt.WA_Hover) and bar.hasMouseTracking(),
      f"WA_Hover={bar.testAttribute(Qt.WA_Hover)} tracking={bar.hasMouseTracking()}")
bar._move(1.0)
bar._anim.setCurrentTime(140)
check("tab hover eases fully", bar.t == 1.0, f"t={bar.t:.2f}")
check("tab hover paints, it never rewrites the stylesheet", bar.styleSheet() == "",
      bar.styleSheet()[:70])
bar._move(0.0)
bar._anim.setCurrentTime(140)
check("tab leaving eases back", bar.t == 0.0, f"t={bar.t:.2f}")

# ---------- theme polish ----------

# Full prose: docs/tests.md#theme-polish
from qtui.theme import BG_INPUT, BG_MAIN, RED, CARD_RADIUS, CORNER_RADIUS, SCROLLBAR_HANDLE, STYLE, TEAL, TERMINAL_FG, TITLE_ROOM
check("the palette pairs a violet accent with teal terminal text",
      ACCENT == "#a78bfa" and TEAL == "#2dd4bf" and TERMINAL_FG == TEAL,
      f"{ACCENT} {TEAL} {TERMINAL_FG}")
check("cards are rounder than fields", CARD_RADIUS == 12 and CORNER_RADIUS == 8,
      f"{CARD_RADIUS} {CORNER_RADIUS}")
check("focus rings are in the sheet",
      "QLineEdit:focus" in STYLE and "QPushButton:focus" in STYLE, "")
check("the selected tab has an accent underline", "border-bottom: 2px solid" in STYLE, "")
check("selected popup rows use the accent text", "selection-color" in STYLE, "")
check("hover rows and scrollbar handles are tinted",
      "QTableView::item:hover" in STYLE and SCROLLBAR_HANDLE in STYLE, "")
check("hover easing is short", HOVER_MS == 120 and start._anim.duration() == HOVER_MS,
      str(start._anim.duration()))
check("bare widgets stay transparent so card colour shows through",
      "QWidget {\n    background: transparent;" in STYLE, "")
check("the root shell owns the window background",
      f"QWidget#rootShell {{ background: {BG_MAIN}; }}" in STYLE
      and window.objectName() == "rootShell", window.objectName())
check("dialogs, menus and tooltips keep their dark background",
      all(rule in STYLE for rule in (
          f"QDialog, QMessageBox {{ background: {BG_MAIN}; }}",
          f"QMenu {{ background: {BG_MAIN}; }}",
          f"QToolTip {{ background: {BG_MAIN}; }}")), "")
from qtui.widgets import Section
sec = next(x for x in window.findChildren(Section) if x.isVisible())
was_checked = sec.isChecked()
sec.setChecked(True)
app.processEvents()
lay = sec.body.layout()
rows = [lay.itemAt(i).widget() for i in range(lay.count())]
rows = [w for w in rows if w is not None and w.isVisible()]
fy = rows[0].mapTo(sec, QPoint(0, 0)).y()
fb = rows[-1].mapTo(sec, QPoint(0, 0)).y() + rows[-1].height()
check("section boxes inset their content equally top and bottom",
      fy - TITLE_ROOM == sec.height() - fb, f"{fy - TITLE_ROOM} {sec.height() - fb}")
sec.setChecked(was_checked)
check("the form pane sits on the page background",
      f"QWidget#sidebar {{ background: {BG_MAIN}; }}" in STYLE, "")

# ---------- design system ----------

# Full prose: docs/tests.md#design-system
from PySide6.QtWidgets import QFrame
from qtui.theme import BG_CARD, FONT_FAMILY, INNER_MARGIN, MONO_FAMILY, PANEL_MARGIN, ROW_SPACING
check("panels use the roomier spacing",
      (PANEL_MARGIN, INNER_MARGIN, ROW_SPACING) == (12, 8, 8),
      f"{PANEL_MARGIN} {INNER_MARGIN} {ROW_SPACING}")
check("the form sits in a named sidebar",
      window.generator_tab.findChild(QWidget, "sidebar") is not None, "")
check("the profile row is a card",
      window.generator_tab.findChild(QFrame, "profileCard") is not None, "")
for card_name in ("locationCard", "commandCard", "previewCard"):
    check(f"the Output tab has a {card_name}",
          window.output_panel.findChild(QWidget, card_name) is not None, card_name)
check("the status is a chip from the sheet, not an inline colour",
      window.status_label.objectName() == "statusChip" and not window.status_label.styleSheet(),
      window.status_label.styleSheet())
check("the command box has a mono role in the sheet",
      "QPlainTextEdit#commandBox" in STYLE and MONO_FAMILY in STYLE, "")
check("the type stack is installed on the application",
      FONT_FAMILY in STYLE and "font-family" in STYLE, "")
check("Start is the primary accent pill",
      start.objectName() == "primary" and start._bg.name() == ACCENT
      and start._fg.name() == BG_MAIN, f"{start._bg.name()} {start._fg.name()}")
check("Stop is an outlined danger pill",
      window.output_panel.btn_stop.objectName() == "danger"
      and window.output_panel.btn_stop._border.name() == RED
      and window.output_panel.btn_stop._bg.name() == BG_CARD,
      f"{window.output_panel.btn_stop._border.name()} {window.output_panel.btn_stop._bg.name()}")
check("Copy Command is secondary",
      window.output_panel.copy_button.objectName() == "secondary",
      window.output_panel.copy_button.objectName())

from PySide6.QtGui import QColor
from qtui.theme import DROP_WIDTH
from qtui.widgets import Combo

combos = window.findChildren(Combo)
check("every combo paints a drop-down arrow", len(combos) > 10, str(len(combos)))
strip = combos[0].grab().toImage()
region = strip.copy(strip.width() - DROP_WIDTH, 0, DROP_WIDTH, strip.height())
arrow = any(QColor(region.pixel(x, y)) == QColor(TEXT_PRIMARY)
            for x in range(region.width()) for y in range(region.height()))
check("the arrow is drawn in the drop-down strip", arrow, f"strip x {strip.width() - DROP_WIDTH}")

corner = window.notebook.cornerWidget()
check("tab dropdown sits in the corner", isinstance(corner, HoverButton))
menu = window.notebook.findChild(QMenu)
names = [action.text() for action in menu.actions()]
wanted = [window.notebook.tabText(i) for i in range(window.notebook.count())]
check("dropdown lists every tab", names == wanted, str(names))
menu.actions()[-1].trigger()
check("dropdown reaches a clipped tab", window.notebook.currentIndex() == window.notebook.count() - 1,
      str(window.notebook.currentIndex()))

# ---------- GUI settings ----------

# Full prose: docs/tests.md#gui-settings
from PySide6.QtWidgets import QPushButton
from qtui.theme import SCALE_CHOICES, THEMES, current_accent, lighten, saved_scale, saved_theme, scale_label

gear = window.generator_tab.gear_button
check("the gear replaces Reload in the Profiles header",
      gear.text() == "⚙" and gear in window.generator_tab.findChildren(QPushButton), gear.text())
check("the gear carries the settings tooltip",
      "GUI settings" in gear.toolTip(), gear.toolTip())
gear.click()
check("the gear opens the Settings tab",
      window.notebook.currentIndex() == window.notebook.indexOf(window.settings_tab),
      str(window.notebook.currentIndex()))
header_buttons = [b.text() for b in window.generator_tab.findChildren(QPushButton)]
check("the model-only Reload button is gone", "Reload" not in header_buttons, str(header_buttons))
check("the scale lives in the Settings tab, not the Output tab",
      not hasattr(window.output_panel, "scale_combo")
      and window.settings_tab.scale_combo is not None, "")

scale = window.settings_tab.scale_combo
labels = [scale.itemText(i) for i in range(scale.count())]
factors = [scale.itemData(i) for i in range(scale.count())]
check("the Settings tab lists the factors",
      labels == [label for factor, label in SCALE_CHOICES], str(labels))
check("each entry carries its factor",
      factors == [factor for factor, label in SCALE_CHOICES], str(factors))
check("the label is the factor", scale_label(2.0) == "2x" and scale_label(0.5) == "0.5x",
      f'{scale_label(2.0)} {scale_label(0.5)}')
check("the sizes step by quarters and stop at 2x",
      factors == [0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0], str(factors))
check("3x is not offered", 3.0 not in factors, str(factors))
check("the saved size is selected", scale.currentText() == scale_label(saved_scale()),
      scale.currentText())

scale.setCurrentIndex(scale.findData(2.0))
check("picking a size saves the factor",
      json.load(open(os.path.join(TMP, "settings.json"))).get("ui_scale") == 2.0,
      str(json.load(open(os.path.join(TMP, "settings.json"))).get("ui_scale")))
check("the saved factor reads back", saved_scale() == 2.0, str(saved_scale()))

second = MainWindow()
check("a new window selects the saved size",
      second.settings_tab.scale_combo.currentData() == 2.0
      and second.settings_tab.scale_combo.currentText() == "2x",
      second.settings_tab.scale_combo.currentText())
second.close()

theme_combo = window.settings_tab.theme_combo
check("the Settings tab offers Violet, Teal and Amber",
      [theme_combo.itemText(i) for i in range(theme_combo.count())] == list(THEMES),
      str([theme_combo.itemText(i) for i in range(theme_combo.count())]))
check("the saved theme is selected", theme_combo.currentText() == saved_theme(),
      theme_combo.currentText())
theme_combo.setCurrentText("Teal")
check("picking a theme saves it",
      json.load(open(os.path.join(TMP, "settings.json"))).get("theme") == "Teal",
      str(json.load(open(os.path.join(TMP, "settings.json"))).get("theme")))
check("picking a theme restyles the app",
      THEMES["Teal"][0] in app.styleSheet() and THEMES["Violet"][0] not in app.styleSheet(), "")
check("picking a theme recolours the primary pill",
      window.output_panel.btn_start._bg.name() == THEMES["Teal"][0],
      window.output_panel.btn_start._bg.name())
check("the running accent follows the theme", current_accent() == THEMES["Teal"][0],
      current_accent())
check("the primary pill lightens on hover",
      window.output_panel.btn_start._hover_bg.name() == lighten(THEMES["Teal"][0], 0.2)
      and window.output_panel.btn_start._hover_bg.name() != window.output_panel.btn_start._bg.name(),
      window.output_panel.btn_start._hover_bg.name())
check("the toast follows the theme", THEMES["Teal"][0] in window.toast.styleSheet(),
      window.toast.styleSheet()[:60])
teal_bar = window.notebook.tabBar()
teal_bar._hover_index = 0
teal_bar._t = 1.0
teal_pixels = teal_bar.grab().toImage()
check("the tab bar tints with the running accent",
      any(teal_pixels.pixelColor(x, y).green() > 40
          and teal_pixels.pixelColor(x, y).blue() > 40
          and teal_pixels.pixelColor(x, y).red() < 40
          for x in range(teal_pixels.width()) for y in range(teal_pixels.height())),
      "no teal-tinted pixel")
teal_bar._t = 0.0
teal_bar._hover_index = -1

third = MainWindow()
check("a new window opens with the saved theme",
      third.settings_tab.theme_combo.currentText() == "Teal",
      third.settings_tab.theme_combo.currentText())
third.close()
theme_combo.setCurrentText("Violet")
check("the theme can be switched back", saved_theme() == "Violet"
      and THEMES["Violet"][0] in app.styleSheet(), saved_theme())

# ---------- Reload App ----------

# Full prose: docs/tests.md#reload-app
import qtui.main_window as mw
reload_button = window.generator_tab.reload_app_button
check("Reload App is the only reload button in the header",
      reload_button.text() == "Reload App" and "Reload App" in header_buttons,
      str(header_buttons))
calls = []
real_execv, real_close = mw.os.execv, window.close
mw.os.execv = lambda executable, args: calls.append((executable, args))
window.close = lambda: None
try:
    window.reload_app()
finally:
    mw.os.execv, window.close = real_execv, real_close
check("Reload App restarts this entry with this Python",
      calls == [(sys.executable, [sys.executable, os.path.join(
          os.path.dirname(SRC), "sd-gui.py")])], str(calls))

# ---------- portability ----------

sources = {}
for name in sorted(os.listdir(os.path.join(SRC, "qtui"))):
    if name.endswith(".py"):
        sources[name] = open(os.path.join(SRC, "qtui", name)).read()
package = "\n".join(sources.values())
entry = open(os.path.join(os.path.dirname(SRC), "sd-gui.py")).read()
banned = ["DISPLAY", "WAYLAND", "zenity", "gi.repository", "tkinter"]
# Full prose: docs/tests.md#portability
hits = [word for word in banned if word in package + entry]
if "os.environ" in package:
    hits.append("os.environ")
check("no display-server branches", not hits, str(hits))
check("the entry applies the saved scale",
      "QT_SCALE_FACTOR" in entry and "saved_scale()" in entry,
      f'factor={"QT_SCALE_FACTOR" in entry} scale={"saved_scale()" in entry}')
check("native dialogs only", "QFileDialog" in package and "QFileDialog.getOpenFileName" in package)

# ---------- quit confirmation ----------
# Last, because closing the window stops the event loop the other checks run on.

QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Cancel)
window.runner.is_running = True
window.close()
check("closing keeps a running generation when the answer is Cancel",
      window.runner.is_running, str(window.runner.is_running))
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Ok)
window.close()
check("closing kills the generation when the answer is Ok", not window.runner.is_running,
      str(window.runner.is_running))

# ---------- report ----------

passed = sum(1 for _, ok, _ in results if ok)
failed = [(n, d) for n, ok, d in results if not ok]
print(f"{passed}/{len(results)} checks passed")

# Full prose: docs/tests.md#report
sys.stdout.flush()
sys.stderr.flush()
os._exit(0 if passed == len(results) else 1)
for name, detail in failed:
    print(f"FAIL: {name} -- {detail}")
