"""Reusable Qt form widgets: collapsible sections, state-bound fields, the
animated pill button, and the native file dialog used by every path field."""

from PySide6.QtCore import QEvent, QPoint, QPointF, Property, QPropertyAnimation, QEasingCurve, QSignalBlocker, Qt, QSize
from PySide6.QtGui import QKeySequence, QColor, QFontMetrics, QPolygonF, QShortcut, QPainter, QPen, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QCompleter, QFileDialog, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QPlainTextEdit, QPushButton, QSizePolicy, QTabBar,
    QVBoxLayout, QWidget,
)

from .theme import ACCENT, BG_CARD, BG_INPUT, BORDER, TEXT_PRIMARY, TEXT_SECONDARY

# A value box is sized to the text it holds: the smallest width is this, and it
# grows with the value, so the box hugs its label and never clips a number.
MIN_FIELD_WIDTH = 48
MIN_COMBO_WIDTH = 90
# A path box is never pinned: its width is a minimum that grows with the path it
# holds, so it keeps filling the rest of its row like the Tk app's entry.
MIN_PATH_WIDTH = 120
# Path fields carry long model paths. Ignored horizontal policy means the layout
# ignores the widget's sizeHint (the width of the path text), so a long path cannot
# widen the form past the half-window, while the widget still grows into the row's
# leftover space down to its own minimum width.
FILL_POLICY = QSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
# The widest label in the form is "Reference Video Frames" at 151 px for this font.
LABEL_WIDTH = 154
# Paired rows put their boxes in two columns of this width, so every row's box
# starts at the same x, exactly like the Tk grid's sticky columns. The width is fixed:
# a long value scrolls inside the box, so a box never grows and the columns never shift.
FIELD_WIDTH = 80
# The label in front of the second box ("CFG", "Denoise", "Skip Layers"). It is one
# width for every row, so the second box starts at the same x across the whole form and
# sits right next to its label.
LABEL2_WIDTH = 78
# Small square buttons: the "+" of the LoRA and reference rows, the ">" of a path
# row. Same width so the rows line up.
ICON_WIDTH = 26
# The ">" glyph needs more than an icon width: text plus padding measures 31 px, so
# a 26 px box clips the character to a stub.
PILL_WIDTH = 32


IMAGE_FILTER = "Image Files (*.png *.jpg *.jpeg *.webp *.bmp);;All Files (*)"
MODEL_FILTER = "Model Files (*.safetensors *.gguf *.ckpt *.bin *.pt);;All Files (*)"
LORA_FILTER = "LoRA Files (*.safetensors *.gguf *.ckpt *.pt);;All Files (*)"
UPSCALE_FILTER = "ESRGAN Models (*.pth *.safetensors *.gguf *.ckpt);;All Files (*)"
VIDEO_FILTER = "Video Files (*.mp4 *.mkv *.webm *.avi);;All Files (*)"
AUDIO_FILTER = "Audio Files (*.wav *.mp3 *.flac);;All Files (*)"
FRAME_FILTER = "Frame Directory"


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
    """Size a line edit to the text it holds.

    The box hugs its value, so it sits right after its label and grows as the user
    types. Called on every text change and after sync(), where signals are blocked.
    fixed=True pins the width (a value field); fixed=False only raises the minimum,
    so a path field keeps filling the rest of its row.

    A box in an aligned column is skipped: its width is the column width, so typing
    must not resize it and shift the column next to it.
    """
    if edit.property("column"):
        return
    width = max(minimum, QFontMetrics(edit.font()).horizontalAdvance(edit.text()) + 16)
    if fixed:
        edit.setFixedWidth(width)
    else:
        edit.setMinimumWidth(width)


def fill_path(edit):
    """Make a line edit a path field: it fills the rest of its row.

    The box is as wide as the row allows and a long path scrolls inside it, exactly
    like the Tk app's fixed-width entry. Growing the box to the length of the path
    would push the form past the half-window, so the minimum stays fixed.

    Used by every path box (model, VAE, output, ControlNet, LoRA rows, reference rows).
    """
    edit.setSizePolicy(FILL_POLICY)
    edit.setMinimumWidth(MIN_PATH_WIDTH)
    return edit


def pair_field(widget):
    """Give a box the fixed width of a paired row's column.

    The width is the column's, not the text's: every box in the first column gets the
    same width, every box in the second the same, so the boxes line up across the form
    and typing a long value scrolls inside the box instead of pushing the column next
    to it.
    """
    widget.setProperty("column", True)
    widget.setFixedWidth(FIELD_WIDTH)
    return widget


def fill_column(widget):
    """Put a box in one of the two field columns of a paired row.

    Every paired row uses the same column widths, so the boxes in the first column
    share one x and the boxes in the second share another, the way the Tk grid's
    sticky columns do. Ignored horizontal policy makes the layout size the box by the
    column instead of by the text inside it, so typing a long value scrolls inside
    the box instead of widening the column and shifting the pair next to it, and the
    row never pushes the form past the half-window. The maximum is lifted as well: a
    value box is created pinned to its text width, and a pinned box cannot take the
    column's spare space, which leaves the row's extra space split to the ends.
    """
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
    """The text widget of a path row: the line edit itself, the combo, or the combo's
    internal line edit. Used by sync(), the preview thumbnails and the checks."""
    if isinstance(widget, (QLineEdit, QComboBox)):
        return widget
    return widget.findChild(QComboBox) or widget.findChild(QLineEdit)


def add_word_deletion(edit):
    """Gives a text box the word-delete keys the Tk app binds: Ctrl+Delete deletes the
    word in front of the cursor, Ctrl+BackSpace the word behind it. Qt's multi-line
    boxes have Ctrl+A/C/V/X built in, so only these two are missing. The shortcuts are
    scoped to the box, so they fire only while it has focus.
    """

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


class HoverButton(QPushButton):
    """The app's pill button, with an animated hover.

    A style sheet cannot animate, so this button paints itself: a
    QPropertyAnimation drives one 0..1 value and every colour (fill, border,
    text) is blended toward its hover version as that value moves.

    bg / fg are the resting colours, hover_bg / hover_fg the colours the button
    eases toward while the pointer is on it.
    """

    def __init__(self, text, bg="#1f2937", hover_bg="#2b3644", border="#374151",
                 hover_border="#38bdf8", fg="#f3f4f6", hover_fg="#38bdf8", parent=None):
        super().__init__(text, parent)
        self._bg = QColor(bg)
        self._hover_bg = QColor(hover_bg)
        self._border = QColor(border)
        self._hover_border = QColor(hover_border)
        self._fg = QColor(fg)
        self._hover_fg = QColor(hover_fg)
        self._t = 0.0
        self.setAttribute(Qt.WA_Hover, True)
        self.setCursor(Qt.PointingHandCursor)
        self._anim = QPropertyAnimation(self, b"t", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.InOutQuad)

    def get_t(self):
        """Reads the animation value; used by the QPropertyAnimation target."""
        return self._t

    def set_t(self, value):
        self._t = float(value)
        self.update()

    t = Property(float, fget=get_t, fset=set_t)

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

    def _move(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(target)
        self._anim.start()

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
            # A disabled pill keeps its resting fill and dims the label; the style
            # sheet's disabled rule cannot reach a widget that paints itself.
            border, fill, text = self._border, self._bg, QColor(TEXT_SECONDARY)
        painter.setPen(QPen(border, 1))
        painter.setBrush(fill)
        painter.drawRoundedRect(rect, 4, 4)
        painter.setPen(text)
        painter.drawText(rect, Qt.AlignCenter, self.text())
        painter.end()



class AnimatedTabBar(QTabBar):
    """A tab bar whose tabs ease into the hover colours.

    Tab colour can only come from a style sheet, and a style sheet cannot
    animate, so one eased 0..1 value is turned back into the hover rule and
    re-polished on every frame. The resting and selected colours stay in the
    application style sheet; this rule only covers the tab under the pointer.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._t = 0.0
        self.setCursor(Qt.PointingHandCursor)
        self._anim = QPropertyAnimation(self, b"t", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.InOutQuad)

    def get_t(self):
        """Reads the animation value; used by the QPropertyAnimation target."""
        return self._t

    def set_t(self, value):
        self._t = float(value)
        bg = mix(BG_INPUT, BG_CARD, self._t).name()
        border = mix(BORDER, ACCENT, self._t).name()
        text = mix(TEXT_SECONDARY, ACCENT, self._t).name()
        # Colours only, and the same border widths as the resting rule: a hover rule
        # that adds a border reflows the tab bar and makes the pane below flicker.
        self.setStyleSheet(
            f"QTabBar::tab:hover {{ background: {bg};"
            f" border: 1px solid {border}; border-bottom: none; color: {text}; }}"
        )

    t = Property(float, fget=get_t, fset=set_t)

    def _move(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(target)
        self._anim.start()

    def mouseMoveEvent(self, event):
        self._move(1.0 if self.tabAt(QPoint(event.position().toPoint())) >= 0 else 0.0)
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._move(0.0)
        super().leaveEvent(event)


# The drop-down strip at the right edge of every combo box. The style sheet gives
# it this width, and the arrow is painted inside it by Combo.
DROP_WIDTH = 22


class Combo(QComboBox):
    """A combo box with a visible drop-down arrow and live type-to-filter popups.

    A style sheet drop-down has no arrow image, so the triangle is painted here.
    It lights up in the accent colour while the pointer is on the box, the same
    cue as the animated pills. Typing in an editable box shows only the values
    containing what was typed, the same behaviour as Tk's filterable combobox, so
    a large model library does not need scrolling.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)

    def setEditable(self, editable):
        # The line edit only exists once the box is editable, so the completer has to
        # be installed here, not in the constructor.
        super().setEditable(editable)
        if editable and self.lineEdit():
            completer = QCompleter(self.model(), self.lineEdit())
            # Substring matching, so typing a fragment shows only the entries that
            # contain it, the same as Tk's KeyRelease rebuild of the values list.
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
        painter.setBrush(QColor(ACCENT) if self.underMouse() else QColor(TEXT_PRIMARY))
        painter.drawPolygon(QPolygonF([
            QPointF(mid_x - 4, mid_y - 4),
            QPointF(mid_x + 4, mid_y - 4),
            QPointF(mid_x, mid_y + 4),
        ]))
        painter.end()


def native_file(parent, title, pattern=IMAGE_FILTER):
    path, _ = QFileDialog.getOpenFileName(parent, title, "", pattern)
    return path


def native_directory(parent, title):
    return QFileDialog.getExistingDirectory(parent, title)


# Prompt boxes are resizable like the Tk app's: the strip under the box is a grip,
# the height is counted in text lines, and the dragged height is persisted.
MIN_LINES = 1
MAX_LINES = 16
DEFAULT_PROMPT_LINES = 3
DEFAULT_NEG_LINES = 2
GRIP_HEIGHT = 14


class GripStrip(QWidget):
    """The strip under a text box, the whole width, so the grip never has to be
    aimed at. Press and drag it to resize the box; double-click resets it. The
    hatch marks in the corner are the same as Tk's.
    """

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
        painter.setPen(QPen(QColor(TEXT_SECONDARY)))
        bottom = self.height() - 2
        for i in (4, 8, 12):
            painter.drawLine(self.width() - i, bottom, self.width(), bottom - i)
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
    """A text box with a drag-to-resize grip, the same behaviour as the Tk app's
    prompt box: press the strip under the box, drag vertically to change the height
    in text lines, double-click the strip to go back to the default height.
    on_height(lines, committed) fires on every change, with committed=True when a
    drag is released, so the chosen height can be persisted.
    """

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
        layout.setSpacing(2)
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
        # Reported directly, not through set_lines: a drag that lands on the
        # min/max clamp changes nothing, and that height still has to be persisted.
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
        self.layout_body.setContentsMargins(4, 4, 4, 4)
        self.layout_body.setSpacing(4)
        outer = QVBoxLayout(self)
        # Tight margins: every pixel here counts against the form column's width.
        outer.setContentsMargins(4, 4, 4, 6)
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
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        name = QLabel(label)
        name.setMinimumWidth(LABEL_WIDTH)
        layout.addWidget(name)
        layout.addWidget(widget)
        if extra is not None:
            layout.addWidget(extra)
        # The field keeps its own width, and the leftover space goes to the stretch
        # at the end, so the box stays next to its label.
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
            # A path field: the value is long, so the box takes the row's remaining
            # width and the picker button sits at the right edge.
            fill_path(widget)
        else:
            # The box follows its value: width = the text it holds, never below the
            # minimum, so a number is always fully visible next to its label.
            minimum = width or MIN_FIELD_WIDTH
            widget.setProperty("min_width", minimum)
            fit_text(widget, minimum)
            widget.textChanged.connect(lambda text, m=minimum: fit_text(widget, m))
        if placeholder:
            widget.setPlaceholderText(placeholder)
        widget.textChanged.connect(lambda text, a=attr: (setattr(self.state, a, text), self.changed_now(a)))
        if not bind:
            # The path container is the bound widget (kind "path"); binding its inner
            # edit as well makes sync() treat it as a value field and shrink it.
            return widget
        return self._bind(widget, attr, "text")

    def combo(self, attr, values, editable=True, width=None):
        widget = Combo()
        # Built the same way as the profile box: an editable box with its minimum
        # width set to the widest entry plus the arrow. The popup is the compact
        # list with a scrollbar, typing a fragment filters it, and the box hugs its
        # text in a fill=False row.
        widget.setEditable(True)
        widget.setSizePolicy(FILL_POLICY)
        metrics = QFontMetrics(widget.font())
        widest = max([metrics.horizontalAdvance(str(v)) for v in values] + [0])
        widget.setMinimumWidth(max(width or 0, MIN_COMBO_WIDTH, widest + DROP_WIDTH))
        widget.addItems([str(v) for v in values])
        widget.setCurrentText(str(getattr(self.state, attr)))
        widget.currentTextChanged.connect(lambda text, a=attr: (setattr(self.state, a, text), self.changed_now(a)))
        # Typing a fragment filters the list, and the fragment is also the text the
        # box holds. The value has to stay one of the entries, so the box snaps back
        # to the state's value when the typed text is not one of them.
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
        """A path box plus > that opens the OS's native picker.

        values is a callable such as the scanned model list. When it is given, the box
        is a combo, so the user picks a scanned file from the dropdown instead of
        typing a path, the way the Tk combobox works.
        """
        widget = QWidget()
        widget.setSizePolicy(FILL_POLICY)
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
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
        """Re-seeds every scanned-list dropdown after a workspace rescan, keeping the
        text the user has in the box. The Tk app does the same in refresh_lora_combos."""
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
                # The bound widget is the path container, except for a path row with
                # no picker button, where it is the line edit itself.
                inner = path_inner(widget)
                if inner:
                    blocker = QSignalBlocker(inner)
                    set_path_text(inner, str(value))
                    # A path box keeps filling its row; the width is not tied to the
                    # length of the restored path, so a long path never pushes the form.
                continue
            blocker = QSignalBlocker(widget)
            if kind == "check":
                widget.setChecked(bool(value))
            elif kind == "combo":
                widget.setCurrentText(str(value))
            else:
                widget.setText(str(value))
                # A value box is sized to its text, and the textChanged resize is
                # blocked here, so re-fit it after the value is written in.
                fit_text(widget, widget.property("min_width") or MIN_FIELD_WIDTH)
