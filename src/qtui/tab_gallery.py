"""Output gallery: the thumbnail grid over the output folder."""

import glob
import os
import subprocess
import sys

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QGridLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

from .state import OUTPUT_DIR
from .theme import (
    ACCENT, BG_CARD, BG_INPUT, BORDER, CARD_HEIGHT, CARD_SPACING, CARD_WIDTH,
    GALLERY_THUMB, PANEL_MARGIN, TEXT_PRIMARY, TEXT_SECONDARY, THUMB_HEIGHT,
)
from .widgets import HoverButton

EXTENSIONS = ("*.png", "*.jpg", "*.jpeg", "*.webp", "*.mp4")

def columns_for(width):
    """How many cards fit side by side in a pane of this width. The grid fills the pane, so the number of columns follows its width: a fixed column count pushes the last cards past the right edge, which the pane cannot show."""
    return max(1, (width + CARD_SPACING) // (CARD_WIDTH + CARD_SPACING))

def open_external(path):
    """Opens a file with the platform's default handler."""
    if sys.platform.startswith("darwin"):
        subprocess.Popen(["open", path])
    elif os.name == "nt":
        os.startfile(path)
    else:
        subprocess.Popen(["xdg-open", path])

class Card(QWidget):
    """One gallery tile: thumbnail plus filename. A click opens the file."""

    def __init__(self, path):
        super().__init__()
        self.path = path
        self.setFixedSize(CARD_WIDTH, CARD_HEIGHT)
        self.setStyleSheet(f"background: {BG_CARD}; border: 1px solid {BORDER};")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN)
        name = os.path.basename(path)
        if path.lower().endswith(".mp4"):
            label = QLabel("VIDEO\n" + name)
            label.setStyleSheet(f"background: {BG_INPUT}; color: {ACCENT};")
            label.setAlignment(Qt.AlignCenter)
            layout.addWidget(label, 1)
        else:
            pix = QPixmap(path)
            if pix.isNull():
                label = QLabel("Image Error")
                label.setStyleSheet(f"color: {TEXT_SECONDARY};")
                label.setAlignment(Qt.AlignCenter)
                layout.addWidget(label, 1)
            else:
                thumb = QLabel()
                thumb.setAlignment(Qt.AlignCenter)
                thumb.setPixmap(pix.scaled(GALLERY_THUMB, THUMB_HEIGHT, Qt.KeepAspectRatio,
                                           Qt.SmoothTransformation))
                thumb.mousePressEvent = lambda event, p=path: open_external(p)
                layout.addWidget(thumb)
        caption = QLabel(name)
        caption.setStyleSheet(f"color: {TEXT_SECONDARY};")
        caption.setAlignment(Qt.AlignCenter)
        caption.setWordWrap(True)
        caption.setMaximumWidth(GALLERY_THUMB)
        layout.addWidget(caption)

class GalleryTab(QWidget):
    def __init__(self):
        super().__init__()
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        header = QHBoxLayout()
        title = QLabel("Generated Outputs")
        title.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13pt; font-weight: bold;")
        header.addWidget(title)
        header.addStretch(1)
        refresh = HoverButton("Refresh Gallery")
        refresh.clicked.connect(self.refresh_gallery)
        folder = HoverButton("Open Folder")
        folder.clicked.connect(self.open_output_folder)
        header.addWidget(folder)
        header.addWidget(refresh)

        scroll = self.scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.grid_host)
        # The grid re-wraps when the pane is resized, so the cards always fit.
        scroll.viewport().installEventFilter(self)

        layout = QVBoxLayout(self)
        layout.addLayout(header)
        layout.addWidget(scroll)
        self.cards = []
        self.refresh_gallery()

    def eventFilter(self, obj, event):
        if obj is self.scroll.viewport() and event.type() == QEvent.Resize:
            self.relayout()
        return super().eventFilter(obj, event)

    def clear_grid(self):
        """Removes every card from the grid and from the screen."""
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
        self.cards = []

    def relayout(self):
        """Places the cards in as many columns as the pane fits."""
        columns = columns_for(self.scroll.viewport().width())
        while self.grid.count():
            self.grid.takeAt(0)
        for index, card in enumerate(self.cards):
            self.grid.addWidget(card, index // columns, index % columns)

    def open_output_folder(self):
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        open_external(OUTPUT_DIR)

    def refresh_gallery(self):
        """Rebuilds the cards, newest file first."""
        self.clear_grid()
        files = []
        for ext in EXTENSIONS:
            files.extend(glob.glob(os.path.join(OUTPUT_DIR, ext)))
        files.sort(key=os.path.getmtime, reverse=True)
        self.cards = [Card(path) for path in files]
        self.relayout()
