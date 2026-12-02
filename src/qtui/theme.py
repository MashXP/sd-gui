"""The dark theme, expressed as a Qt style sheet.

The palette matches the Tk app. One style sheet on the application covers every
widget on every platform, so there is no per-OS styling branch.
"""

BG_MAIN = "#0b0f19"
BG_CARD = "#111827"
BG_INPUT = "#1f2937"
BORDER = "#374151"
FOCUS = "#38bdf8"
TEXT_PRIMARY = "#f3f4f6"
TEXT_SECONDARY = "#9ca3af"
ACCENT = "#38bdf8"
GREEN = "#10b981"
RED = "#f43f5e"
TERMINAL_BG = "#030712"
TERMINAL_FG = "#40f063"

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
    width: 22px;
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
QCheckBox::indicator:checked {{ background: {ACCENT}; border: 1px solid {ACCENT}; }}
QCheckBox::indicator:unchecked {{ background: {BG_INPUT}; border: 1px solid {BORDER}; }}
QRadioButton::indicator:checked {{ background: {ACCENT}; border: 1px solid {ACCENT}; border-radius: 7px; }}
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
