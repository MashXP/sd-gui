"""Settings tab: GUI Scale and the accent theme, the two appearance controls."""

import settings_store

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from .theme import PANEL_MARGIN, ROW_SPACING, SCALE_CHOICES, THEMES, saved_scale, saved_theme, scale_label
from .widgets import Combo, Section

# Full prose: docs/qtui.md#tab_settings
class SettingsTab(QWidget):
    """A dedicated tab for the two appearance settings, instead of a gear menu."""

    def __init__(self, app):
        super().__init__()
        self.app = app
        layout = QVBoxLayout(self)
        layout.setContentsMargins(PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN)
        layout.setSpacing(ROW_SPACING)
        title = QLabel("Settings")
        title.setObjectName("panelTitle")
        layout.addWidget(title)
        note = QLabel("Appearance and scaling for the whole app.")
        note.setObjectName("caption")
        layout.addWidget(note)

        appearance = Section("Appearance")
        appearance.setChecked(True)
        self.scale_combo = Combo()
        for factor, label in SCALE_CHOICES:
            self.scale_combo.addItem(label, factor)
        index = self.scale_combo.findText(scale_label(saved_scale()))
        if index >= 0:
            self.scale_combo.setCurrentIndex(index)
        self.scale_combo.setToolTip("The size applies at the next launch")
        self.scale_combo.currentIndexChanged.connect(self.save_scale)
        appearance.row("GUI Scale", self.scale_combo)

        self.theme_combo = Combo()
        self.theme_combo.addItems(list(THEMES))
        self.theme_combo.setCurrentText(saved_theme())
        self.theme_combo.currentTextChanged.connect(self.save_theme)
        appearance.row("Theme", self.theme_combo)
        layout.addWidget(appearance)

        hint = QLabel("GUI Scale takes effect at the next launch; the theme applies immediately.")
        hint.setObjectName("caption")
        layout.addWidget(hint)
        layout.addStretch(1)

    def save_scale(self):
        """Saves the picked factor for the next launch."""
        settings_store.write_setting("ui_scale", self.scale_combo.currentData())

    def save_theme(self, name):
        """Saves the theme and applies it to the running app."""
        settings_store.write_setting("theme", name)
        self.app.apply_theme(name)
