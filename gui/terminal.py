from PySide6.QtWidgets import QMainWindow, QPlainTextEdit, QTabWidget
from PySide6.QtCore import QProcess, QByteArray, QTimer

class TerminalWindow(QMainWindow):
    def __init__(self, process: QProcess):
        super().__init__()
        self.setWindowTitle("Multi-Tab Real-Time Terminal")
        self.resize(750, 500)

        self.tabs = QTabWidget()
        
        terminal_style = """
            QPlainTextEdit {
                background-color: #1e1e1e;
                color: #d4d4d4;
                font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
                font-size: 13px;
                border: 1px solid #3c3c3c;
                border-radius: 4px;
            }
        """

        self.term_stdout = QPlainTextEdit()
        self.term_stdout.setReadOnly(True)
        self.term_stdout.setStyleSheet(terminal_style)

        self.term_stderr = QPlainTextEdit()
        self.term_stderr.setReadOnly(True)
        self.term_stderr.setStyleSheet(terminal_style)

        self.term_both = QPlainTextEdit()
        self.term_both.setReadOnly(True)
        self.term_both.setStyleSheet(terminal_style)

        self.tabs.addTab(self.term_both, "Output Stream")
        self.tabs.addTab(self.term_stdout, "Stdout")
        self.tabs.addTab(self.term_stderr, "Stderr")

        self.setCentralWidget(self.tabs)

        self.process = process
        self.process.readyReadStandardOutput.connect(self.handle_stdout)
        self.process.readyReadStandardError.connect(self.handle_stderr)
        self.process.finished.connect(self.process_finished)
        
    def process_finished(self, exit_code, exit_status):
        finished_msg = f"\n[System]: Test Execution finished (Exit code: {exit_code}). Closing window..."
        self.term_both.appendPlainText(finished_msg)
        self.term_stdout.appendPlainText(finished_msg)
                
        QTimer.singleShot(2000, self.close)
    
    def handle_stdout(self):
        data: QByteArray = self.process.readAllStandardOutput()
        text = data.data().decode("utf-8", errors="replace") #type: ignore
        
        self.term_stdout.insertPlainText(text)
        self.scroll_to_bottom(self.term_stdout)

        self.term_both.insertPlainText(text)
        self.scroll_to_bottom(self.term_both)

    def handle_stderr(self):
        data: QByteArray = self.process.readAllStandardError()
        text = data.data().decode("utf-8", errors="replace") #type: ignore
        
        self.term_stderr.insertPlainText(text)
        self.scroll_to_bottom(self.term_stderr)

        self.term_both.appendHtml(f"<span style='color: #f44336;'>{text}</span>")
        self.scroll_to_bottom(self.term_both)

    def scroll_to_bottom(self, terminal_widget):
        scrollbar = terminal_widget.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())