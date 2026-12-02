"""Output gallery: the thumbnail grid over the output folder."""

import glob
import os
import subprocess
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QGridLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

from .state import OUTPUT_DIR
from .theme import ACCENT, BG_CARD, BG_INPUT, BORDER, TEXT_PRIMARY, TEXT_SECONDARY
from .widgets import HoverButton

EXTENSIONS = ("*.png", "*.jpg", "*.jpeg", "*.webp", "*.mp4")
COLUMNS = 4
CARD_WIDTH = 240
THUMB_SIZE = 220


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
        self.setFixedSize(CARD_WIDTH, 260)
        self.setStyleSheet(f"background: {BG_CARD}; border: 1px solid {BORDER};")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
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
                thumb.setPixmap(pix.scaled(THUMB_SIZE, 200, Qt.KeepAspectRatio,
                                           Qt.SmoothTransformation))
                thumb.mousePressEvent = lambda event, p=path: open_external(p)
                layout.addWidget(thumb)
        caption = QLabel(name)
        caption.setStyleSheet(f"color: {TEXT_SECONDARY};")
        caption.setAlignment(Qt.AlignCenter)
        caption.setWordWrap(True)
        caption.setMaximumWidth(220)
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

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.grid_host)

        layout = QVBoxLayout(self)
        layout.addLayout(header)
        layout.addWidget(scroll)
        self.refresh_gallery()

    def open_output_folder(self):
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        open_external(OUTPUT_DIR)

    def refresh_gallery(self):
        """Rebuilds the grid, newest file first."""
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
        files = []
        for ext in EXTENSIONS:
            files.extend(glob.glob(os.path.join(OUTPUT_DIR, ext)))
        files.sort(key=os.path.getmtime, reverse=True)
        for index, path in enumerate(files):
            self.grid.addWidget(Card(path), index // COLUMNS, index % COLUMNS)
