"""The main window: profile sidebar, parameter form, command preview, terminal, gallery, history, prompt helper and inpaint canvas."""

import glob
import os
import re
import random
import shlex
import sys

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QMenu, QMessageBox,
    QPlainTextEdit, QSplitter, QTabWidget, QVBoxLayout, QWidget,
)

import cli_capabilities
import settings_store
from history_db import HistoryDB

from .command import build_command
from .profiles import load as load_profile
from .profiles import profile_names, save as save_profile
from .runner import ProcessRunner
from .state import AppState, CLI_PATH, DB_PATH, OUTPUT_DIR, PROFILES_DIR, SEED_MAX, WORKSPACE_DIR
from .tab_gallery import GalleryTab, open_external
from .tab_history import HistoryTab
from .tab_inpaint import InpaintTab
from .tab_prompt_helper import PromptHelperTab
from .tab_generator import GeneratorTab
from .tab_settings import SettingsTab
from .theme import (
    BG_MAIN, BG_CARD, BG_INPUT, BG_HOVER, BORDER, TEXT_PRIMARY,
    COMMAND_HEIGHT, ICON_WIDTH, INNER_MARGIN, NOTEBOOK_MIN_WIDTH, OUTPUT_PREVIEW_MAX,
    PANE_WIDTH, PANEL_MARGIN, ROW_SPACING, SPLIT_HANDLE, TIGHT_SPACING,
    WINDOW_HEIGHT, WINDOW_WIDTH, ACCENT, RED, TERMINAL_STYLE,
    THEMES, TOAST_FADE_MS, lighten, toast_style, apply as apply_sheet, saved_theme,
)
from .widgets import AnimatedTabBar, HoverButton

SEED_PATTERNS = (r"seed[:\s]*(\d+)", r"using seed[:\s]*(\d+)", r"seed\s*=\s*(\d+)")
MAX_LOG_LINES = 500

class OutputPanel(QWidget):
    """The Output tab: the latest generated file, with open-file and open-folder."""

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.path = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN)
        layout.setSpacing(ROW_SPACING)

        header = QHBoxLayout()
        title = QLabel("Generated Output")
        title.setObjectName("panelTitle")
        header.addWidget(title)
        header.addStretch(1)
        self.app.status_label.setObjectName("statusChip")
        header.addWidget(self.app.status_label)
        open_button = HoverButton("Open File")
        open_button.clicked.connect(self.open_file)
        header.addWidget(open_button)
        folder_button = HoverButton("Open Folder")
        folder_button.clicked.connect(self.open_folder)
        header.addWidget(folder_button)
        layout.addLayout(header)

        location_card = QFrame()
        location_card.setObjectName("locationCard")
        loc = QHBoxLayout(location_card)
        loc.setContentsMargins(INNER_MARGIN, INNER_MARGIN, INNER_MARGIN, INNER_MARGIN)
        loc.setSpacing(ROW_SPACING)
        caption = QLabel("Location:")
        caption.setObjectName("caption")
        loc.addWidget(caption)
        self.label_path = QLabel("No output file generated in this session yet.")
        self.label_path.setObjectName("pathLink")
        self.label_path.setCursor(Qt.PointingHandCursor)
        self.label_path.mousePressEvent = lambda event: self.open_file()
        self.label_path.setTextInteractionFlags(Qt.NoTextInteraction)
        loc.addWidget(self.label_path, 1)
        layout.addWidget(location_card)

        command_card = QFrame()
        command_card.setObjectName("commandCard")
        command_layout = QVBoxLayout(command_card)
        command_layout.setContentsMargins(INNER_MARGIN, INNER_MARGIN, INNER_MARGIN, INNER_MARGIN)
        command_layout.setSpacing(TIGHT_SPACING)
        command_label = QLabel("Generated Command")
        command_label.setObjectName("caption")
        command_layout.addWidget(command_label)
        self.command = QPlainTextEdit()
        self.command.setObjectName("commandBox")
        self.command.setReadOnly(True)
        self.command.setFixedHeight(COMMAND_HEIGHT)
        command_layout.addWidget(self.command)
        layout.addWidget(command_card)

        actions = QHBoxLayout()
        actions.setSpacing(ROW_SPACING)
        # Primary, danger and secondary: the run state reads from the button hierarchy.
        self.btn_start = HoverButton("Start Generation")
        self.btn_start.setObjectName("primary")
        self.btn_start.set_colors(ACCENT, "#c4b5fd", ACCENT, "#ffffff", BG_MAIN, BG_MAIN)
        self.btn_start.clicked.connect(self.app.start_generation)
        actions.addWidget(self.btn_start)
        self.btn_stop = HoverButton("Stop Process")
        self.btn_stop.setObjectName("danger")
        self.btn_stop.set_colors(BG_CARD, RED, RED, "#ffffff", RED, "#ffffff")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.app.stop_generation)
        actions.addWidget(self.btn_stop)
        actions.addStretch(1)
        self.copy_button = HoverButton("Copy Command")
        self.copy_button.setObjectName("secondary")
        self.copy_button.clicked.connect(self.app.copy_command)
        actions.addWidget(self.copy_button)
        layout.addLayout(actions)

        self.preview = QLabel("No images generated in this session yet.\n\n"
                              "Run a generation to view the output image here.")
        self.preview.setObjectName("previewCard")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.mousePressEvent = lambda event: self.open_file()
        layout.addWidget(self.preview, 1)

    def newest_output(self):
        """The most recently modified file in the output folder, the same fallback the Tk preview uses when the configured output name is not on disk."""
        if not os.path.isdir(OUTPUT_DIR):
            return None
        files = []
        for pattern in ("*.png", "*.jpg", "*.jpeg", "*.webp", "*.mp4"):
            files.extend(glob.glob(os.path.join(OUTPUT_DIR, pattern)))
        if not files:
            return None
        return max(files, key=os.path.getmtime)

    def set_output(self, path):
        """Shows the finished file, scaled to the panel. When the path the box describes is not on disk, the newest output file is previewed instead, so a server or batch run whose name differs from the box still shows a picture."""
        full = path if os.path.isabs(path) else os.path.join(WORKSPACE_DIR, path)
        if not os.path.isfile(full):
            full = self.newest_output()
            if not full:
                self.path = path
                self.label_path.setText(path)
                self.preview.setText(path)
                self.preview.setPixmap(QPixmap())
                return
        self.path = full
        self.label_path.setText(full)
        pix = QPixmap(full)
        if pix.isNull():
            self.preview.setText(full)
            self.preview.setPixmap(QPixmap())
            return
        self.preview.setText("")
        self.preview.setPixmap(pix.scaled(OUTPUT_PREVIEW_MAX, OUTPUT_PREVIEW_MAX,
                                          Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def open_file(self):
        if self.path:
            full = self.path if os.path.isabs(self.path) else os.path.join(WORKSPACE_DIR, self.path)
            if os.path.isfile(full):
                open_external(full)

    def open_folder(self):
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        open_external(OUTPUT_DIR)

class TerminalPanel(QWidget):
    """The Terminal Logs tab: the process output, with copy and clear."""

    def __init__(self, app):
        super().__init__()
        self.app = app
        header = QHBoxLayout()
        title = QLabel("Execution Terminal Logs")
        title.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 12pt; font-weight: bold;")
        header.addWidget(title)
        header.addStretch(1)
        copy_button = HoverButton("Copy Logs")
        copy_button.clicked.connect(self.app.copy_logs)
        header.addWidget(copy_button)
        clear_button = HoverButton("Clear Logs")
        clear_button.clicked.connect(self.clear)
        header.addWidget(clear_button)

        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setStyleSheet(TERMINAL_STYLE)
        self.text.setMaximumBlockCount(MAX_LOG_LINES)

        layout = QVBoxLayout(self)
        layout.addLayout(header)
        layout.addWidget(self.text)

    def append(self, line):
        self.text.appendPlainText(line)

    def clear(self):
        self.text.clear()

    def content(self):
        return self.text.toPlainText()

class MainWindow(QWidget):
    """The application shell and the coordinator between tabs."""

    def __init__(self):
        super().__init__()
        self.setObjectName("rootShell")
        self.setWindowTitle("SD-CLI Desktop Manager")
        self.resize(WINDOW_WIDTH, WINDOW_HEIGHT)

        os.makedirs(PROFILES_DIR, exist_ok=True)
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        os.makedirs(os.path.join(WORKSPACE_DIR, "models"), exist_ok=True)
        os.makedirs(os.path.join(WORKSPACE_DIR, "lora"), exist_ok=True)

        self.state = AppState()
        self.state.record_history = bool(settings_store.read_settings().get("record_history", True))
        self.db = HistoryDB(DB_PATH)
        self.capabilities = cli_capabilities.discover(CLI_PATH)
        self.runner = ProcessRunner(self)
        self.runner.line.connect(self.on_line)
        self.runner.finished.connect(self.on_finished)
        self.last_seed = self._load_last_seed()
        self.start_time = None

        self.status_label = QLabel("Ready")
        self.output_panel = OutputPanel(self)
        self.terminal_panel = TerminalPanel(self)
        self.generator_tab = GeneratorTab(self)
        self.gallery_tab = GalleryTab()
        self.history_tab = HistoryTab(self)
        self.prompt_helper_tab = PromptHelperTab(self)
        self.inpaint_tab = InpaintTab(self)
        self.settings_tab = SettingsTab(self)

        self.build_ui()
        self.state.watch("init_img", self.sync_init_img)

        self.state.scan_models()
        self.state.profile_list = profile_names()
        self.generator_tab.set_profiles(self.state.profile_list)
        self.generator_tab.sync_from_state()
        self.refresh_command()

        self.toast = QLabel(self)
        self.toast.setStyleSheet(toast_style())
        self.toast.hide()
        self.toast_opacity = QGraphicsOpacityEffect(self.toast)
        self.toast.setGraphicsEffect(self.toast_opacity)
        self.toast_fade = QPropertyAnimation(self.toast_opacity, b"opacity", self)
        self.toast_fade.setDuration(TOAST_FADE_MS)
        self.toast_fade.setEasingCurve(QEasingCurve.OutQuad)
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self.toast.hide)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.tick)

        self.apply_theme(saved_theme())

    # ---------- GUI settings ----------
    # Full prose: docs/qtui.md#gui-settings

    def open_settings(self):
        """Jumps to the Settings tab when the gear button is clicked."""
        self.notebook.setCurrentIndex(self.notebook.indexOf(self.settings_tab))

    def apply_theme(self, name):
        """Applies a theme live: the sheet plus the pills whose colours are painted in code."""
        apply_sheet(QApplication.instance(), name)
        accent = THEMES.get(name, THEMES["Violet"])[0]
        self.toast.setStyleSheet(toast_style(name))
        for button in self.findChildren(HoverButton):
            role = button.objectName()
            if role == "danger":
                button.set_colors(BG_CARD, RED, RED, "#ffffff", RED, "#ffffff")
            elif role == "primary":
                button.set_colors(accent, lighten(accent, 0.2), accent, "#ffffff", BG_MAIN, BG_MAIN)
            else:
                button.set_colors(BG_INPUT, BG_HOVER, BORDER, accent, TEXT_PRIMARY, accent)

    def reload_app(self):
        """Restarts the app from disk, so every scan and the saved GUI Scale are fresh."""
        if self.runner.is_running:
            answer = QMessageBox.question(
                self, "Reload App",
                "A model generation process is currently running. "
                "Do you want to terminate it and reload?",
                QMessageBox.Ok | QMessageBox.Cancel, QMessageBox.Cancel)
            if answer != QMessageBox.Ok:
                return
            self.runner.kill()
        self.close()
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        os.execv(sys.executable, [sys.executable, os.path.join(root, "sd-gui.py")])

    def build_ui(self):
        """Left: the parameter form. Right: the notebook, which holds the run controls."""
        notebook = QTabWidget()
        self.notebook = notebook
        # Custom bar so the tab colours ease on hover.
        notebook.setTabBar(AnimatedTabBar(notebook))
        notebook.addTab(self.output_panel, "Output")
        notebook.addTab(self.terminal_panel, "Terminal Logs")
        notebook.addTab(self.gallery_tab, "Output Gallery")
        notebook.addTab(self.prompt_helper_tab, "Prompt Helper")
        notebook.addTab(self.history_tab, "Execution History")
        notebook.addTab(self.inpaint_tab, "Inpaint")
        notebook.addTab(self.settings_tab, "Settings")
        self.build_tab_menu(notebook)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self.generator_tab)
        # The tab labels need the bar wide enough to show all six tabs at once.
        notebook.setMinimumWidth(NOTEBOOK_MIN_WIDTH)
        splitter.addWidget(notebook)
        splitter.setHandleWidth(SPLIT_HANDLE)
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(1, False)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([PANE_WIDTH, PANE_WIDTH])

        layout = QHBoxLayout(self)
        layout.setContentsMargins(PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN)
        layout.addWidget(splitter)

    def build_tab_menu(self, notebook):
        """The tab bar's corner button: one menu entry per tab."""
        button = HoverButton("▼")
        button.setFixedWidth(ICON_WIDTH)
        menu = QMenu(notebook)
        for index in range(notebook.count()):
            action = menu.addAction(notebook.tabText(index))
            action.triggered.connect(lambda _, i=index: notebook.setCurrentIndex(i))
        button.clicked.connect(
            lambda: menu.exec(button.mapToGlobal(QPoint(0, button.height()))))
        # Qt.TopRightCorner is the default corner, so no corner argument is needed.
        notebook.setCornerWidget(button)
        return button

    # ---------- command preview ----------

    def sync_init_img(self):
        """Shows the same Input Image path in both boxes: the inpaint tab's picker and the Generator tab's Image-to-Image row."""
        value = self.state.init_img
        self.inpaint_tab.set_input_text(value)
        self.generator_tab.set_init_img_text(value)

    def refresh_command(self):
        self.output_panel.command.setPlainText(shlex.join(build_command(self.state)))

    def copy_command(self):
        self.copy_to_clipboard(shlex.join(build_command(self.state)))
        self.show_toast("Command copied to clipboard!")

    def copy_logs(self):
        logs = self.terminal_panel.content()
        if len(logs) > 50000:
            logs = f"[Logs truncated - showing last 50000 characters]\n{logs[-50000:]}"
        self.copy_to_clipboard(logs.strip())
        self.show_toast("Console logs copied!")

    def copy_to_clipboard(self, text):
        """Qt's clipboard works on every platform with no display-server branch."""
        if text:
            QApplication.clipboard().setText(text)

    # ---------- process control ----------

    def start_generation(self):
        if self.runner.is_running:
            return
        if self.state.random_seed:
            self.roll_seed()
        cmd = build_command(self.state)
        binary = cmd[0]
        if not os.path.exists(binary):
            self.show_toast(f"Binary not found at {binary} — build stable-diffusion.cpp first")
            return
        self.terminal_panel.clear()
        self.terminal_panel.append(f"Launching subprocess: {shlex.join(cmd)}\n")
        self.output_panel.btn_start.setEnabled(False)
        self.output_panel.btn_stop.setEnabled(True)
        self.status_label.setText("0.0s")
        self._timer.start(100)
        self.runner.start(cmd, WORKSPACE_DIR)

    def stop_generation(self):
        self.runner.stop()

    def tick(self):
        if self.runner.is_running:
            self.status_label.setText(f"{self.runner.elapsed():.1f}s")

    def on_line(self, line):
        self.terminal_panel.append(line)

    def on_finished(self, elapsed):
        self.output_panel.btn_start.setEnabled(True)
        self.output_panel.btn_stop.setEnabled(False)
        self._timer.stop()
        self.status_label.setText(f"Finished in {elapsed:.1f}s")

        prompt = self.state.prompt.strip()
        neg_p = self.state.neg_prompt.strip()
        cmd_str = shlex.join(build_command(self.state))
        out_file = self.state.output.strip()
        if out_file and not out_file.startswith("output/"):
            out_file = f"output/{out_file}"

        actual_seed = self._extract_seed()
        if actual_seed and actual_seed.lstrip("-").isdigit():
            self.last_seed = actual_seed

        mode = self.state.mode.strip() or None
        steps_text = self.state.steps.strip()
        steps = int(steps_text) if steps_text.isdigit() else None
        cfg_text = self.state.cfg.strip()
        cfg = float(cfg_text) if cfg_text else None
        sampler = self.state.sampler.strip() or None

        if self.state.record_history:
            try:
                self.db.add_entry(
                    model=self.state.model.strip(), prompt=prompt,
                    negative_prompt=neg_p, width=int(self.state.width),
                    height=int(self.state.height), seed=actual_seed,
                    output_path=out_file, full_cmd=cmd_str,
                    generation_time=round(elapsed, 2), mode=mode,
                    steps=steps, cfg_scale=cfg, sampler=sampler,
                )
                self.history_tab.refresh_table()
            except Exception as exc:
                self.terminal_panel.append(f"Error logging run to database: {exc}")

        self.gallery_tab.refresh_gallery()
        self.output_panel.set_output(out_file)
        self.notebook.setCurrentIndex(0)
        self.show_toast(f"Finished in {elapsed:.1f}s")

    def _extract_seed(self):
        text = self.terminal_panel.content()
        for pattern in SEED_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)
        return self.state.seed.strip() or "0"

    def _load_last_seed(self):
        try:
            rows = self.db.get_all(limit=1)
            if not rows:
                return None
            seed = str(rows[0][7]).strip()
            return seed if seed and seed.lstrip("-").isdigit() else None
        except Exception:
            return None

    def roll_seed(self):
        self.state.seed = str(random.randint(0, SEED_MAX))
        self.generator_tab.sync_from_state()

    def apply_previous_seed(self):
        if not self.last_seed:
            self.show_toast("No previous seed available")
            return
        self.state.seed = self.last_seed
        self.state.random_seed = False
        self.generator_tab.sync_from_state()
        self.show_toast(f"Reused previous seed: {self.last_seed}")

    # ---------- profiles and workspace ----------

    def on_profile_selected(self, name):
        if not name.strip():
            return
        load_profile(self.state, name)
        self.generator_tab.sync_from_state()
        self.refresh_command()
        self.show_toast(f"Profile '{name}' loaded")

    def save_profile(self):
        name = self.generator_tab.save_name.text().strip()
        if not name:
            self.show_toast("Please enter a profile name first")
            return
        save_profile(self.state, name)
        self.state.profile_list = profile_names()
        self.generator_tab.set_profiles(self.state.profile_list)
        self.generator_tab.profile_combo.setCurrentText(name)
        self.show_toast(f"Profile '{name}' saved!")

    def rename_profile(self):
        current = self.generator_tab.profile_combo.currentText().strip()
        new_name = self.generator_tab.save_name.text().strip()
        old_path = os.path.join(PROFILES_DIR, f"{current}.env")
        new_path = os.path.join(PROFILES_DIR, f"{new_name}.env")
        if not current:
            self.show_toast("Select a profile to rename")
            return
        if not new_name:
            self.show_toast("Enter a new profile name first")
            return
        if new_name == current:
            return
        if not os.path.exists(old_path):
            self.show_toast(f"Profile file not found: {old_path}")
            return
        if os.path.exists(new_path):
            self.show_toast(f"A profile named '{new_name}' already exists")
            return
        os.rename(old_path, new_path)
        self.state.profile_list = profile_names()
        self.generator_tab.set_profiles(self.state.profile_list)
        self.generator_tab.profile_combo.setCurrentText(new_name)
        self.generator_tab.save_name.setText(new_name)
        self.show_toast(f"Profile renamed to '{new_name}'!")

    def delete_profile(self):
        name = self.generator_tab.profile_combo.currentText().strip()
        if not name:
            self.show_toast("Select a profile to delete")
            return
        path = os.path.join(PROFILES_DIR, f"{name}.env")
        if not os.path.exists(path):
            self.show_toast(f"Profile file not found: {path}")
            return
        os.remove(path)
        self.state.profile_list = profile_names()
        self.generator_tab.set_profiles(self.state.profile_list)
        self.generator_tab.profile_combo.setCurrentText("")
        self.generator_tab.save_name.setText("")
        self.show_toast(f"Profile '{name}' deleted!")

    def reload_workspace(self):
        """Rescans models, LoRAs, profiles and the binary's own option lists."""
        self.state.scan_models()
        self.state.profile_list = profile_names()
        self.capabilities = cli_capabilities.discover(CLI_PATH)
        self.generator_tab.set_profiles(self.state.profile_list)
        self.generator_tab.update_option_lists(self.capabilities)
        self.generator_tab.refresh_paths()
        self.refresh_command()
        self.show_toast(f"Reloaded: {len(self.state.scanned_models)} models, "
                        f"{len(self.state.scanned_loras)} LoRAs")

    def set_record_history(self, enabled):
        self.state.record_history = bool(enabled)
        settings_store.write_setting("record_history", bool(enabled))

    def show_toast(self, message, duration=1500):
        """A small transient overlay near the bottom-centre of the window."""
        self.toast.setText(message)
        self.toast.adjustSize()
        width, height = self.toast.size().width(), self.toast.size().height()
        self.toast.move(max(0, (self.width() - width) // 2),
                        max(0, self.height() - height - 40))
        self.toast_fade.stop()
        self.toast_opacity.setOpacity(0.0)
        self.toast.show()
        self.toast.raise_()
        self.toast_fade.setStartValue(0.0)
        self.toast_fade.setEndValue(1.0)
        self.toast_fade.start()
        self._toast_timer.start(duration)

    def closeEvent(self, event):
        """Asks before killing a running generation, then stops the window's process. Closing the window on an accidental click must not end a long run silently."""
        if self.runner.is_running:
            answer = QMessageBox.question(
                self, "Quit",
                "A model generation process is currently running. "
                "Do you want to terminate it and quit?",
                QMessageBox.Ok | QMessageBox.Cancel, QMessageBox.Cancel)
            if answer != QMessageBox.Ok:
                event.ignore()
                return
            self.runner.kill()
        event.accept()

def run():
    """Entry point: build QApplication, install the theme, show the window. The GUI Scale is already in the environment from sd-gui.py, so Qt starts at that size."""
    import sys
    from .theme import apply
    app = QApplication(sys.argv)
    apply(app)
    window = MainWindow()
    window.show()
    return app.exec()
