"""Execution history: the paginated table over the SQLite history database.

Row selection is the table's own selection model, so drag multi-select,
Shift+Click range and Ctrl+Click toggle are Qt's built-in behaviour; the
Tk checkbox column and its hand-rolled drag logic are not needed.
"""

import shlex

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QHBoxLayout, QLabel, QMessageBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .theme import ACCENT, BG_CARD, BG_INPUT, BORDER, GREEN, TEXT_SECONDARY
from .widgets import HoverButton

PER_PAGE = 20
COLUMNS = ("ID", "Timestamp", "Mode", "Prompt", "Size", "Seed",
           "Steps", "CFG", "Time", "Sampler", "Output File")
WIDTHS = (40, 140, 70, 320, 70, 100, 50, 50, 60, 90, 180)
# The columns Ctrl+C copies: Prompt and Seed, the same two Tk's binding gates on.
COPY_COLUMNS = (COLUMNS.index("Prompt"), COLUMNS.index("Seed"))


class HistoryTab(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.db = app.db
        self.page = 1
        self.total_pages = 1
        self.rows = []
        self.build_ui()
        self.refresh_table()

    def build_ui(self):
        header = QHBoxLayout()
        title = QLabel("Execution History Log")
        title.setStyleSheet("font-size: 13pt; font-weight: bold;")
        header.addWidget(title)
        help_button = HoverButton("?")
        help_button.setFixedWidth(30)
        help_button.clicked.connect(self.show_help)
        header.addWidget(help_button)
        header.addStretch(1)

        self.btn_record = HoverButton("● Recording")
        self.btn_record.clicked.connect(self.toggle_recording)
        self.paint_record()
        header.addWidget(self.btn_record)
        delete_button = HoverButton("Delete Selected")
        delete_button.clicked.connect(self.delete_selected)
        header.addWidget(delete_button)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        for index, name in enumerate(COLUMNS):
            self.table.setColumnWidth(index, WIDTHS[index])
        self.table.setRowCount(0)
        self.table.itemDoubleClicked.connect(self.on_double_click)

        nav = QHBoxLayout()
        self.btn_prev = HoverButton("◀ Prev")
        self.btn_prev.clicked.connect(self.prev_page)
        nav.addWidget(self.btn_prev)
        self.lbl_page = QLabel("Page 1/1")
        nav.addWidget(self.lbl_page)
        self.btn_next = HoverButton("Next ▶")
        self.btn_next.clicked.connect(self.next_page)
        nav.addWidget(self.btn_next)
        nav.addStretch(1)
        self.lbl_count = QLabel("")
        nav.addWidget(self.lbl_count)

        # Ctrl+C copies the Prompt or Seed cell, the same gating as Tk's binding on
        # the history tree, and Delete / Backspace delete the selected rows. The
        # context is scoped to the table, so these keys in a text box never reach
        # the history tab.
        self.copy_shortcut = QShortcut(QKeySequence("Ctrl+C"), self.table, self.copy_selection)
        self.copy_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self.delete_shortcut = QShortcut(QKeySequence("Delete"), self.table, self.delete_selected)
        self.delete_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self.backspace_shortcut = QShortcut(QKeySequence("Backspace"), self.table, self.delete_selected)
        self.backspace_shortcut.setContext(Qt.WidgetWithChildrenShortcut)

        layout = QVBoxLayout(self)
        layout.addLayout(header)
        layout.addWidget(self.table)
        layout.addLayout(nav)

    # ---------- table contents ----------

    def refresh_table(self):
        """Rebuilds the current page and clamps the page index."""
        total = self.db.count_all()
        self.total_pages = max(1, (total + PER_PAGE - 1) // PER_PAGE)
        self.page = min(self.page, self.total_pages)
        self.rows = self.db.get_all(limit=PER_PAGE, offset=(self.page - 1) * PER_PAGE)
        self.table.setRowCount(0)
        for row in self.rows:
            (rec_id, ts, model, prompt, neg_p, w, h, seed, output_path, cmd_str,
             gen_time, mode, steps, cfg, sampler) = row
            values = [
                str(rec_id), ts, mode or "", prompt, f"{w}x{h}", seed,
                str(steps) if steps is not None else "",
                f"{cfg:.1f}" if cfg is not None else "",
                f"{gen_time:.1f}s" if gen_time is not None else "",
                sampler or "", output_path,
            ]
            index = self.table.rowCount()
            self.table.insertRow(index)
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(Qt.UserRole, rec_id)
                self.table.setItem(index, col, item)
        self.lbl_page.setText(f"Page {self.page}/{self.total_pages}")
        self.lbl_count.setText(f"Total: {total}")
        self.btn_prev.setEnabled(self.page > 1)
        self.btn_next.setEnabled(self.page < self.total_pages)

    def prev_page(self):
        if self.page > 1:
            self.page -= 1
            self.refresh_table()

    def next_page(self):
        if self.page < self.total_pages:
            self.page += 1
            self.refresh_table()

    # ---------- actions ----------

    def selected_ids(self):
        """The ids of the selected rows, taken from the table's own selection model."""
        ids = set()
        for item in self.table.selectedItems():
            if item.column() == 0:
                ids.add(item.data(Qt.UserRole))
        return sorted(ids)

    def delete_selected(self):
        ids = self.selected_ids()
        if not ids:
            QMessageBox.information(self, "Delete", "No entries selected. Select a row to delete.")
            return
        answer = QMessageBox.question(
            self, "Confirm Delete",
            f"Delete {len(ids)} selected history entr{'y' if len(ids) == 1 else 'ies'}?")
        if answer != QMessageBox.Yes:
            return
        self.db.delete_entries([int(i) for i in ids])
        self.refresh_table()
        self.app.show_toast(f"Deleted {len(ids)} entr{'y' if len(ids) == 1 else 'ies'}")

    def copy_selection(self):
        """Ctrl+C copies the selected Prompt or Seed cell, the same gating as Tk:
        those are the cells worth copying, and the toast names which one was copied."""
        item = self.table.currentItem()
        if not item or item.column() not in COPY_COLUMNS:
            return
        text = item.text()
        self.app.copy_to_clipboard(text)
        name = COLUMNS[item.column()]
        self.app.show_toast(f"Copied {name}: {text[:60]}{'...' if len(text) > 60 else ''}")

    def on_double_click(self, item):
        row = item.row()
        rec_id = self.table.item(row, 0).data(Qt.UserRole)
        target = next((r for r in self.rows if str(r[0]) == str(rec_id)), None)
        if not target:
            return
        (rec_id, ts, model, prompt, neg_p, w, h, seed, output_path, cmd_str,
         gen_time, mode, steps, cfg, sampler) = target
        state = self.app.state
        state.model = model or ""
        state.prompt = prompt or ""
        state.neg_prompt = neg_p or ""
        state.width = str(w) if w else "512"
        state.height = str(h) if h else "512"
        state.seed = str(seed) if seed else "-1"
        if mode:
            state.mode = mode
        if steps is not None:
            state.steps = str(steps)
        if cfg is not None:
            state.cfg = str(cfg)
        if sampler:
            state.sampler = sampler
        self.app.generator_tab.sync_from_state()
        # Jump to the Generator so the loaded parameters are on screen, as Tk does.
        self.app.notebook.setCurrentIndex(0)
        self.app.show_toast(f"Loaded parameters from Run #{rec_id}")

    def paint_record(self):
        """Text and colours follow the recording state."""
        recording = self.app.state.record_history
        self.btn_record.setText("● Recording" if recording else "○ Paused")
        self.btn_record.set_colors(BG_INPUT, BG_CARD, BORDER, ACCENT,
                                   GREEN if recording else TEXT_SECONDARY, ACCENT)

    def toggle_recording(self):
        self.app.set_record_history(not self.app.state.record_history)
        self.paint_record()

    def show_help(self):
        QMessageBox.information(
            self, "History Log Shortcuts & Help",
            "• Selection: drag rows, Shift+Click for a range, Ctrl+Click to toggle.\n"
            "• Delete Entries: 'Delete Selected', or press Delete / Backspace.\n"
            "• Copy Cell Value: Ctrl+C copies the Prompt or Seed cell.\n"
            "• Load Parameters: double-click a row to fill the Generator.")
