from __future__ import annotations
from typing import TYPE_CHECKING
from PySide6.QtCore import QObject, Signal, QTimer
from threading import Thread
import time

if TYPE_CHECKING:
    from gui.execution_tab import ExecutionTab
    from linker.remote_runner import RemoteRunner


class MonitorSignals(QObject):
    """Qt signals for communicating execution progress to the UI thread."""
    progress = Signal(int, int, int)


class Monitor:
    """Tails the local tapih log file and emits progress counts per pipeline stage."""
    def __init__(self, execution_tab: ExecutionTab, resume: bool = False):
        self.execution_tab = execution_tab
        self.signals = MonitorSignals()
        self.signals.progress.connect(execution_tab.update_progress)
        self.gendi = 0
        self.ppins = 0
        self.navdiff = 0
        self.log_path = self.execution_tab.controller.tapih.log_filepath
        if not resume:
            with open(self.log_path, "w", encoding="utf-8") as f:
                f.write("")

    def update_counts(self, line):
        if not line:
            time.sleep(0.1)
            return

        if "[GenDiRunner]" in line:
            self.gendi += 1
        if "[PPinsRunner]" in line:
            self.ppins += 1
        if "[XpfNavDiffRunner]" in line:
            self.navdiff += 1

    def _emit_progress(self):
        try:
            self.signals.progress.emit(self.gendi, self.ppins, self.navdiff)
        except RuntimeError:
            return

    def monitor(self):
        with open(self.log_path, "r", encoding="latin-1") as f:
            while self.execution_tab.controller.test_running:
                self.update_counts(f.readline())
                self._emit_progress()

            for line in f:
                self.update_counts(line)
            self._emit_progress()

    def observe(self):
        """Start monitoring in a daemon thread."""
        t = Thread(target=self.monitor, daemon=True)
        t.start()


class RemoteMonitor:
    """Periodically polls a remote log file over SSH for execution progress."""
    def __init__(self, execution_tab: ExecutionTab, remote_runner: RemoteRunner):
        self.execution_tab = execution_tab
        self.remote_runner = remote_runner
        self.signals = MonitorSignals()
        self.signals.progress.connect(execution_tab.update_progress)
        self._timer = QTimer()
        self._timer.timeout.connect(self._poll)
        self._timer.start(5000)

    def _count_lines(self, text: str) -> tuple[int, int, int]:
        gendi = text.count("[GenDiRunner]")
        ppins = text.count("[PPinsRunner]")
        navdiff = text.count("[XpfNavDiffRunner]")
        return gendi, ppins, navdiff

    def _poll(self):
        if not self.execution_tab.controller.test_running:
            self.stop()
            return
        try:
            log_text = self.remote_runner.read_log_tail(n_lines=5000)
            gendi, ppins, navdiff = self._count_lines(log_text)
            try:
                self.signals.progress.emit(gendi, ppins, navdiff)
            except RuntimeError:
                self.stop()
        except Exception:
            pass

    def stop(self):
        self._timer.stop()