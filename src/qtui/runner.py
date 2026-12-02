"""QProcess wrapper for the sd-cli / sd-server run.

Signals replace the Tk queue + after() polling: output lines and the finished
run are delivered straight to the window on the Qt event loop.
"""

import time

from PySide6.QtCore import QObject, QProcess, Signal


class ProcessRunner(QObject):
    """Runs one generation process at a time, merging stdout and stderr."""

    line = Signal(str)
    finished = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.on_output)
        self.process.finished.connect(self.on_finished)
        self.is_running = False
        self.start_time = None

    def start(self, cmd, cwd):
        self.is_running = True
        self.start_time = time.time()
        self.process.setWorkingDirectory(cwd)
        self.process.start(cmd[0], cmd[1:])

    def stop(self):
        """Asks the process to terminate; it gets a kill after grace time."""
        if self.is_running:
            self.process.terminate()

    def kill(self):
        """Kills the process and marks the run as over right away: on quit there is
        no point waiting for the finished signal, the window is closing."""
        self.process.kill()
        self.is_running = False
        self.start_time = None

    def elapsed(self):
        return time.time() - self.start_time if self.start_time else 0.0

    def on_output(self):
        text = bytes(self.process.readAllStandardOutput()).decode("utf-8", "replace")
        for line in text.splitlines():
            self.line.emit(line)

    def on_finished(self, exit_code, exit_status):
        elapsed = self.elapsed()
        self.is_running = False
        self.start_time = None
        self.finished.emit(elapsed)
