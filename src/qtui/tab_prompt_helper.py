"""Prompt helper: art styles and tag chips that append to the prompt."""

from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

from art_styles import ART_STYLES

from .theme import ACCENT, BG_CARD, BG_INPUT, BORDER, TEXT_PRIMARY, TEXT_SECONDARY
from .widgets import Combo, DROP_WIDTH, HoverButton

# Chips wrap into rows that fit this width. The chip width is measured from the
# text, so the rows re-flow at build time and never overflow the pane. PySide6 has
# no built-in flow layout, and a custom QLayout subclass segfaults at shutdown, so
# the wrap is done with plain row layouts. 420 is what is left inside the card once
# the scroll bar and the card and scroll-area margins are taken off the pane.
CHIP_WIDTH = 420
# The Art Styles card is capped and scrolls: 77 styles wrap into 28 rows, and the
# full list pushes every tag category off the screen. 3 rows (28 px chips + 2 gaps of
# ROW_SPACING) is what stays on screen, and the rest scrolls inside the card.
ART_SCROLL_HEIGHT = 96
# The chip's padding (12px each side) and border, on top of the measured text.
CHIP_PADDING = 34
ROW_SPACING = 6


def chip_width(tag, metrics):
    return metrics.horizontalAdvance("+ " + tag) + CHIP_PADDING


def build_chip_rows(tags, metrics):
    """Pack chips into rows whose total width fits CHIP_WIDTH."""
    rows, current, used = [], [], 0
    for tag in tags:
        width = chip_width(tag, metrics)
        if current and used + ROW_SPACING + width > CHIP_WIDTH:
            rows.append(current)
            current, used = [], 0
        current.append((tag, width))
        used += (ROW_SPACING if used else 0) + width
    if current:
        rows.append(current)
    return rows

TAG_CATEGORIES = {
    "Aesthetic Tags": [
        "Photorealistic", "Cyberpunk", "3D Render", "Vector Art",
        "Dark Fantasy", "Surrealism", "Minimalist", "Steampunk",
    ],
    "Lighting & Atmosphere": [
        "Cinematic Lighting", "Volumetric Rays", "Golden Hour", "Moody Lighting",
        "Neon Glow", "Soft Studio Lighting", "Octane Render", "Ray Tracing",
        "Dramatic Shadows", "Bioluminescence", "Sunlight", "Rim Lighting",
    ],
    "Camera & Shot Composition": [
        "Close-up Portrait", "Wide Angle Shot", "85mm Lens", "Macro Lens",
        "Shallow Depth of Field", "Aerial Drone View", "Low Angle", "Bokeh Background",
        "Eye Level Shot", "Panoramic Shot",
    ],
    "Quality & Detail Enhancers": [
        "8k resolution", "Masterpiece", "Highly Detailed", "Sharp Focus",
        "Ultra-Detailed", "Flawless Texture", "Unreal Engine 5",
        "Professional Photography", "Trending on ArtStation",
    ],
}


class ChipGrid(QWidget):
    """One card of chips that wrap into rows fitting the pane."""

    def __init__(self, title, tags, on_click, is_art_style=False, scroll_height=None):
        super().__init__()
        self.tags = tags
        self.on_click = on_click
        self.is_art_style = is_art_style
        self.buttons = {}
        self.chip_scroll = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        title_label = QLabel(title)
        title_label.setStyleSheet(f"color: {ACCENT}; font-size: 12pt; font-weight: bold;")
        layout.addWidget(title_label)
        # The chips live in their own widget so the card can cap them: the title
        # stays put while a capped card scrolls its chips.
        chips = QWidget()
        chip_layout = QVBoxLayout(chips)
        chip_layout.setContentsMargins(0, 0, 0, 0)
        chip_layout.setSpacing(ROW_SPACING)
        # The chips render at 9pt, so the wrap is measured with that font.
        chip_font = QFont(self.font())
        chip_font.setPointSize(9)
        metrics = QFontMetrics(chip_font)
        for row in build_chip_rows(tags, metrics):
            line = QHBoxLayout()
            line.setSpacing(ROW_SPACING)
            for tag, width in row:
                button = HoverButton(f"+ {tag}")
                button.setFont(chip_font)
                button.set_colors(BG_INPUT, BG_CARD, BORDER, ACCENT, TEXT_PRIMARY, ACCENT)
                button.setFixedWidth(width)
                button.clicked.connect(lambda _, t=tag: on_click(t))
                line.addWidget(button)
                self.buttons[tag] = button
            line.addStretch(1)
            chip_layout.addLayout(line)
        if scroll_height:
            # The rows are measured to fit the pane, so only the height overflows.
            self.chip_scroll = QScrollArea()
            self.chip_scroll.setWidgetResizable(True)
            self.chip_scroll.setWidget(chips)
            self.chip_scroll.setFixedHeight(scroll_height)
            self.chip_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            layout.addWidget(self.chip_scroll)
        else:
            layout.addWidget(chips)

    def set_selected(self, selected):
        """Highlights the chosen art style chip, clears the others."""
        for tag, button in self.buttons.items():
            if self.is_art_style and tag == selected:
                button.setText(f"✓ {tag}")
                button.set_colors(ACCENT, "#5cd6fd", ACCENT, "#ffffff", "#ffffff", "#ffffff")
            else:
                button.setText(f"+ {tag}")
                button.set_colors(BG_INPUT, BG_CARD, BORDER, ACCENT, TEXT_PRIMARY, ACCENT)


class PromptHelperTab(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.state = app.state
        self.art_grid = None
        self.build_ui()

    def build_ui(self):
        title = QLabel("Prompt Tag Helper")
        title.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13pt; font-weight: bold;")
        hint = QLabel("Click any chip below to append to your active prompt")
        hint.setStyleSheet(f"color: {TEXT_SECONDARY};")
        header = QVBoxLayout()
        header.addWidget(title)
        header.addWidget(hint)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        host = QWidget()
        body = QVBoxLayout(host)

        art_row = QHBoxLayout()
        art_row.addWidget(QLabel("Art Styles"))
        self.combo_art_style = Combo()
        # The same box as the profile box: editable, so the popup is the compact
        # scrolling list and typing filters it, with the minimum width to show the
        # widest style name plus its arrow.
        self.combo_art_style.setEditable(True)
        style_names = ["None"] + [name for name, _, _ in ART_STYLES]
        metrics = QFontMetrics(self.combo_art_style.font())
        self.combo_art_style.setMinimumWidth(
            max(metrics.horizontalAdvance(name) for name in style_names) + DROP_WIDTH)
        self.combo_art_style.addItems(style_names)
        self.combo_art_style.setCurrentText(self.state.art_style)
        self.combo_art_style.currentTextChanged.connect(self.on_art_style)
        # Typing a fragment filters the list, and a fragment is not a style name, so
        # the box snaps back to the chosen style when the typed text is not one of them.
        self.combo_art_style.lineEdit().editingFinished.connect(
            lambda: self.combo_art_style.setCurrentText(self.state.art_style)
            if self.combo_art_style.currentText() not in style_names else None)
        art_row.addWidget(self.combo_art_style)
        art_row.addStretch(1)
        body.addLayout(art_row)

        self.art_grid = ChipGrid("Art Styles", [name for name, _, _ in ART_STYLES],
                                 self.apply_art_style, is_art_style=True,
                                 scroll_height=ART_SCROLL_HEIGHT)
        body.addWidget(self.art_grid)
        # Registered so a check can tell the capped card from the category cards.
        self.tag_grids = []
        for cat_name, tags in TAG_CATEGORIES.items():
            grid = ChipGrid(cat_name, tags, self.append_tag)
            self.tag_grids.append(grid)
            body.addWidget(grid)
        body.addStretch(1)

        scroll.setWidget(host)
        layout = QVBoxLayout(self)
        layout.addLayout(header)
        layout.addWidget(scroll)
        self.art_grid.set_selected(self.state.art_style)
        # The Generator form's Art Style combo writes the same field, so the helper's
        # combo and chips re-highlight when the style is picked there, as Tk's trace
        # on var_art_style does.
        self.state.watch("art_style", self.sync_art_style)

    def sync_art_style(self):
        """Follows an art_style write from anywhere: combo text and chip highlight."""
        with QSignalBlocker(self.combo_art_style):
            self.combo_art_style.setCurrentText(self.state.art_style)
        self.art_grid.set_selected(self.state.art_style)

    def on_art_style(self, name):
        self.state.art_style = name
        self.art_grid.set_selected(name)
        self.app.refresh_command()

    def apply_art_style(self, style_name):
        """Toggle the style; a second click on the selected chip clears it."""
        if self.state.art_style == style_name:
            self.state.art_style = "None"
            self.app.show_toast("Art style disabled")
        else:
            self.state.art_style = style_name
            self.app.show_toast(f"Selected art style: {style_name}")
        self.combo_art_style.setCurrentText(self.state.art_style)
        self.art_grid.set_selected(self.state.art_style)
        self.app.refresh_command()

    def append_tag(self, tag):
        current = self.state.prompt.strip()
        if not current:
            self.state.prompt = tag
        elif current.endswith(","):
            self.state.prompt = f"{current} {tag}"
        else:
            self.state.prompt = f"{current}, {tag}"
        self.app.generator_tab.sync_from_state()
        self.app.show_toast(f"Added tag: {tag}")
