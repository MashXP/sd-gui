"""The Inpaint tab: brush a mask on the img2img input image.

Prompt, model, steps and output settings stay in the Generator tab. This tab
owns only the mask image: it paints at the input image's full resolution,
keeps `state.mask` pointing at the PNG, and leaves the command builder to emit
`--mask`. Colour and opacity are display-only overlay aesthetics; the saved
mask stays a binary 0/255 PNG.
"""

import os

from PySide6.QtCore import QSignalBlocker, QPoint, QPointF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QColorDialog, QCheckBox, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel,
    QLineEdit, QRadioButton, QSlider, QVBoxLayout, QWidget,
)

from .state import WORKSPACE_DIR
from .theme import ACCENT, BG_CARD, BG_INPUT, BORDER, TEXT_PRIMARY, TEXT_SECONDARY
from .widgets import IMAGE_FILTER, LABEL_WIDTH, Form, HoverButton, path_inner, set_path_text

MASK_FILENAME = "inpaint_mask.png"
# The fixed display frame. The image is zoomed and panned inside it, and the mask
# itself is always kept at the image's full resolution.
CANVAS_MAX = 480


class Swatch(QLabel):
    """The clickable colour chip in front of the Color button, as Tk's swatch is."""

    clicked = Signal()

    def __init__(self, color, parent=None):
        super().__init__("", parent)
        self.setFixedSize(28, 24)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Mask overlay colour")
        self.set_color(color)

    def set_color(self, color):
        """Paints the chip with the overlay colour."""
        self.setStyleSheet(
            f"background: {color.name()}; border: 1px solid {BORDER}; border-radius: 4px;")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)



class MaskCanvas(QGraphicsView):
    """Qt's graphics view: the input image and the mask overlay are scene items, so
    zoom, pan and fit come from the framework. The wheel zooms under the cursor,
    Shift + wheel pans horizontally, Ctrl + wheel pans vertically, and reset_zoom
    fits the image back in the frame. Strokes are painted into the full-resolution
    mask, so the saved PNG is always the image's own size.

    Colour and opacity are display-only: the tint overlay is painted with the same
    stroke geometry, and the mask stays a binary 0/255 image.
    """

    changed = Signal()
    ZOOM_STEP = 1.25
    MIN_ZOOM = 0.1
    MAX_ZOOM = 8.0
    PAN_STEP = 40

    def __init__(self):
        super().__init__()
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.base = QImage()
        self.mask = QImage()
        self.cover = QPixmap()
        self.tint = QPixmap()
        self.base_item = None
        self.mask_item = None
        self.color = QColor("#ef4444")
        self.opacity = 43
        self.brush = 30
        self.tool = "brush"
        self.last = None
        self.zoom = 1.0
        # A fixed frame: the image is scaled inside it, so a small image is zoomed
        # up to be readable and a large one is scaled down to fit.
        self.setFixedSize(CANVAS_MAX, CANVAS_MAX)
        self.setBackgroundBrush(QColor("#111827"))
        self.setRenderHint(QPainter.Antialiasing, False)
        self.setRenderHint(QPainter.SmoothPixmapTransform, False)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setDragMode(QGraphicsView.NoDrag)

    def load(self, path):
        """Loads a full-resolution image, starts a blank mask of the same size, and
        fits the image into the frame."""
        source = QImage(path)
        self.scene.clear()
        self.base_item = self.mask_item = None
        if source.isNull():
            self.base = QImage()
            self.mask = QImage()
            self.cover = QPixmap()
            self.tint = QPixmap()
            self.changed.emit()
            return False
        self.base = source
        self.mask = QImage(source.width(), source.height(), QImage.Format_Grayscale8)
        self.mask.fill(QColor(0, 0, 0))
        # Two layers: the mask is the binary record that gets saved, the cover is the
        # same geometry as an alpha map, and the tint is the cover at the current
        # colour and opacity.
        self.cover = QPixmap(source.width(), source.height())
        self.cover.fill(Qt.transparent)
        self.tint = QPixmap(source.width(), source.height())
        self.tint.fill(Qt.transparent)
        # The view's scene rect is the image, not the frame: this is what makes the
        # fit, the centering and the pan range follow the loaded image.
        self.setSceneRect(0, 0, source.width(), source.height())
        self.base_item = self.scene.addPixmap(QPixmap.fromImage(source))
        self.mask_item = self.scene.addPixmap(self.tint)
        self.reset_zoom()
        self.changed.emit()
        return True

    def reset_zoom(self):
        """Fits the whole image in the frame and centres it."""
        self.resetTransform()
        if self.base.isNull():
            self.zoom = 1.0
            self.update()
            return
        view = self.viewport().size()
        fit = min(view.width() / self.base.width(), view.height() / self.base.height())
        self.zoom = max(self.MIN_ZOOM, min(self.MAX_ZOOM, fit))
        self.scale(self.zoom, self.zoom)
        self.centerOn(self.base.width() / 2, self.base.height() / 2)
        self.update()

    def zoom_by(self, factor):
        """Zooms by one wheel notch, clamped to the usable range. The transformation
        anchor keeps the point under the cursor in place."""
        target = max(self.MIN_ZOOM, min(self.MAX_ZOOM, self.zoom * factor))
        if target == self.zoom:
            return
        self.scale(target / self.zoom, target / self.zoom)
        self.zoom = target
        self.update()

    def pan_by(self, dx, dy):
        """Moves the view through its scrollbars. While the whole image fits the
        frame there is nothing to pan, so the keys do nothing."""
        bar = self.horizontalScrollBar()
        if bar.maximum() > bar.minimum():
            bar.setValue(bar.value() + dx)
        bar = self.verticalScrollBar()
        if bar.maximum() > bar.minimum():
            bar.setValue(bar.value() + dy)

    def wheelEvent(self, event):
        notch = event.angleDelta().y()
        if notch == 0:
            return
        if event.modifiers() & Qt.ShiftModifier:
            self.pan_by(-self.PAN_STEP if notch > 0 else self.PAN_STEP, 0)
        elif event.modifiers() & Qt.ControlModifier:
            self.pan_by(0, -self.PAN_STEP if notch > 0 else self.PAN_STEP)
        else:
            self.zoom_by(self.ZOOM_STEP if notch > 0 else 1 / self.ZOOM_STEP)
        event.accept()

    def stroke(self, start, end, erase):
        """One stroke: white on the mask for the brush, black for the eraser, and the
        same geometry on the cover. Overlapping strokes cannot darken the paint:
        repainting the same pixels is idempotent on both layers, because the tint is
        built from the coverage, not from the strokes."""
        if self.mask.isNull():
            return
        painter = QPainter(self.mask)
        self._draw(painter, start, end, QColor(0, 0, 0) if erase else QColor(255, 255, 255),
                   self.brush, QPainter.CompositionMode_SourceOver)
        painter.end()
        painter = QPainter(self.cover)
        self._draw(painter, start, end, QColor(255, 255, 255, 255), self.brush,
                   QPainter.CompositionMode_DestinationOut if erase
                   else QPainter.CompositionMode_SourceOver)
        painter.end()
        self.refresh_overlay()

    def _draw(self, painter, start, end, color, brush, mode):
        """Draws one stroke on a painter: a round-capped line for a drag, and a
        filled disc for a single click. Qt paints nothing for a zero-length line,
        so a click has to be drawn as a disc."""
        painter.setCompositionMode(mode)
        if start == end:
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawEllipse(QPointF(start), brush / 2, brush / 2)
        else:
            painter.setPen(QPen(color, brush, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(Qt.NoBrush)
            painter.drawLine(start, end)

    def refresh_overlay(self):
        """The tint is one flat layer: the current colour at the current opacity, cut
        to the cover. Applying the opacity to the whole coverage at once is what keeps
        a stroke from stacking alpha where its segments overlap. The mask is untouched,
        so the saved PNG does not change."""
        if self.cover.isNull():
            return
        color = QColor(self.color)
        color.setAlpha(int(self.opacity * 255 / 100))
        self.tint = QPixmap(self.cover.width(), self.cover.height())
        self.tint.fill(color)
        painter = QPainter(self.tint)
        # DestinationIn: keep the tint colour, set its alpha to cover alpha x opacity.
        painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        painter.drawPixmap(0, 0, self.cover)
        painter.end()
        self.mask_item.setPixmap(self.tint)
        self.viewport().update()

    def mousePressEvent(self, event):
        if self.mask.isNull() or event.button() not in (Qt.LeftButton, Qt.RightButton):
            return
        point = self._clamped(self.mapToScene(event.position().toPoint()))
        self.last = point
        self.stroke(point, point, event.button() == Qt.RightButton or self.tool == "eraser")
        self.changed.emit()

    def mouseMoveEvent(self, event):
        if self.last is None:
            return
        point = self._clamped(self.mapToScene(event.position().toPoint()))
        erase = event.buttons() & Qt.RightButton or self.tool == "eraser"
        self.stroke(self.last, point, erase)
        self.last = point

    def mouseReleaseEvent(self, event):
        if self.last is None:
            return
        self.last = None
        self.changed.emit()

    def _clamped(self, point):
        """Scene coordinates are image pixels, so no display scale is involved: the
        view's transform is the scale, and mapToScene undoes it."""
        x = max(0, min(self.base.width() - 1, int(point.x())))
        y = max(0, min(self.base.height() - 1, int(point.y())))
        return QPoint(x, y)

    def clear(self):
        if not self.mask.isNull():
            self.mask.fill(QColor(0, 0, 0))
            self.cover.fill(Qt.transparent)
            self.refresh_overlay()
            self.changed.emit()

    def save(self, path):
        return not self.mask.isNull() and self.mask.save(path)


class CompareView(QWidget):
    """Old on the left, new on the right, with a divider you drag: the same reveal as
    ComfyUI's Compare node. Slide the divider left to see more of the new image, right
    to see more of the old one. Both images are drawn in one frame, so they line up.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.old = QPixmap()
        self.new = QPixmap()
        self.fraction = 0.5
        self.dragging = False
        self.setFixedSize(CANVAS_MAX, CANVAS_MAX)
        self.setCursor(Qt.CrossCursor)

    def set_images(self, old, new):
        self.old = old
        self.new = new
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#111827"))
        if self.old.isNull() and self.new.isNull():
            painter.end()
            return
        old = self.old.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        new = self.new.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        painter.drawPixmap((self.width() - old.width()) // 2,
                           (self.height() - old.height()) // 2, old)
        # The divider is the clip: everything to its right shows the new image.
        split = int(self.fraction * self.width())
        painter.setClipRect(split, 0, self.width() - split, self.height())
        painter.drawPixmap((self.width() - new.width()) // 2,
                           (self.height() - new.height()) // 2, new)
        painter.setClipping(False)
        painter.setPen(QPen(QColor(ACCENT), 2))
        painter.drawLine(split, 0, split, self.height())
        painter.setPen(QPen(QColor(ACCENT), 1))
        painter.setBrush(QColor(BG_INPUT))
        painter.drawEllipse(QPointF(split, self.height() / 2), 7, 7)
        painter.end()

    def set_fraction(self, x):
        """The divider follows the pointer."""
        self.fraction = max(0.0, min(1.0, x / self.width()))
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = True
            self.set_fraction(event.position().x())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.dragging:
            self.set_fraction(event.position().x())

    def mouseReleaseEvent(self, event):
        self.dragging = False
        super().mouseReleaseEvent(event)


class InpaintTab(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.state = app.state
        self.source_path = None
        self.form = Form(self.state, self.app.refresh_command)
        self.canvas = MaskCanvas()
        self.canvas.changed.connect(self.save_mask)
        self.mask_status = "No input image"
        self.build_ui()
        self.state.watch("init_img", self.load_image)
        self.state.watch("brush_size", self.sync_size)
        self.sync_size()
        self.load_image()

    @property
    def mask_name(self):
        """The mask file the box names; the app's default when the box is empty."""
        return self.name_box.text().strip() or MASK_FILENAME

    @property
    def mask_path(self):
        return os.path.join(WORKSPACE_DIR, self.mask_name)

    def build_ui(self):
        header = QHBoxLayout()
        title = QLabel("Inpaint Mask")
        title.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 12pt; font-weight: bold;")
        header.addWidget(title)
        hint = QLabel("Brush the area to regenerate; pick Eraser or right-drag to remove. "
                      "Wheel zooms, Shift + wheel pans left/right, Ctrl + wheel pans up/down")
        hint.setStyleSheet(f"color: {TEXT_SECONDARY};")
        header.addWidget(hint)
        header.addStretch(1)

        # The mask is painted on the Generator tab's Input Image, so the picker is
        # here as well: both boxes write the same state field, and the main window
        # syncs them, so a pick in either tab fills the other.
        self.input_widget = self.form.path("init_img", "Select Input Image for Inpaint",
                                           IMAGE_FILTER, parent=self)
        input_label = QLabel("Input Image (-i)")
        input_label.setFixedWidth(LABEL_WIDTH)
        input_row = QHBoxLayout()
        input_row.setContentsMargins(0, 0, 0, 0)
        input_row.setSpacing(6)
        input_row.addWidget(input_label)
        input_row.addWidget(self.input_widget, 1)

        self.use_mask = QCheckBox("Use mask")
        self.use_mask.setChecked(self.state.mask_enabled)
        self.use_mask.toggled.connect(self.on_toggle)
        self.brush_button = QRadioButton("Brush")
        self.brush_button.setChecked(True)
        self.eraser_button = QRadioButton("Eraser")
        self.brush_button.clicked.connect(lambda: self.on_tool("brush"))
        self.eraser_button.clicked.connect(lambda: self.on_tool("eraser"))
        # The size is a text box (Tk's entry), not a spinbox: the theme styles a line
        # edit, and a spinbox's native arrows do not match the rest of the form.
        self.size_box = QLineEdit(self.state.brush_size)
        self.size_box.setFixedWidth(60)
        self.size_box.setAlignment(Qt.AlignCenter)
        self.size_box.textChanged.connect(self.on_size_text)
        # Brush size is a slider next to the box, like Opacity: the box is the exact
        # number, the slider is the drag, and both write the same value.
        self.size_slider = QSlider(Qt.Horizontal)
        self.size_slider.setRange(1, 200)
        self.size_slider.setValue(self.canvas.brush)
        self.size_slider.setFixedWidth(120)
        self.size_slider.setToolTip("Brush size")
        self.size_slider.valueChanged.connect(self.on_size_slider)
        clear_button = HoverButton("Clear")
        clear_button.clicked.connect(self.canvas.clear)
        # The canvas is zoomed and panned with the wheel, so the frame needs a way
        # back: Reset Zoom fits the whole image in the frame again.
        zoom_button = HoverButton("Reset Zoom")
        zoom_button.setToolTip("Fit the image in the frame")
        zoom_button.clicked.connect(self.canvas.reset_zoom)
        # The mask file name is editable: the auto-save on every stroke, the Save Mask
        # button and --mask all use the name in this box, so a mask you like can be
        # kept under its own name and picked again later.
        self.name_box = QLineEdit(MASK_FILENAME)
        self.name_box.setFixedWidth(140)
        self.name_box.setToolTip("Mask file name, in the workspace")
        self.name_box.textChanged.connect(self.on_name)
        save_button = HoverButton("Save Mask")
        save_button.setToolTip("Write the painted mask to the name in the box")
        save_button.clicked.connect(self.save_mask_named)
        # Compare mode: the input image on the left, the latest output on the right, and
        # a divider you drag to reveal one against the other, as ComfyUI's Compare node.
        self.compare = CompareView()
        self.compare.setVisible(False)
        self.compare_button = HoverButton("Compare")
        self.compare_button.setCheckable(True)
        self.compare_button.setToolTip("Input image against the latest output; drag the divider")
        self.compare_button.toggled.connect(self.on_compare)

        # The row is kept short enough for the pane: the buttons keep their text width
        # when the row fits, and a longer row squeezes them until the labels clip.
        tools = QHBoxLayout()
        tools.addWidget(self.use_mask)
        tools.addWidget(self.brush_button)
        tools.addWidget(self.eraser_button)
        tools.addWidget(QLabel("Size"))
        tools.addWidget(self.size_box)
        tools.addWidget(self.size_slider)
        tools.addWidget(clear_button)
        tools.addWidget(zoom_button)
        tools.addStretch(1)

        # The mask file group goes on its own row: the name box, Save Mask and Compare
        # together need more width than the tool row has left.
        mask_row = QHBoxLayout()
        mask_row.addWidget(QLabel("Mask"))
        mask_row.addWidget(self.name_box)
        mask_row.addWidget(save_button)
        mask_row.addWidget(self.compare_button)
        mask_row.addStretch(1)

        # Tk shows a colour chip, then a Color button; the pill stays a normal pill.
        self.swatch = Swatch(self.canvas.color)
        self.swatch.clicked.connect(self.choose_color)
        self.color_button = HoverButton("Color")
        self.color_button.clicked.connect(self.choose_color)
        # Opacity is a slider with its value next to it, as Tk's tk.Scale is.
        self.opacity_box = QSlider(Qt.Horizontal)
        self.opacity_box.setRange(0, 100)
        self.opacity_box.setValue(self.canvas.opacity)
        self.opacity_box.setFixedWidth(120)
        self.opacity_box.valueChanged.connect(self.on_opacity)
        self.opacity_label = QLabel(str(self.canvas.opacity))
        self.opacity_box.valueChanged.connect(
            lambda value: self.opacity_label.setText(str(value)))
        style_row = QHBoxLayout()
        style_row.addWidget(QLabel("Overlay"))
        style_row.addWidget(self.swatch)
        style_row.addWidget(self.color_button)
        style_row.addWidget(QLabel("Opacity"))
        style_row.addWidget(self.opacity_box)
        style_row.addWidget(self.opacity_label)
        style_row.addStretch(1)

        self.status = QLabel("No input image")
        self.status.setStyleSheet(f"color: {TEXT_SECONDARY};")

        layout = QVBoxLayout(self)
        layout.addLayout(header)
        layout.addLayout(input_row)
        row = QHBoxLayout()
        row.addWidget(self.canvas, 0, Qt.AlignTop | Qt.AlignHCenter)
        row.addWidget(self.compare, 0, Qt.AlignTop | Qt.AlignHCenter)
        layout.addLayout(row)
        layout.addLayout(tools)
        layout.addLayout(mask_row)
        layout.addLayout(style_row)
        layout.addWidget(self.status)
        # The canvas keeps its own size, so the leftover space goes below it.
        layout.addStretch(1)

    # ---------- image and mask state ----------

    def set_input_text(self, text):
        """Writes the inpaint Input Image box from state, without firing its signal,
        so the Generator tab's box can be synced from the same write."""
        inner = path_inner(self.input_widget)
        if inner:
            with QSignalBlocker(inner):
                set_path_text(inner, text)

    def load_image(self):
        """Loads the current Input Image. An unchanged path does not wipe a
        mask that is already drawn."""
        path = self.state.init_img.strip()
        full = path if os.path.isabs(path) else os.path.join(WORKSPACE_DIR, path) if path else None
        if full is not None and full == self.source_path:
            return
        self.source_path = full
        if full and os.path.isfile(full) and self.canvas.load(full):
            self.mask_status = (f"Mask: {self.mask_name} "
                                f"({self.canvas.base.width()}x{self.canvas.base.height()})")
            self.status.setText(self.mask_status)
            self.save_mask()
        else:
            self.mask_status = "Set an Input Image first."
            self.status.setText(self.mask_status)
            if self.state.mask_enabled:
                self.state.mask = ""
            self.app.refresh_command()

    def save_mask(self):
        """Writes the mask PNG and points state.mask at it, so the checkbox
        always has a valid --mask path behind it."""
        if self.canvas.mask.isNull():
            return
        self.canvas.save(self.mask_path)
        if self.state.mask_enabled:
            self.state.mask = self.mask_name
        self.app.refresh_command()

    def save_mask_named(self):
        """Save Mask writes the painted mask under the name in the box and says where it
        went. The box is the whole definition of the path, so this is the same write the
        auto-save does on every stroke."""
        self.save_mask()
        if not self.canvas.mask.isNull():
            self.status.setText(f"Saved {self.mask_name} "
                                f"({self.canvas.base.width()}x{self.canvas.base.height()})")

    def on_name(self, text):
        """The box names the mask file, so --mask follows it while Use mask is on."""
        if self.state.mask_enabled and not self.canvas.mask.isNull():
            self.state.mask = text.strip() or MASK_FILENAME
            self.app.refresh_command()

    def on_compare(self, on):
        """Compare mode swaps the canvas for the divider view: the image you painted on
        the left, the latest output on the right."""
        self.canvas.setVisible(not on)
        self.compare.setVisible(on)
        if not on:
            self.status.setText(self.mask_status)
            return
        output = self.app.output_panel.path
        full = (output if os.path.isabs(output)
                else os.path.join(WORKSPACE_DIR, output) if output else None)
        self.compare.set_images(QPixmap.fromImage(self.canvas.base),
                                QPixmap(full) if full and os.path.isfile(full) else QPixmap())
        self.status.setText("Input on the left, latest output on the right: drag the divider.")

    def on_toggle(self, on):
        self.state.mask_enabled = on
        self.state.mask = self.mask_name if (on and not self.canvas.mask.isNull()) else ""
        self.app.refresh_command()

    def on_tool(self, tool):
        self.canvas.tool = tool

    def on_size_text(self, text):
        """Keep the brush size a usable number: the box is free text, as Tk's entry is."""
        try:
            value = max(1, min(200, int(text.strip())))
        except ValueError:
            return
        self.canvas.brush = value
        self.state.brush_size = str(value)
        with QSignalBlocker(self.size_slider):
            self.size_slider.setValue(value)

    def on_size_slider(self, value):
        """Dragging the slider sets the brush size and writes the box next to it."""
        self.canvas.brush = value
        self.state.brush_size = str(value)
        with QSignalBlocker(self.size_box):
            self.size_box.setText(str(value))

    def sync_size(self):
        """A profile load writes state.brush_size: box, slider and canvas follow it."""
        try:
            value = max(1, min(200, int(self.state.brush_size.strip())))
        except ValueError:
            return
        self.canvas.brush = value
        with QSignalBlocker(self.size_box):
            self.size_box.setText(str(value))
        with QSignalBlocker(self.size_slider):
            self.size_slider.setValue(value)

    def on_opacity(self, value):
        self.canvas.opacity = value
        self.canvas.refresh_overlay()

    def paint_swatch(self):
        """The chip shows the overlay colour; the Color pill keeps its resting colours."""
        self.swatch.set_color(self.canvas.color)

    def choose_color(self):
        chosen = QColorDialog.getColor(self.canvas.color, self, "Mask Overlay Color")
        if chosen.isValid():
            self.canvas.color = chosen
            self.canvas.refresh_overlay()
            self.paint_swatch()
