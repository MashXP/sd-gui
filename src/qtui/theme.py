"""The dark theme, expressed as a Qt style sheet, and the app's layout sizes."""

import settings_store

# ---------- palette ----------
BG_MAIN = "#0a0e17"
SIDEBAR_BG = "#0e1420"
BG_CARD = "#151d2c"
BG_INPUT = "#1e2838"
BORDER = "#2a3850"
TEXT_PRIMARY = "#eef2f9"
TEXT_SECONDARY = "#94a3b8"
ACCENT = "#a78bfa"
TEAL = "#2dd4bf"
BG_HOVER = "#2b3644"
SCROLLBAR_HANDLE = "#425373"
GREEN = "#10b981"
RED = "#f43f5e"
TERMINAL_BG = "#030712"
TERMINAL_FG = TEAL
THEMES = {"Violet": ("#a78bfa", "#2f2947"), "Teal": ("#2dd4bf", "#173a36"),
          "Amber": ("#fbbf24", "#3a2d16")}
DEFAULT_THEME = "Violet"
FONT_FAMILY = "'Inter', 'Segoe UI', sans-serif"
MONO_FAMILY = "'JetBrains Mono', 'Fira Code', monospace"

# ---------- layout sizes ----------
# The window's starting size, the same as the Tk app's geometry.
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 820
# Margins and gaps.
PANEL_MARGIN = 12    # the margin around a panel's content
INNER_MARGIN = 8     # the margin inside a section, a form, a scroll area, a path row
ROW_SPACING = 8      # the gap between a label and its field, and between row widgets
TIGHT_SPACING = 4    # the gap between a text box and its grip, and inside a LoRA group
SPLIT_HANDLE = 10    # the splitter handle between the form and the notebook
PANE_WIDTH = 640     # the starting width of each half of the window

# Full prose: docs/qtui.md#layout-sizes
BORDER_WIDTH = 1
CORNER_RADIUS = 8
CARD_RADIUS = 12
CHIP_RADIUS = 16
TITLE_ROOM = 26      # the band above a section's border where its title and checkbox sit
ARROW_SIZE = 4
HATCH_STEPS = (4, 8, 12)
HOVER_MS = 120
TOAST_FADE_MS = 120

# Form columns and boxes.
LABEL_WIDTH = 154    # the form's label column: the widest label fits it
LABEL2_WIDTH = 78    # the label in front of a paired row's second box
FIELD_WIDTH = 80     # the width of the box columns in a paired row
MIN_FIELD_WIDTH = 48  # the smallest a value box gets, before it grows with its text
MIN_COMBO_WIDTH = 90  # the smallest a picklist box gets
MIN_PATH_WIDTH = 120  # the smallest a path box gets; it fills the rest of its row
SMALL_BOX_WIDTH = 60  # a short number box: LoRA strength, brush size
SLIDER_WIDTH = 120   # every drag slider next to its value box
ICON_WIDTH = 26      # the small square buttons: "+", the tab menu button
PILL_WIDTH = 40      # the ">" of a path row: the glyph needs a wider box
DROP_WIDTH = 22      # the drop-down strip at the right edge of every combo
GRIP_HEIGHT = 14     # the strip under a resizable text box that the grip is drawn on
GRIP_BAR_WIDTH = 36  # the visible handle drawn across the middle of that strip
GRIP_BAR_HEIGHT = 4  # the handle's thickness

# Panels, previews and cards.
COMMAND_HEIGHT = 110      # the command preview box
NOTEBOOK_MIN_WIDTH = 470  # the tab bar wide enough to show all six tabs
FORM_MIN_WIDTH = 432      # the form column's minimum: widest row plus scroll bar
OUTPUT_PREVIEW_MAX = 520  # the Output tab's preview cap
CANVAS_MAX = 480          # the inpaint canvas frame
REF_THUMB = 48            # the preview cell in a reference row
GALLERY_THUMB = 220       # a gallery card's thumbnail width
THUMB_HEIGHT = 200        # a gallery card's thumbnail height
CARD_WIDTH = 240          # a gallery card
CARD_HEIGHT = 260         # a gallery card's height
CARD_SPACING = 10         # the gap between gallery cards
ART_SCROLL_HEIGHT = 96    # the Art Styles card: five rows and a scrollbar
CHIP_WIDTH = 420          # a Prompt Helper chip button
CHIP_PADDING = 34         # the padding a chip button adds around its text
HELP_BUTTON_WIDTH = 30    # the History tab's help button
MASK_NAME_WIDTH = 140     # the mask file name box
PREVIEW_SIZE = 400        # the reference preview window's picture
PREVIEW_PADDING = 10      # the padding around that picture
CAPTION_ROOM = 56         # the caption line and Close button under it

# Fonts the widgets draw with. Sizes are in points, so the GUI Scale factor scales them.
CHIP_FONT_SIZE = 9
TITLE_FONT_SIZE = 12

# Inpaint canvas swatch.
SWATCH_WIDTH = 28
SWATCH_HEIGHT = 24

# ---------- style sheet ----------
def style_sheet(name=DEFAULT_THEME):
    """Builds the application sheet for a theme: only the accent and its tint change."""
    accent, tint = THEMES.get(name, THEMES[DEFAULT_THEME])
    return f"""
QWidget {{
    background: transparent;
    color: {TEXT_PRIMARY};
    font-family: {FONT_FAMILY};
    font-size: 10pt;
    selection-background-color: {accent};
    selection-color: {TEXT_PRIMARY};
}}
QWidget#rootShell {{ background: {BG_MAIN}; }}
QWidget#sidebar {{ background: {BG_MAIN}; }}
QDialog, QMessageBox {{ background: {BG_MAIN}; }}
QMenu {{ background: {BG_MAIN}; }}
QToolTip {{ background: {BG_MAIN}; }}
QLabel {{ color: {TEXT_SECONDARY}; background: transparent; }}
QWidget#formRow {{ background: transparent; }}
QLabel#panelTitle {{ color: {TEXT_PRIMARY}; font-size: 14pt; font-weight: 600; }}
QLabel#caption {{ color: {TEXT_SECONDARY}; font-size: 9pt; }}
QFrame#card, QFrame#profileCard, QFrame#commandCard, QFrame#locationCard, QFrame#previewCard {{
    background: {BG_CARD};
    border: 1px solid {BORDER};
    border-radius: {CARD_RADIUS}px;
}}
QLabel#statusChip {{
    color: {accent};
    background: {tint};
    border: 1px solid {accent};
    border-radius: {CHIP_RADIUS}px;
    padding: 3px 12px;
    font-size: 9pt;
}}
QGroupBox {{
    background: {BG_CARD};
    border: 1px solid {BORDER};
    border-radius: {CARD_RADIUS}px;
    margin-top: {TITLE_ROOM}px;
    font-size: 11pt;
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {accent};
}}
QLineEdit, QComboBox, QSpinBox {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: {CORNER_RADIUS}px;
    padding: 5px 8px;
    color: {TEXT_PRIMARY};
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {{
    border: 2px solid {accent};
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: {DROP_WIDTH}px;
    border-left: 1px solid {BORDER};
}}
QComboBox QAbstractItemView {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: {CORNER_RADIUS}px;
    color: {TEXT_PRIMARY};
    selection-background-color: {accent};
    selection-color: {TEXT_PRIMARY};
}}
QPlainTextEdit, QTextEdit {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: {CORNER_RADIUS}px;
    color: {TEXT_PRIMARY};
}}
QPlainTextEdit#commandBox {{
    background: {TERMINAL_BG};
    color: {TEAL};
    font-family: {MONO_FAMILY};
    font-size: 9pt;
}}
QLabel#pathLink {{ color: {accent}; font-weight: 500; }}
QLabel#previewCard {{
    background: {BG_CARD};
    border: 1px solid {BORDER};
    border-radius: {CARD_RADIUS}px;
    color: {accent};
}}
QPushButton {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: {CORNER_RADIUS}px;
    padding: 6px 12px;
    font-size: 10pt;
    color: {TEXT_PRIMARY};
}}
QPushButton:hover {{ border: 1px solid {accent}; color: {accent}; }}
QPushButton:focus {{ border: 2px solid {accent}; }}
QPushButton:disabled {{ color: {TEXT_SECONDARY}; border: 1px solid {BORDER}; }}
QCheckBox, QRadioButton {{ color: {TEXT_PRIMARY}; spacing: {ROW_SPACING}px; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 15px; height: 15px; border-radius: 4px; }}
QCheckBox::indicator:checked {{ background: {accent}; border: 1px solid {BORDER}; }}
QCheckBox::indicator:unchecked {{ background: {BG_INPUT}; border: 1px solid {BORDER}; }}
QRadioButton::indicator:checked {{ background: {accent}; border: 1px solid {BORDER}; border-radius: 8px; }}
QRadioButton::indicator:unchecked {{ background: {BG_INPUT}; border: 1px solid {BORDER}; border-radius: 8px; }}
QScrollArea {{ background: transparent; border: none; }}
QGraphicsView {{ background: {BG_MAIN}; border: 1px solid {BORDER}; border-radius: {CORNER_RADIUS}px; }}
QScrollBar:vertical {{ background: {BG_MAIN}; width: 10px; }}
QScrollBar::handle:vertical {{ background: {SCROLLBAR_HANDLE}; border-radius: 5px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: {BG_MAIN}; height: 10px; }}
QScrollBar::handle:horizontal {{ background: {SCROLLBAR_HANDLE}; border-radius: 5px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QSlider::groove:horizontal {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    height: 6px;
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{ background: {accent}; border-radius: 3px; }}
QSlider::handle:horizontal {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    width: 12px;
    margin: -7px 0;
    border-radius: 5px;
}}
QSlider::handle:horizontal:hover {{ border: 1px solid {accent}; }}
QSlider::add-page:horizontal {{ background: transparent; }}
QTabWidget::pane {{ border: 1px solid {BORDER}; border-top: none; border-radius: 0 0 {CARD_RADIUS}px {CARD_RADIUS}px; }}
QTabBar::tab {{
    background: {SIDEBAR_BG};
    color: {TEXT_SECONDARY};
    font-size: 9pt;
    padding: 8px 10px;
    border: 1px solid {BORDER};
    border-bottom: none;
    border-radius: 6px 6px 0 0;
    margin: 0 2px;
}}
QTabBar::tab:selected {{ color: {accent}; background: {BG_CARD}; border-bottom: 2px solid {accent}; }}
QTableView, QTreeView {{
    background: {BG_CARD};
    border: 1px solid {BORDER};
    border-radius: {CORNER_RADIUS}px;
    color: {TEXT_PRIMARY};
    gridline-color: {BORDER};
}}
QHeaderView::section {{
    background: {BG_INPUT};
    color: {accent};
    border: 1px solid {BORDER};
    padding: 5px;
}}
QTableView::item:hover, QTreeView::item:hover {{ background: {BG_INPUT}; }}
QSplitter::handle {{ background: {BORDER}; }}
QSplitter::handle:hover {{ background: {accent}; }}
"""


TERMINAL_STYLE = f"background: {TERMINAL_BG}; color: {TERMINAL_FG}; border: 1px solid {BORDER}; border-radius: {CORNER_RADIUS}px;"
def toast_style(name=DEFAULT_THEME):
    """The toast pill's style, so its text colour follows the active theme."""
    accent, _ = THEMES.get(name, THEMES[DEFAULT_THEME])
    return f"background: {BG_INPUT}; border: 1px solid {BORDER}; color: {accent}; padding: 8px 15px; border-radius: {CARD_RADIUS}px;"

_CURRENT = DEFAULT_THEME

def apply(app, name=DEFAULT_THEME):
    """Installs a named theme on a QApplication and records it as the running theme."""
    global _CURRENT
    _CURRENT = name if name in THEMES else DEFAULT_THEME
    app.setStyleSheet(style_sheet(name))

def lighten(color, fraction):
    """Blends a hex colour toward white by fraction 0..1, for a hover fill that reads as a lift."""
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(round(c + (255 - c) * fraction) for c in (r, g, b))

def current_accent():
    """The accent of the running theme, for widgets that paint their own hover colours."""
    return THEMES[_CURRENT][0]

STYLE = style_sheet()

# ---------- GUI Scale ----------
# Full prose: docs/qtui.md#gui-scale
SCALE_CHOICES = ((0.5, "0.5x"), (0.75, "0.75x"), (1.0, "1x"), (1.25, "1.25x"),
                 (1.5, "1.5x"), (1.75, "1.75x"), (2.0, "2x"))
DEFAULT_SCALE = 1.0

def scale_label(factor):
    """The dropdown label for a factor: 1.0 is "1x", 0.5 is "0.5x"."""
    return f"{float(factor):g}x"

def saved_scale():
    """The GUI Scale factor saved in settings.json, 1x when nothing is stored. sd-gui.py puts it in QT_SCALE_FACTOR before Qt is built, so the app opens at the saved size; the app itself never touches the environment."""
    try:
        return float(settings_store.read_settings().get("ui_scale", DEFAULT_SCALE))
    except (TypeError, ValueError):
        return DEFAULT_SCALE

def saved_theme():
    """The saved theme name, falling back to Violet when missing or unknown."""
    name = settings_store.read_settings().get("theme", DEFAULT_THEME)
    return name if name in THEMES else DEFAULT_THEME
