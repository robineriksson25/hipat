import os
import xml.etree.ElementTree as ET
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QPlainTextEdit, QLabel, QMessageBox
from PySide6.QtGui import QSyntaxHighlighter, QTextCharFormat, QColor, QFont, QKeySequence, QShortcut
from PySide6.QtCore import QRegularExpression, Qt
from typing import TYPE_CHECKING
from linker.xml_patcher import patch_xml_from_diff
from gui import theme
import json
if TYPE_CHECKING:
    from controllers.main_controller import Controller
class XMLHighlighter(QSyntaxHighlighter):
    """A lightweight, clean regex-based XML syntax highlighter."""
    def __init__(self, parent):
        super().__init__(parent)
        self.rules = []

        # Tag format (<tagname ... > or </tagname>)
        tag_format = QTextCharFormat()
        tag_format.setForeground(QColor(theme.CELADON))  # Celadon accent
        tag_format.setFontWeight(QFont.Weight.Bold)
        self.rules.append((QRegularExpression(r"<[?\s]*[/]*[a-zA-Z0-9_:]+|[?]*>"), tag_format))

        # Attribute format (name=)
        attr_format = QTextCharFormat()
        attr_format.setForeground(QColor("#9cdcfe"))  # Light blue
        self.rules.append((QRegularExpression(r"\b[a-zA-Z0-9_:-]+(?=\s*=)"), attr_format))

        # Value strings format ("value" or 'value')
        value_format = QTextCharFormat()
        value_format.setForeground(QColor("#ce9178"))  # Soft orange
        self.rules.append((QRegularExpression(r'"[^"\\]*(\\.[^"\\]*)*"|\'[^\'\\]*(\\.[^\'\\]*)*\''), value_format))

        # Comment format ()
        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor("#7f8c8d"))  # Muted gray
        comment_format.setFontItalic(True)
        self.rules.append((QRegularExpression(r""), comment_format))

    def highlightBlock(self, text):
        for expression, char_format in self.rules:
            iterator = expression.globalMatch(text)
            while iterator.hasNext():
                match = iterator.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), char_format)


class InlineXMLEditor(QWidget):
    """Editable XML view with syntax highlighting and option-based patching."""
    def __init__(self, title, file_key, controller: Controller, mode, parent=None):
        super().__init__(parent)
        self.title = title
        self.file_key = file_key
        self.controller = controller
        self.current_file_path = None
        self.mode = mode

        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)

        # Header status label
        self.lbl_status = QLabel(f"<b>{self.title}:</b> No file loaded")
        layout.addWidget(self.lbl_status)

        # Text Editor area
        self.editor = QPlainTextEdit()
        font = QFont("Courier New", 10)
        self.editor.setFont(font)
        self.editor.setTabStopDistance(24) # Set smaller indentation tabs
        
        # Apply the XML highlighter
        self.highlighter = XMLHighlighter(self.editor.document())
        layout.addWidget(self.editor)

        # Quick Ctrl+S shortcut hook when editing inside the box
        # self.shortcut_save = QShortcut(QKeySequence("Ctrl+S"), self.editor)
        # self.shortcut_save.activated.connect(self.save_xml_content)

    def refresh_from_controller(self):
        """Fetches the latest bound file path from the controller and reloads content."""
        path = self.controller.file_paths.get(self.file_key)
        if not path or not os.path.exists(path):
            self.editor.clear()
            self.editor.setReadOnly(True)
            self.lbl_status.setText(f"<b>{self.title}:</b> ⚠️ No resource bound yet or file missing.")
            self.current_file_path = None
            return

        self.current_file_path = path
        self.editor.setReadOnly(False)
        self.lbl_status.setText(f"<code>{os.path.basename(path)} - {self.controller.selected_option}</code>")

        try:
            with open(path, 'rb') as f:
                xml_bytes = f.read()
            content = self.apply_selected_option(xml_bytes)
            self.editor.setPlainText(content)
        except Exception as e:
            self.editor.setPlainText(f"Error loading file: {e}")
            self.editor.setReadOnly(True)

    def save_xml_content(self):
        """Validate and return the editor's XML content, or None on parse error."""
        if not self.current_file_path or self.editor.isReadOnly():
            return

        xml_text = self.editor.toPlainText().strip()

        # Step-isolation validation check: make sure user didn't break XML syntax
        try:
            ET.fromstring(xml_text)
        except ET.ParseError as pe:
            QMessageBox.critical(
                self, "XML Syntax Parse Error", 
                f"Cannot save. The XML content is malformed:\n\nLine {pe.position[0]}, Column {pe.position[1]}: {pe}"
            )
            return
        
        return xml_text

    def apply_selected_option(self, xml_bytes):
        """Patch base XML bytes with the currently selected option's diff."""
        with open(os.path.join(self.controller.current_project_path, 'options', self.controller.selected_option + '.opt.json'), encoding='utf-8') as f:
            opt_kw = json.load(f)
        return patch_xml_from_diff(opt_kw[f"{self.mode}_diff"], xml_bytes)