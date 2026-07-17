from __future__ import annotations
from typing import TYPE_CHECKING
from PySide6.QtCore import QObject, Signal
from threading import Thread
import time

if TYPE_CHECKING:
    from gui.execution_tab import ExecutionTab


class MonitorSignals(QObject):
    progress = Signal(int, int, int)


class Monitor:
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
        t = Thread(target=self.monitor, daemon=True)
        t.start()