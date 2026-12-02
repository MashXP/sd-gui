"""The dark theme, expressed as a Qt style sheet, and the app's layout sizes."""

import settings_store

# ---------- palette ----------
BG_MAIN = "#0b0f19"
BG_CARD = "#111827"
BG_INPUT = "#1f2937"
BORDER = "#374151"
TEXT_PRIMARY = "#f3f4f6"
TEXT_SECONDARY = "#9ca3af"
ACCENT = "#38bdf8"
GREEN = "#10b981"
RED = "#f43f5e"
TERMINAL_BG = "#030712"
TERMINAL_FG = "#40f063"

# ---------- layout sizes ----------
# The window's starting size, the same as the Tk app's geometry.
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 820
# Margins and gaps.
PANEL_MARGIN = 8    # the margin around a panel's content
INNER_MARGIN = 4    # the margin inside a section, a form, a scroll area, a path row
ROW_SPACING = 6     # the gap between a label and its field, and between row widgets
TIGHT_SPACING = 2   # the gap between a text box and its grip, and inside a LoRA group
SPLIT_HANDLE = 8    # the splitter handle between the form and the notebook
PANE_WIDTH = 640    # the starting width of each half of the window

# Full prose: docs/qtui.md#layout-sizes
BORDER_WIDTH = 1
CORNER_RADIUS = 4
ARROW_SIZE = 4
HATCH_STEPS = (4, 8, 12)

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
PILL_WIDTH = 32      # the ">" of a path row: the glyph needs a wider box
DROP_WIDTH = 22      # the drop-down strip at the right edge of every combo
GRIP_HEIGHT = 14     # the strip under a resizable text box that the grip is drawn on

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
STYLE = f"""
QWidget {{
    background: {BG_MAIN};
    color: {TEXT_PRIMARY};
    font-size: 10pt;
}}
QLabel {{ color: {TEXT_SECONDARY}; }}
QGroupBox {{
    background: {BG_CARD};
    border: 1px solid {BORDER};
    border-radius: 6px;
    margin-top: 22px;
    padding-top: 6px;
    font-weight: bold;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
    color: {ACCENT};
}}
QLineEdit, QComboBox, QSpinBox {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: 4px;
    padding: 4px 6px;
    color: {TEXT_PRIMARY};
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
    color: {TEXT_PRIMARY};
    selection-background-color: {ACCENT};
}}
QPlainTextEdit, QTextEdit {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: 4px;
    color: {TEXT_PRIMARY};
}}
QPushButton {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: 4px;
    padding: 5px 10px;
    color: {TEXT_PRIMARY};
}}
QPushButton:hover {{ border: 1px solid {ACCENT}; color: {ACCENT}; }}
QPushButton:disabled {{ color: {TEXT_SECONDARY}; border: 1px solid {BORDER}; }}
QCheckBox, QRadioButton {{ color: {TEXT_PRIMARY}; spacing: 6px; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 14px; height: 14px; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border: 1px solid {BORDER}; }}
QCheckBox::indicator:unchecked {{ background: {BG_INPUT}; border: 1px solid {BORDER}; }}
QRadioButton::indicator:checked {{ background: {ACCENT}; border: 1px solid {BORDER}; border-radius: 7px; }}
QRadioButton::indicator:unchecked {{ background: {BG_INPUT}; border: 1px solid {BORDER}; border-radius: 7px; }}
QScrollArea {{ background: {BG_MAIN}; border: none; }}
QGraphicsView {{ background: {BG_MAIN}; border: 1px solid {BORDER}; border-radius: 4px; }}
QScrollBar:vertical {{ background: {BG_MAIN}; width: 10px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 5px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: {BG_MAIN}; height: 10px; }}
QScrollBar::handle:horizontal {{ background: {BORDER}; border-radius: 5px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QSlider::groove:horizontal {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    height: 6px;
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 3px; }}
QSlider::handle:horizontal {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    width: 12px;
    margin: -7px 0;
    border-radius: 4px;
}}
QSlider::handle:horizontal:hover {{ border: 1px solid {ACCENT}; }}
QSlider::add-page:horizontal {{ background: {BG_MAIN}; }}
QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 4px; }}
QTabBar::tab {{
    background: {BG_INPUT};
    color: {TEXT_SECONDARY};
    font-size: 9pt;
    padding: 6px 4px;
    border: 1px solid {BORDER};
    border-bottom: none;
    margin: 0 3px;
}}
QTabBar::tab:selected {{ color: {ACCENT}; background: {BG_CARD}; }}
QTableView, QTreeView {{
    background: {BG_CARD};
    border: 1px solid {BORDER};
    color: {TEXT_PRIMARY};
    gridline-color: {BORDER};
}}
QHeaderView::section {{
    background: {BG_INPUT};
    color: {ACCENT};
    border: 1px solid {BORDER};
    padding: 4px;
}}
QSplitter::handle {{ background: {BORDER}; }}
QSplitter::handle:hover {{ background: {ACCENT}; }}
"""

TERMINAL_STYLE = f"background: {TERMINAL_BG}; color: {TERMINAL_FG}; border: 1px solid {BORDER};"
PREVIEW_STYLE = f"background: {BG_CARD}; border: 1px solid {BORDER}; color: {ACCENT};"
TOAST_STYLE = f"background: {BG_INPUT}; border: 1px solid {BORDER}; color: {ACCENT}; padding: 8px 15px; border-radius: 6px;"
COMMAND_STYLE = f"background: {BG_CARD}; border: 1px solid {BORDER}; color: {ACCENT};"

def apply(app):
    """Installs the theme on a QApplication."""
    app.setStyleSheet(STYLE)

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
