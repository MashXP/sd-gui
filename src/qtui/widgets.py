"""Reusable Qt form widgets: collapsible sections, state-bound fields, the animated pill button, and the native file dialog used by every path field."""

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, Property, QPropertyAnimation, QEasingCurve, QSignalBlocker, Qt
from PySide6.QtGui import QKeySequence, QColor, QFontMetrics, QPolygonF, QShortcut, QPainter, QPen, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QCompleter, QFileDialog, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QPlainTextEdit, QPushButton, QSizePolicy, QTabBar,
    QVBoxLayout, QWidget,
)

from .theme import (
    ARROW_SIZE, BG_HOVER, BG_INPUT, BORDER, BORDER_WIDTH,
    CORNER_RADIUS, DROP_WIDTH, FIELD_WIDTH, GRIP_BAR_HEIGHT, GRIP_BAR_WIDTH,
    GRIP_HEIGHT, HATCH_STEPS, HOVER_MS, INNER_MARGIN, LABEL_WIDTH, MIN_COMBO_WIDTH,
    MIN_FIELD_WIDTH, MIN_PATH_WIDTH, PILL_WIDTH, ROW_SPACING, TIGHT_SPACING,
    TEXT_PRIMARY, TEXT_SECONDARY, current_accent,
)

# Full prose: docs/qtui.md#widgets
FILL_POLICY = QSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

IMAGE_FILTER = "Image Files (*.png *.jpg *.jpeg *.webp *.bmp);;All Files (*)"
MODEL_FILTER = "Model Files (*.safetensors *.gguf *.ckpt *.bin *.pt);;All Files (*)"
LORA_FILTER = "LoRA Files (*.safetensors *.gguf *.ckpt *.pt);;All Files (*)"
UPSCALE_FILTER = "ESRGAN Models (*.pth *.safetensors *.gguf *.ckpt);;All Files (*)"
AUDIO_FILTER = "Audio Files (*.wav *.mp3 *.flac);;All Files (*)"

def mix(color_a, color_b, fraction):
    """Linear blend of two colours, alpha included. fraction is 0..1."""
    a, b = QColor(color_a), QColor(color_b)
    return QColor(
        int(a.red() + (b.red() - a.red()) * fraction),
        int(a.green() + (b.green() - a.green()) * fraction),
        int(a.blue() + (b.blue() - a.blue()) * fraction),
        int(a.alpha() + (b.alpha() - a.alpha()) * fraction),
    )

def fit_text(edit, minimum=MIN_FIELD_WIDTH, fixed=True):
    """Size a line edit to the text it holds."""
    if edit.property("column"):
        return
    width = max(minimum, QFontMetrics(edit.font()).horizontalAdvance(edit.text()) + 16)
    if fixed:
        edit.setFixedWidth(width)
    else:
        edit.setMinimumWidth(width)

def fill_path(edit):
    """Make a line edit a path field: it fills the rest of its row."""
    edit.setSizePolicy(FILL_POLICY)
    edit.setMinimumWidth(MIN_PATH_WIDTH)
    return edit

def pair_field(widget):
    """Give a box the fixed width of a paired row's column."""
    widget.setProperty("column", True)
    widget.setFixedWidth(FIELD_WIDTH)
    return widget

def fill_column(widget):
    """Put a box in one of the two field columns of a paired row."""
    widget.setProperty("column", True)
    widget.setSizePolicy(FILL_POLICY)
    widget.setMinimumWidth(FIELD_WIDTH)
    widget.setMaximumWidth(16777215)
    return widget

def set_path_text(widget, text):
    """Writes into a path box, whether it is a line edit or an editable combo."""
    if isinstance(widget, QComboBox):
        widget.setCurrentText(text)
    else:
        widget.setText(text)

def path_inner(widget):
    """The text widget of a path row: the line edit itself, the combo, or the combo's internal line edit. Used by sync(), the preview thumbnails and the checks."""
    if isinstance(widget, (QLineEdit, QComboBox)):
        return widget
    return widget.findChild(QComboBox) or widget.findChild(QLineEdit)

def add_word_deletion(edit):
    """Gives a text box the word-delete keys the Tk app binds: Ctrl+Delete deletes the word in front of the cursor, Ctrl+BackSpace the word behind it. Qt's multi-line boxes have Ctrl+A/C/V/X built in, so only these two are missing. The shortcuts are scoped to the box, so they fire only while it has focus."""

    def delete_word(direction):
        cursor = edit.textCursor()
        cursor.movePosition(direction, QTextCursor.KeepAnchor)
        cursor.removeSelectedText()

    forward = QShortcut(QKeySequence("Ctrl+Del"), edit,
                        lambda: delete_word(QTextCursor.MoveOperation.WordRight))
    forward.setContext(Qt.WidgetWithChildrenShortcut)
    backward = QShortcut(QKeySequence("Ctrl+Backspace"), edit,
                         lambda: delete_word(QTextCursor.MoveOperation.WordLeft))
    backward.setContext(Qt.WidgetWithChildrenShortcut)

class HoverEasing:
    """The eased 0..1 hover value shared by every animated widget: one animation setup, one pointer cursor, one `_move`, and the `get_t` the animation writes through the `t` property. Each widget's `set_t` paints with the value: buttons blend stored colours, the tab bar tints the hovered tab with the running accent."""

    def _init_hover(self):
        self._t = 0.0
        self.setCursor(Qt.PointingHandCursor)
        self._anim = QPropertyAnimation(self, b"t", self)
        self._anim.setDuration(HOVER_MS)
        self._anim.setEasingCurve(QEasingCurve.InOutQuad)

    def get_t(self):
        """Reads the animation value; used by the QPropertyAnimation target."""
        return self._t

    def _move(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(target)
        self._anim.start()

class HoverButton(QPushButton, HoverEasing):
    """The app's pill button, with an animated hover."""

    def __init__(self, text, bg=BG_INPUT, hover_bg=BG_HOVER, border=BORDER,
                 hover_border=None, fg=TEXT_PRIMARY, hover_fg=None, parent=None):
        super().__init__(text, parent)
        hover_border = hover_border or current_accent()
        hover_fg = hover_fg or current_accent()
        self._bg = QColor(bg)
        self._hover_bg = QColor(hover_bg)
        self._border = QColor(border)
        self._hover_border = QColor(hover_border)
        self._fg = QColor(fg)
        self._hover_fg = QColor(hover_fg)
        self.setAttribute(Qt.WA_Hover, True)
        self._init_hover()

    def set_t(self, value):
        self._t = float(value)
        self.update()

    t = Property(float, fget=HoverEasing.get_t, fset=set_t)

    def set_colors(self, bg, hover_bg, border, hover_border, fg, hover_fg):
        """Recolours the button, for example when a chip becomes selected."""
        self._bg, self._hover_bg = QColor(bg), QColor(hover_bg)
        self._border, self._hover_border = QColor(border), QColor(hover_border)
        self._fg, self._hover_fg = QColor(fg), QColor(hover_fg)
        self.update()

    def enterEvent(self, event):
        self._move(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._move(0.0)
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)
        if self.isEnabled():
            t = self._t
            border, fill, text = (mix(self._border, self._hover_border, t),
                                  mix(self._bg, self._hover_bg, t),
                                  mix(self._fg, self._hover_fg, t))
        else:
            border, fill, text = self._border, self._bg, QColor(TEXT_SECONDARY)
        painter.setPen(QPen(border, BORDER_WIDTH))
        painter.setBrush(fill)
        painter.drawRoundedRect(rect, CORNER_RADIUS, CORNER_RADIUS)
        painter.setPen(text)
        painter.drawText(rect, Qt.AlignCenter, self.text())
        painter.end()

class AnimatedTabBar(QTabBar, HoverEasing):
    """A tab bar whose tabs ease into the hover colours."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hover_index = -1
        self.setAttribute(Qt.WA_Hover, True)
        self.setMouseTracking(True)
        self._init_hover()

    def set_t(self, value):
        self._t = float(value)
        self.update()

    t = Property(float, fget=HoverEasing.get_t, fset=set_t)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._t <= 0 or self._hover_index < 0:
            return
        rect = self.tabRect(self._hover_index).adjusted(2, 2, -2, -1)
        tint = QColor(current_accent())
        tint.setAlphaF(0.28 * self._t)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(tint)
        painter.drawRoundedRect(rect, CORNER_RADIUS, CORNER_RADIUS)
        painter.end()

    def mouseMoveEvent(self, event):
        self._hover_index = self.tabAt(QPoint(event.position().toPoint()))
        self._move(1.0 if self._hover_index >= 0 else 0.0)
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._hover_index = -1
        self._move(0.0)
        super().leaveEvent(event)

class Combo(QComboBox):
    """A combo box with a visible drop-down arrow and live type-to-filter popups."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)

    def setEditable(self, editable):
        super().setEditable(editable)
        if editable and self.lineEdit():
            completer = QCompleter(self.model(), self.lineEdit())
            completer.setFilterMode(Qt.MatchContains)
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            completer.setCompletionMode(QCompleter.PopupCompletion)
            self.lineEdit().setCompleter(completer)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()
        mid_x = rect.right() - DROP_WIDTH // 2
        mid_y = rect.center().y()
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(current_accent()) if self.underMouse() else QColor(TEXT_PRIMARY))
        painter.drawPolygon(QPolygonF([
            QPointF(mid_x - ARROW_SIZE, mid_y - ARROW_SIZE),
            QPointF(mid_x + ARROW_SIZE, mid_y - ARROW_SIZE),
            QPointF(mid_x, mid_y + ARROW_SIZE),
        ]))
        painter.end()

def native_file(parent, title, pattern=IMAGE_FILTER):
    path, _ = QFileDialog.getOpenFileName(parent, title, "", pattern)
    return path

def native_directory(parent, title):
    return QFileDialog.getExistingDirectory(parent, title)

MIN_LINES = 1
MAX_LINES = 16
DEFAULT_PROMPT_LINES = 3
DEFAULT_NEG_LINES = 2

class GripStrip(QWidget):
    """The strip under a text box, the whole width, so the grip never has to be aimed at. Press and drag it to resize the box; double-click resets it. The hatch marks in the corner are the same as Tk's."""

    def __init__(self, on_press, on_move, on_release, on_reset, parent=None):
        super().__init__(parent)
        self.on_press = on_press
        self.on_move = on_move
        self.on_release = on_release
        self.on_reset = on_reset
        self.setFixedHeight(GRIP_HEIGHT)
        self.setCursor(Qt.SizeVerCursor)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()
        bar = QRect(rect.center().x() - GRIP_BAR_WIDTH // 2,
                    rect.center().y() - GRIP_BAR_HEIGHT // 2,
                    GRIP_BAR_WIDTH, GRIP_BAR_HEIGHT)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(BORDER))
        painter.drawRoundedRect(bar, GRIP_BAR_HEIGHT // 2, GRIP_BAR_HEIGHT // 2)
        painter.setPen(QPen(QColor(TEXT_SECONDARY)))
        bottom = rect.height() - TIGHT_SPACING
        for i in HATCH_STEPS:
            painter.drawLine(rect.width() - i, bottom, rect.width(), bottom - i)
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if event.type() == QEvent.MouseButtonDblClick:
                self.on_reset()
            else:
                self.on_press(event.globalPosition().y())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        self.on_move(event.globalPosition().y())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.on_release()
        super().mouseReleaseEvent(event)

class ResizableText(QWidget):
    """A text box with a drag-to-resize grip, the same behaviour as the Tk app's prompt box: press the strip under the box, drag vertically to change the height in text lines, double-click the strip to go back to the default height. on_height(lines, committed) fires on every change, with committed=True when a drag is released, so the chosen height can be persisted."""

    def __init__(self, lines, on_height=None, min_lines=MIN_LINES,
                 max_lines=MAX_LINES, parent=None):
        super().__init__(parent)
        self.min_lines = min_lines
        self.max_lines = max_lines
        self.default_lines = lines
        self.on_height = on_height
        self.lines = lines
        self._drag_start_y = None
        self._drag_start_lines = None
        self.text = QPlainTextEdit()
        self.grip = GripStrip(self._press, self._drag, self._release, self._reset, self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(TIGHT_SPACING)
        layout.addWidget(self.text)
        layout.addWidget(self.grip)
        self.apply_lines(lines)

    def line_height(self):
        """Pixels per text line, measured from the box's own font."""
        return QFontMetrics(self.text.font()).height()

    def extra_height(self):
        """The frame and document margins the box adds around its text lines."""
        return self.text.frameWidth() * 2 + int(self.text.document().documentMargin()) * 2

    def apply_lines(self, lines):
        """Sets the box height for a line count, clamped to the min/max range."""
        lines = max(self.min_lines, min(int(lines), self.max_lines))
        self.text.setFixedHeight(lines * self.line_height() + self.extra_height())
        self.lines = lines
        return lines

    def set_lines(self, lines, committed=False):
        """Applies a line count and reports it, only when the height changed."""
        lines = self.apply_lines(lines)
        if self.on_height:
            self.on_height(lines, committed)

    def _press(self, y):
        self._drag_start_y = y
        self._drag_start_lines = self.lines

    def _drag(self, y):
        if self._drag_start_lines is None:
            return
        delta = round((y - self._drag_start_y) / self.line_height())
        self.set_lines(self._drag_start_lines + delta)

    def _release(self):
        if self._drag_start_lines is None:
            return
        self._drag_start_y = None
        self._drag_start_lines = None
        if self.on_height:
            self.on_height(self.lines, True)

    def _reset(self):
        self.set_lines(self.default_lines, committed=True)

class Section(QGroupBox):
    """A checkable group whose body is shown only when expanded."""

    def __init__(self, title, parent=None):
        super().__init__(title, parent)
        self.setCheckable(True)
        self.setChecked(False)
        self.body = QWidget()
        self.layout_body = QVBoxLayout(self.body)
        self.layout_body.setContentsMargins(INNER_MARGIN, INNER_MARGIN, INNER_MARGIN, INNER_MARGIN)
        self.layout_body.setSpacing(INNER_MARGIN)
        outer = QVBoxLayout(self)
        # Tight margins: every pixel here counts against the form column's width.
        outer.setContentsMargins(INNER_MARGIN, INNER_MARGIN, INNER_MARGIN, ROW_SPACING)
        outer.addWidget(self.body)
        self.body.setVisible(False)
        self.toggled.connect(self.body.setVisible)

    def add(self, widget):
        self.layout_body.addWidget(widget)
        return widget

    def add_layout(self, layout):
        self.layout_body.addLayout(layout)
        return layout

    def row(self, label, widget, extra=None):
        row = QWidget()
        row.setObjectName("formRow")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(ROW_SPACING)
        name = QLabel(label)
        name.setMinimumWidth(LABEL_WIDTH)
        layout.addWidget(name)
        layout.addWidget(widget)
        if extra is not None:
            layout.addWidget(extra)
        layout.addStretch(1)
        self.layout_body.addWidget(row)
        return row

class Form:
    """Binds widgets to AppState attributes and refreshes them on profile load."""

    def __init__(self, state, changed):
        self.state = state
        self.changed = changed
        self.bindings = []
        self.path_combos = []

    def _bind(self, widget, attr, kind):
        self.bindings.append((widget, attr, kind))
        return widget

    def changed_now(self, attr=None):
        """Notifies watchers of the field, then refreshes the command preview."""
        if attr:
            self.state.notify(attr)
        if self.changed:
            self.changed()

    def line(self, attr, width=None, placeholder="", fill=False, bind=True):
        widget = QLineEdit()
        widget.setText(str(getattr(self.state, attr)))
        if fill:
            fill_path(widget)
        else:
            minimum = width or MIN_FIELD_WIDTH
            widget.setProperty("min_width", minimum)
            fit_text(widget, minimum)
            widget.textChanged.connect(lambda text, m=minimum: fit_text(widget, m))
        if placeholder:
            widget.setPlaceholderText(placeholder)
        widget.textChanged.connect(lambda text, a=attr: (setattr(self.state, a, text), self.changed_now(a)))
        if not bind:
            return widget
        return self._bind(widget, attr, "text")

    def combo(self, attr, values, editable=True, width=None):
        widget = Combo()
        widget.setEditable(True)
        widget.setSizePolicy(FILL_POLICY)
        metrics = QFontMetrics(widget.font())
        widest = max([metrics.horizontalAdvance(str(v)) for v in values] + [0])
        widget.setMinimumWidth(max(width or 0, MIN_COMBO_WIDTH, widest + DROP_WIDTH))
        widget.addItems([str(v) for v in values])
        widget.setCurrentText(str(getattr(self.state, attr)))
        widget.currentTextChanged.connect(lambda text, a=attr: (setattr(self.state, a, text), self.changed_now(a)))
        widget.lineEdit().editingFinished.connect(
            lambda a=attr: widget.setCurrentText(str(getattr(self.state, a)))
            if widget.currentText() not in [widget.itemText(i) for i in range(widget.count())]
            else None)
        return self._bind(widget, attr, "combo")

    def check(self, attr, text):
        widget = QCheckBox(text)
        widget.setChecked(bool(getattr(self.state, attr)))
        widget.toggled.connect(lambda on, a=attr: (setattr(self.state, a, on), self.changed_now(a)))
        return self._bind(widget, attr, "check")

    def path(self, attr, title, pattern=IMAGE_FILTER, directory=False, parent=None, values=None):
        """A path box plus > that opens the OS's native picker."""
        widget = QWidget()
        widget.setObjectName("formRow")
        widget.setSizePolicy(FILL_POLICY)
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(INNER_MARGIN)
        if values:
            inner = Combo()
            inner.setEditable(True)
            inner.setSizePolicy(FILL_POLICY)
            inner.setMinimumWidth(MIN_PATH_WIDTH)
            inner.addItems(values())
            inner.setCurrentText(str(getattr(self.state, attr)))
            inner.currentTextChanged.connect(lambda text, a=attr: (setattr(self.state, a, text), self.changed_now(a)))
            # Registered so a rescan can re-seed the dropdown without touching the text.
            self.path_combos.append((inner, values))
        else:
            inner = self.line(attr, fill=True, bind=False)
            inner.textChanged.connect(lambda text, a=attr: (setattr(self.state, a, text), self.changed_now(a)))
        layout.addWidget(inner, 1)
        button = HoverButton(">")
        button.setFixedWidth(PILL_WIDTH)
        # The icon is tiny, so the tooltip names what it opens.
        button.setToolTip(title)

        def browse():
            picked = native_directory(parent, title) if directory else native_file(parent, title, pattern)
            if picked:
                set_path_text(inner, self.state.relative_path(picked))

        button.clicked.connect(browse)
        layout.addWidget(button)
        return self._bind(widget, attr, "path")

    def refresh_paths(self):
        """Re-seeds every scanned-list dropdown after a workspace rescan, keeping the text the user has in the box. The Tk app does the same in refresh_lora_combos."""
        for combo, getter in self.path_combos:
            blocker = QSignalBlocker(combo)
            current = combo.currentText()
            combo.clear()
            combo.addItems(getter())
            combo.setCurrentText(current)

    def sync(self):
        """Refresh every widget from state after a profile or history load."""
        for widget, attr, kind in self.bindings:
            value = getattr(self.state, attr)
            if kind == "path":
                inner = path_inner(widget)
                if inner:
                    blocker = QSignalBlocker(inner)
                    set_path_text(inner, str(value))
                continue
            blocker = QSignalBlocker(widget)
            if kind == "check":
                widget.setChecked(bool(value))
            elif kind == "combo":
                widget.setCurrentText(str(value))
            else:
                widget.setText(str(value))
                fit_text(widget, widget.property("min_width") or MIN_FIELD_WIDTH)
