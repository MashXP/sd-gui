"""The Inpaint tab: brush a mask on the img2img input image.

Prompt, model, steps and output settings stay in the Generator tab. This tab
owns only the mask image: it paints at the input image's full resolution,
keeps `state.mask` pointing at the PNG, and leaves the command builder to emit
`--mask`. Colour and opacity are display-only overlay aesthetics; the saved
mask stays a binary 0/255 PNG.
"""

import os

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QColorDialog, QCheckBox, QHBoxLayout, QLabel, QLineEdit, QRadioButton, QSlider,
    QVBoxLayout, QWidget,
)

from .state import WORKSPACE_DIR
from .theme import ACCENT, BG_CARD, BG_INPUT, BORDER, TEXT_PRIMARY, TEXT_SECONDARY
from .widgets import HoverButton

MASK_FILENAME = "inpaint_mask.png"
# The largest the canvas is drawn; the mask itself stays at full image resolution.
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



class MaskCanvas(QWidget):
    """Shows the input image with a translucent mask overlay. Left-drag paints
    with the selected tool, right-drag erases; the saved mask is a binary PNG."""

    changed = Signal()

    def __init__(self):
        super().__init__()
        self.base = QImage()
        self.mask = QImage()
        self.scale = 1.0
        self.color = QColor("#ef4444")
        self.opacity = 43
        self.brush = 30
        self.tool = "brush"
        self.last = None
        # Placeholder square until an image is loaded; load() resizes it to the
        # scaled image.
        self.setFixedSize(CANVAS_MAX, CANVAS_MAX)
        self.setStyleSheet("background: #111827;")

    def load(self, path):
        """Loads a full-resolution image and starts a blank mask of the same size."""
        source = QImage(path)
        if source.isNull():
            self.base = QImage()
            self.mask = QImage()
            self.changed.emit()
            return False
        self.base = source
        self.mask = QImage(source.width(), source.height(), QImage.Format_Grayscale8)
        self.mask.fill(QColor(0, 0, 0))
        self.scale = min(1.0, CANVAS_MAX / source.width(), CANVAS_MAX / source.height())
        size = QSize(max(1, int(source.width() * self.scale)),
                     max(1, int(source.height() * self.scale)))
        self.setFixedSize(size)
        self.update()
        self.changed.emit()
        return True

    def overlay(self):
        """The painted part of the mask tinted with the chosen colour at the
        chosen opacity, sized for the display canvas."""
        if self.mask.isNull() or self.opacity <= 0:
            return QImage()
        display = QImage(self.size(), QImage.Format_ARGB32)
        display.fill(QColor(0, 0, 0, 0))
        tint = QColor(self.color)
        tint.setAlpha(int(self.opacity * 255 / 100))
        rgba = tint.rgba()
        scaled = self.mask.scaled(self.size(), Qt.IgnoreAspectRatio, Qt.FastTransformation)
        for y in range(scaled.height()):
            for x in range(scaled.width()):
                if scaled.pixel(x, y) & 0xFF:
                    display.setPixel(x, y, rgba)
        return display

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.base.isNull():
            # Placeholder box so the tab keeps its shape before an image is loaded.
            painter.setPen(QPen(QColor(BORDER), 1, Qt.DashLine))
            painter.drawRect(self.rect().adjusted(1, 1, -1, -1))
            painter.setPen(QColor(TEXT_SECONDARY))
            painter.drawText(self.rect(), Qt.AlignCenter,
                             "No input image loaded")
        else:
            painter.drawImage(self.rect(), self.base)
            overlay = self.overlay()
            if not overlay.isNull():
                painter.drawImage(0, 0, overlay)
        painter.end()

    def stroke(self, start, end, erase):
        if self.mask.isNull():
            return
        painter = QPainter(self.mask)
        colour = QColor(0, 0, 0) if erase else QColor(255, 255, 255)
        painter.setPen(QPen(colour, self.brush, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.drawLine(start, end)
        painter.end()
        self.update()

    def mousePressEvent(self, event):
        if self.mask.isNull():
            return
        point = self._clamped(event.position().toPoint())
        self.last = point
        self.stroke(point, point, event.button() == Qt.RightButton or self.tool == "eraser")
        self.changed.emit()

    def mouseMoveEvent(self, event):
        if self.last is None:
            return
        point = self._clamped(event.position().toPoint())
        erase = event.buttons() & Qt.RightButton or self.tool == "eraser"
        self.stroke(self.last, point, erase)
        self.last = point

    def mouseReleaseEvent(self, event):
        if self.last is None:
            return
        self.last = None
        self.changed.emit()

    def _clamped(self, point):
        x = max(0, min(self.base.width() - 1, int(point.x() / self.scale)))
        y = max(0, min(self.base.height() - 1, int(point.y() / self.scale)))
        return QPoint(x, y)

    def clear(self):
        if not self.mask.isNull():
            self.mask.fill(QColor(0, 0, 0))
            self.update()
            self.changed.emit()

    def save(self, path):
        return not self.mask.isNull() and self.mask.save(path)


class InpaintTab(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.state = app.state
        self.source_path = None
        self.canvas = MaskCanvas()
        self.canvas.changed.connect(self.save_mask)
        self.build_ui()
        self.state.watch("init_img", self.load_image)
        self.load_image()

    @property
    def mask_path(self):
        return os.path.join(WORKSPACE_DIR, MASK_FILENAME)

    def build_ui(self):
        header = QHBoxLayout()
        title = QLabel("Inpaint Mask")
        title.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 12pt; font-weight: bold;")
        header.addWidget(title)
        hint = QLabel("Brush the area to regenerate; pick Eraser or right-drag to remove")
        hint.setStyleSheet(f"color: {TEXT_SECONDARY};")
        header.addWidget(hint)
        header.addStretch(1)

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
        clear_button = HoverButton("Clear")
        clear_button.clicked.connect(self.canvas.clear)

        tools = QHBoxLayout()
        tools.addWidget(self.use_mask)
        tools.addWidget(self.brush_button)
        tools.addWidget(self.eraser_button)
        tools.addWidget(QLabel("Size"))
        tools.addWidget(self.size_box)
        tools.addWidget(clear_button)
        tools.addStretch(1)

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
        row = QHBoxLayout()
        row.addWidget(self.canvas, 0, Qt.AlignTop | Qt.AlignHCenter)
        layout.addLayout(row)
        layout.addLayout(tools)
        layout.addLayout(style_row)
        layout.addWidget(self.status)
        # The canvas keeps its own size, so the leftover space goes below it.
        layout.addStretch(1)

    # ---------- image and mask state ----------

    def load_image(self):
        """Loads the current Input Image. An unchanged path does not wipe a
        mask that is already drawn."""
        path = self.state.init_img.strip()
        full = path if os.path.isabs(path) else os.path.join(WORKSPACE_DIR, path) if path else None
        if full is not None and full == self.source_path:
            return
        self.source_path = full
        if full and os.path.isfile(full) and self.canvas.load(full):
            self.status.setText(f"Mask: {MASK_FILENAME} "
                                f"({self.canvas.base.width()}x{self.canvas.base.height()})")
            self.save_mask()
        else:
            self.status.setText("Set an Input Image in the Generator tab first.")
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
            self.state.mask = MASK_FILENAME
        self.app.refresh_command()

    def on_toggle(self, on):
        self.state.mask_enabled = on
        self.state.mask = MASK_FILENAME if (on and not self.canvas.mask.isNull()) else ""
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

    def on_opacity(self, value):
        self.canvas.opacity = value
        self.canvas.update()

    def paint_swatch(self):
        """The chip shows the overlay colour; the Color pill keeps its resting colours."""
        self.swatch.set_color(self.canvas.color)

    def choose_color(self):
        chosen = QColorDialog.getColor(self.canvas.color, self, "Mask Overlay Color")
        if chosen.isValid():
            self.canvas.color = chosen
            self.canvas.update()
            self.paint_swatch()
