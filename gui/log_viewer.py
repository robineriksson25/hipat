import os
import re
from PySide6.QtWidgets import QWidget, QVBoxLayout, QTextEdit, QLabel, QCheckBox
from PySide6.QtGui import QFont, QTextCursor, QTextCharFormat, QColor
from PySide6.QtCore import QTimer
from typing import TYPE_CHECKING
from gui import theme

if TYPE_CHECKING:
    from controllers.main_controller import Controller

# ANSI 3/4-bit color codes → QColor
_ANSI_COLORS = {
    30: QColor(0, 0, 0),        # black
    31: QColor(205, 49, 49),    # red
    32: QColor(13, 188, 121),   # green
    33: QColor(229, 229, 16),   # yellow
    34: QColor(36, 114, 200),   # blue
    35: QColor(188, 63, 188),   # magenta
    36: QColor(17, 168, 205),   # cyan
    37: QColor(204, 204, 204),  # white
    90: QColor(118, 118, 118),  # alt black
    91: QColor(241, 76, 76),    # alt red
    92: QColor(35, 209, 139),   # alt green
    93: QColor(245, 245, 67),   # alt yellow
    94: QColor(59, 142, 234),   # alt blue
    95: QColor(214, 112, 214),  # alt magenta
    96: QColor(41, 184, 219),   # alt cyan
    97: QColor(229, 229, 229),  # alt white
}

_ANSI_RE = re.compile(r'\x1b\[([0-9;]*)m')


class LogViewer(QWidget):
    """Live log file viewer with ANSI color rendering and auto-refresh."""
    def __init__(self, controller: 'Controller'):
        super().__init__()
        self.controller = controller

        layout = QVBoxLayout(self)
        self.lbl_status = QLabel("No log file available.")
        layout.addWidget(self.lbl_status)

        self.text_area = QTextEdit()
        self.text_area.setReadOnly(True)
        self.text_area.setFont(QFont("Courier New", 9))
        self.text_area.setStyleSheet(f"QTextEdit {{ background-color: {theme.HEADER_BG}; color: {theme.STANDARD_TEXT}; }}")
        layout.addWidget(self.text_area)

        self.chk_color = QCheckBox("Render ANSI colors")
        self.chk_color.setChecked(True)
        self.chk_color.stateChanged.connect(self.refresh)
        layout.addWidget(self.chk_color)

        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self.refresh)

    def showEvent(self, event):
        super().showEvent(event)
        if self.controller.test_running:
            self._poll_timer.start(1000)

    def hideEvent(self, event):
        super().hideEvent(event)
        self._poll_timer.stop()

    def refresh(self):
        """Reload the log file contents and render with optional ANSI colors."""
        # Start/stop polling based on test state
        if self.controller.test_running and self.isVisible():
            if not self._poll_timer.isActive():
                self._poll_timer.start(1000)
        else:
            self._poll_timer.stop()
        if not self.controller.tapih:
            self.lbl_status.setText("No log file available.")
            self.text_area.clear()
            return

        log_path = self.controller.tapih.log_filepath
        if not os.path.exists(log_path):
            self.lbl_status.setText(f"Log file not found: {log_path}")
            self.text_area.clear()
            return

        self.lbl_status.setText(f"Viewing: {log_path}")
        try:
            with open(log_path, 'r', encoding='iso-8859-1', errors='replace') as f:
                raw = f.read()
            if self.chk_color.isChecked():
                self._render_ansi(raw)
            else:
                self.text_area.setPlainText(raw)
            self.text_area.moveCursor(QTextCursor.MoveOperation.End)
        except Exception as e:
            self.text_area.setPlainText(f"Error reading log: {e}")

    def _render_ansi(self, text: str):
        self.text_area.clear()
        cursor = self.text_area.textCursor()
        fmt = QTextCharFormat()
        default_fg = QColor(204, 204, 204)

        pos = 0
        for match in _ANSI_RE.finditer(text):
            # Insert text before this escape sequence
            if match.start() > pos:
                cursor.insertText(text[pos:match.start()], fmt)
            pos = match.end()

            # Parse the codes
            codes_str = match.group(1)
            codes = [int(c) for c in codes_str.split(';') if c] if codes_str else [0]

            for code in codes:
                if code == 0:
                    fmt = QTextCharFormat()
                    fmt.setForeground(default_fg)
                elif code == 1:
                    fmt.setFontWeight(700)
                elif code == 22:
                    fmt.setFontWeight(400)
                elif code == 39:
                    fmt.setForeground(default_fg)
                elif code in _ANSI_COLORS:
                    fmt.setForeground(_ANSI_COLORS[code])

        # Insert remaining text
        if pos < len(text):
            cursor.insertText(text[pos:], fmt)
