from PySide6.QtWidgets import (QDialog, QVBoxLayout, QLabel, QHBoxLayout, QPushButton, QFileDialog, QMessageBox)
from PySide6.QtCore import Qt
import os

class HiPATStartupDialog(QDialog):
    """Launcher dialog for creating or opening a HiPAT project."""
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HiPAT Launcher")
        self.setFixedSize(450, 220)
        
        self.project_path = ''
        self.is_new = False
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(15)
        
        title = QLabel("<h2>HiPAT</h2><p style='color:#666;'></p>")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        
        btn_layout = QHBoxLayout()
        self.btn_new = QPushButton("Create New Project")
        self.btn_new.setStyleSheet("padding: 12px; font-weight: bold; background-color: #21ba45; color: white; border-radius: 4px;")
        self.btn_new.clicked.connect(self.on_new_project)
        
        self.btn_open = QPushButton("Open Project Folder")
        self.btn_open.setStyleSheet("padding: 12px; font-weight: bold; background-color: #dae8fc; color: #333; border: 1px solid #6c8ebf; border-radius: 4px;")
        self.btn_open.clicked.connect(self.on_open_project)
        
        btn_layout.addWidget(self.btn_new)
        btn_layout.addWidget(self.btn_open)
        layout.addLayout(btn_layout)

    def on_new_project(self):
            # Open directory picker instead of file picker
            path = QFileDialog.getExistingDirectory(self, "Select New Project Folder")
            if path:
                self.project_path = path
                self.is_new = True
                self.accept()

    def on_open_project(self):
        # Open directory picker to select the project root folder
        path = QFileDialog.getExistingDirectory(self, "Open Existing HiPAT Project Folder")
        if path:
            if not os.path.exists(os.path.join(path, "project.json")):
                QMessageBox.warning(self, "Invalid Directory", "The selected folder does not contain a 'project.json' file.")
                return
            self.project_path = path
            self.is_new = False
            self.accept()
