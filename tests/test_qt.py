"""Headless checks for the PySide6 rewrite.

Run with QT_QPA_PLATFORM=offscreen; nothing pops up on screen. The suite works
in a throwaway workspace so it never touches the real profiles, output folder
or history database.
"""

import glob
import json
import os
import sys
import tempfile

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
sys.path.insert(0, SRC)

TMP = tempfile.mkdtemp(prefix="sdgui-qt-test-")
os.makedirs(os.path.join(TMP, "output"), exist_ok=True)
os.makedirs(os.path.join(TMP, "profiles"), exist_ok=True)
os.makedirs(os.path.join(TMP, "models"), exist_ok=True)
os.makedirs(os.path.join(TMP, "lora"), exist_ok=True)

# A stand-in for sd-cli: prints a seed line and exits, so the run lifecycle can
# be exercised without a real binary.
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
from qtui.tab_generator import GeneratorTab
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


def widgets_of(section_title, window):
    return window.generator_tab.sections[section_title].findChildren(type(window.output_panel.btn_start))


window = MainWindow()

# ---------- shell ----------

check("window title", window.windowTitle() == "SD-CLI Desktop Manager", window.windowTitle())
check("six notebook tabs", window.notebook.count() == 6,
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

from qtui.widgets import HoverButton, ICON_WIDTH

icons = [button for button in window.generator_tab.findChildren(HoverButton)
         if button.text() in ("+", ">", "x")]
check("row buttons are icon-sized and labelled by tooltip",
      all(button.maximumWidth() <= ICON_WIDTH and button.toolTip() for button in icons),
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
# Picklists are read-only in the Tk app, so the Qt boxes are picklists too: a click
# chooses from the list, and the box is wide enough to show the chosen value.
PICKLISTS = ("binary", "mode", "backend", "art_style", "aspect_ratio",
             "sampler", "scheduler", "lora_apply_mode", "cache")
picklist_ok = all(not combos[a].isEditable()
                  and combos[a].fontMetrics().horizontalAdvance(combos[a].currentText())
                  <= combos[a].width() - 22
                  for a in PICKLISTS)
check("picklists are read-only and show their value", picklist_ok,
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

# Picking an aspect ratio recomputes the width and height boxes from the megapixel
# budget; "Custom" leaves a manually typed size alone.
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

# ---------- fields hug their labels ----------

from PySide6.QtCore import QPoint
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QComboBox, QLineEdit, QSizePolicy, QWidget
from qtui.widgets import FIELD_WIDTH, LABEL_WIDTH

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
# The window is shown here so a hidden group really is hidden: in img_gen the video
# and audio reference groups are off, so their buttons must not answer clicks.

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

# Every pair# Each box has the width of its column, so every box on the form is the same size, and
# each label sits right in front of its box: the gap between a label's right edge and
# its box is the row's spacing.
tab = window.generator_tab
# Expand every section, so each row is laid out and measured for real.
for section in tab.sections.values():
    section.setChecked(True)
app.processEvents()
boxes = [(attr, widget.mapTo(tab, QPoint(0, 0)).x(), widget.width())
         for widget, attr, kind in window.generator_tab.form.bindings
         if widget.property("column") and widget.isVisible()]
# A box with a fixed width is a paired column box: exactly the column width. A box
# filling its row (picklist, long text value, path) is at least the column width.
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
by_attr = {attr: (x, width) for attr, x, width in boxes}
widest = {attr: max(QFontMetrics(w.font()).horizontalAdvance(w.itemText(i))
                    for i in range(w.count()))
          for w, attr, kind in tab.form.bindings if kind == "combo"}
check("picklists show their widest entry",
      all(by_attr[a][1] >= widest[a] + 20 for a in picklists),
      {a: (by_attr.get(a), widest[a]) for a in picklists})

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


# A column box grows with the row, so typing a long value must not widen the column
# and shift the pair next to it.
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
from qtui.widgets import MIN_PATH_WIDTH

path_rows = [(attr, widget, widget if isinstance(widget, (QLineEdit, QComboBox))
              else widget.findChild(QComboBox) or widget.findChild(QLineEdit))
             for widget, attr, kind in window.generator_tab.form.bindings if kind == "path"]
check("path boxes fill their rows",
      all(inner.width() >= MIN_PATH_WIDTH
          and container.sizePolicy().horizontalPolicy() == QSizePolicy.Ignored
          for attr, container, inner in path_rows),
      str([(attr, inner.width()) for attr, container, inner in path_rows[:5]]))

# ---------- art styles and chips ----------

helper = window.prompt_helper_tab
first_style = helper.art_grid.tags[0]
helper.apply_art_style(first_style)
check("art style selected", window.state.art_style == first_style, window.state.art_style)
check("style chip highlighted", helper.art_grid.buttons[first_style].text().startswith("✓"))
helper.apply_art_style(first_style)
check("style toggles off", window.state.art_style == "None", window.state.art_style)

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

window.db.clear()
window.db.add_entry("models/a.safetensors", "fox", "bad", 768, 768, "999",
                    "output/a.png", "sd-cli -p fox", 3.5, "img_gen", 20, 6.0, "euler")
window.db.add_entry("models/b.safetensors", "cat", "bad", 512, 512, "111",
                    "output/b.png", "sd-cli -p cat", 2.0, "img_gen", 12, 7.0, "dpm2")
window.history_tab.refresh_table()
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

window.state.record_history = True
window.set_record_history(False)
check("recording setting persists",
      json.load(open(os.path.join(TMP, "settings.json"))).get("record_history") is False)
window.set_record_history(True)

# ---------- inpaint canvas ----------

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel

canvas = window.inpaint_tab.canvas
source = os.path.join(TMP, "input.png")
image = QImage(900, 600, QImage.Format_RGB32)
image.fill(0xFF00FF00)
image.save(source)

window.state.init_img = "input.png"
window.state.notify("init_img")
check("canvas loaded", not canvas.mask.isNull() and canvas.base.width() == 900,
      f"{canvas.base.width()}x{canvas.base.height()}")
check("canvas scaled down", canvas.width() <= 480 and canvas.height() <= 320,
      f"{canvas.width()}x{canvas.height()}")

# Paint through real mouse events: press, drag, release. The mask PNG is written
# on release, which is what the running app does.
canvas.show()
QTest.mousePress(canvas, Qt.LeftButton, pos=QPoint(10, 10))
QTest.mouseMove(canvas, QPoint(40, 40))
QTest.mouseRelease(canvas, Qt.LeftButton, pos=QPoint(40, 40))
mask_png = os.path.join(TMP, "inpaint_mask.png")
check("mask png written", os.path.isfile(mask_png))
painted = QImage(mask_png)
check("mask is binary", painted.pixel(18, 18) & 0xFF == 255 and painted.pixel(500, 500) & 0xFF == 0,
      f"{painted.pixel(18, 18) & 0xFF},{painted.pixel(500, 500) & 0xFF}")

window.inpaint_tab.on_toggle(True)
check("mask flag", "--mask inpaint_mask.png" in command_of(window), command_of(window))
check("mask enabled state", window.state.mask_enabled is True)

canvas.tool = "eraser"
QTest.mousePress(canvas, Qt.LeftButton, pos=QPoint(10, 10))
QTest.mouseMove(canvas, QPoint(40, 40))
QTest.mouseRelease(canvas, Qt.LeftButton, pos=QPoint(40, 40))
painted = QImage(mask_png)
check("eraser clears", painted.pixel(18, 18) & 0xFF == 0, str(painted.pixel(18, 18) & 0xFF))
canvas.tool = "brush"

window.inpaint_tab.canvas.clear()
check("canvas clear button", QImage(mask_png).pixel(18, 18) & 0xFF == 0)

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
check("opacity is a slider", isinstance(tab.opacity_box, QSlider),
      tab.opacity_box.__class__.__name__)
tab.opacity_box.setValue(70)
check("slider sets opacity and its readout",
      canvas.opacity == 70 and tab.opacity_label.text() == "70",
      f"opacity={canvas.opacity} label={tab.opacity_label.text()}")
check("colour chip shows the overlay colour", isinstance(tab.swatch, Swatch)
      and tab.swatch.styleSheet().startswith("background:"), tab.swatch.styleSheet())

# ---------- gallery ----------

QImage(64, 64, QImage.Format_RGB32).save(os.path.join(TMP, "output", "one.png"))
QImage(64, 64, QImage.Format_RGB32).save(os.path.join(TMP, "output", "two.png"))
window.gallery_tab.refresh_gallery()
count = len(glob.glob(os.path.join(TMP, "output", "*.png")))
check("gallery cards", window.gallery_tab.grid.count() == count >= 2,
      f"grid={window.gallery_tab.grid.count()} files={count}")

# ---------- binary mode visibility ----------

window.state.binary = "sd-server"
window.generator_tab.update_layout_for_binary_mode()
check("server rows visible", all(not w.isHidden() for w in window.generator_tab.server_widgets))
check("cli output row hidden", all(w.isHidden() for w in window.generator_tab.cli_widgets))
window.state.binary = "sd-cli"
window.generator_tab.update_layout_for_binary_mode()
check("server rows hidden", all(w.isHidden() for w in window.generator_tab.server_widgets))
check("cli output row back", all(not w.isHidden() for w in window.generator_tab.cli_widgets))

# ---------- clipboard ----------

window.copy_command()
check("clipboard copy", app.clipboard().text() == shlex.join(build_command(window.state)),
      app.clipboard().text()[:60])

# ---------- toast ----------

window.show_toast("hello toast")
check("toast text", window.toast.text() == "hello toast", window.toast.text())
check("toast shown", not window.toast.isHidden())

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
check("output panel set", window.output_panel.path == "output/output_%03d.png", str(window.output_panel.path))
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
panel_layout = window.output_panel.layout()
widgets = [panel_layout.itemAt(i).widget() for i in range(panel_layout.count())
           if panel_layout.itemAt(i).widget()]
check("command sits under the location line, preview after it",
      widgets.index(window.output_panel.command) < widgets.index(window.output_panel.preview),
      str([w.objectName() or w.__class__.__name__ for w in widgets]))
check("status line sits above the preview",
      widgets.index(window.status_label) < widgets.index(window.output_panel.preview))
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
check("the handle is wide enough to grab", outer.handleWidth() == 8, str(outer.handleWidth()))
check("neither pane can be collapsed",
      not outer.isCollapsible(0) and not outer.isCollapsible(1))
outer.setSizes([500, 760])
app.processEvents()
# The handle width is taken out of the requested sizes, so the left pane lands a
# few pixels under 500.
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
from qtui.theme import ACCENT, BORDER, TEXT_PRIMARY
from qtui.widgets import AnimatedTabBar, HoverButton, mix

# A tight processEvents loop advances a QPropertyAnimation only a few
# milliseconds of its own clock, so the easing is checked by setting the
# animation's time directly. In the running window the event loop drives it.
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
check("blend at rest", mix("#1f2937", "#38bdf8", 0.0).name() == "#1f2937")
check("blend at hover", mix("#1f2937", "#38bdf8", 1.0).name() == "#38bdf8")
check("blend midway", mix("#000000", "#ffffff", 0.5).name() == "#7f7f7f")

bar = window.notebook.tabBar()
check("tab bar animates too", isinstance(bar, AnimatedTabBar))
bar._move(1.0)
bar._anim.setCurrentTime(140)
check("tab hover eases fully", bar.t == 1.0, f"t={bar.t:.2f}")
check("tab hover shows the accent", ACCENT in bar.styleSheet(), bar.styleSheet()[:70])
bar._move(0.0)
bar._anim.setCurrentTime(140)
check("tab leaving eases back", bar.t == 0.0, f"t={bar.t:.2f}")
check("tab at rest keeps the resting border", BORDER in bar.styleSheet())
check("tab hover changes colours only", "border-bottom: none" in bar.styleSheet(),
      bar.styleSheet()[:80])

from PySide6.QtGui import QColor
from qtui.widgets import Combo, DROP_WIDTH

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
check("dropdown reaches a clipped tab", window.notebook.currentIndex() == 5,
      str(window.notebook.currentIndex()))

# ---------- portability ----------

sources = {}
for name in sorted(os.listdir(os.path.join(SRC, "qtui"))):
    if name.endswith(".py"):
        sources[name] = open(os.path.join(SRC, "qtui", name)).read()
joined = "\n".join(sources.values()) + open(os.path.join(os.path.dirname(SRC), "sd-gui-qt.py")).read()
banned = ["DISPLAY", "WAYLAND", "zenity", "gi.repository", "tkinter", "os.environ"]
hits = [word for word in banned if word in joined]
check("no display-server branches", not hits, str(hits))
check("native dialogs only", "QFileDialog" in joined and "QFileDialog.getOpenFileName" in joined)

# ---------- report ----------

passed = sum(1 for _, ok, _ in results if ok)
failed = [(n, d) for n, ok, d in results if not ok]
print(f"{passed}/{len(results)} checks passed")

# Qt's QProcess notifier thread keeps the interpreter alive after the checks are
# done, so a plain script end leaves a spinning process on the machine. Exit hard.
sys.stdout.flush()
sys.stderr.flush()
os._exit(0 if passed == len(results) else 1)
for name, detail in failed:
    print(f"FAIL: {name} -- {detail}")
