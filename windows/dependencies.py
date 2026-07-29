from PySide6.QtWidgets import (QDialog, QVBoxLayout, QLabel, QFormLayout, QLineEdit, 
                               QPushButton, QWidget, QFileDialog, QHBoxLayout, QMessageBox)

import os
import xml.etree.ElementTree as ET
from gui import theme

_HIPAT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_FILE = os.path.join(_HIPAT_ROOT, "tapih", "config.xml")

def check_dependencies() -> bool:
    """Return True if config.xml contains valid paths for all required executables."""
    try:
        tree = ET.parse(CONFIG_FILE)
        root = tree.getroot()
        
        # Extract path values from their respective elements
        pp_ins_el = root.find(".//paths/versionToTest[@name='ppIns']")
        xpf_el = root.find(".//paths/dependencies/dependency[@name='XpfNavDiff']")
        gendi_el = root.find(".//paths/dependencies/dependency[@name='GenDI']")
        
        pp_ins = pp_ins_el.get("value") if pp_ins_el is not None else None
        xpf_diff = xpf_el.get("value") if xpf_el is not None else None
        gendi_exe = gendi_el.get("value") if gendi_el is not None else None
        
        # Return True only if all paths are defined and point to real files/folders
        return bool(
            pp_ins and os.path.exists(pp_ins) and
            xpf_diff and os.path.exists(xpf_diff) and
            gendi_exe and os.path.exists(gendi_exe)
        )
    except Exception:
        return False


class DependencyConfigDialog(QDialog):
    """Fallback window that prompts first-time users to bind core tool dependencies."""
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Setup: Executable Dependencies")
        self.setFixedSize(550, 310)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)
        
        title = QLabel("<h3>Test Dependencies</h3>"
                       "<p style='color:#cccccc;'>Please specify the executable locations for the following components:</p>")
        layout.addWidget(title)
        
        form = QFormLayout()
        form.setVerticalSpacing(10)
        
        # Setup input rows
        self.txt_ppIns = QLineEdit()
        btn_ppIns = QPushButton("Browse...")
        btn_ppIns.clicked.connect(lambda: self.pick_path("ppIns", self.txt_ppIns))
        form.addRow("ppIns Executable:", self.create_file_row(self.txt_ppIns, btn_ppIns))
        
        self.txt_xpf = QLineEdit()
        btn_xpf = QPushButton("Browse...")
        btn_xpf.clicked.connect(lambda: self.pick_path("XpfNavDiff", self.txt_xpf))
        form.addRow("XpfNavDiff Executable:", self.create_file_row(self.txt_xpf, btn_xpf))
        
        self.txt_gendi = QLineEdit()
        btn_gendi = QPushButton("Browse...")
        btn_gendi.clicked.connect(lambda: self.pick_path("GenDI", self.txt_gendi))
        form.addRow("GenDI Executable:", self.create_file_row(self.txt_gendi, btn_gendi))
        
        self.txt_udt = QLineEdit()
        btn_udt = QPushButton("Browse...")
        btn_udt.clicked.connect(lambda: self.pick_path("UdtExporterExe", self.txt_udt))
        form.addRow("UDT Exporter (for xpf input):", self.create_file_row(self.txt_udt, btn_udt))
        
        layout.addLayout(form)
        layout.addSpacing(10)
        
        self.btn_save = QPushButton("Save")
        self.btn_save.setStyleSheet(theme.highlighted_button(padding="10px"))
        self.btn_save.clicked.connect(self.handle_save)
        layout.addWidget(self.btn_save)

        self._prefill_from_config()

    def _prefill_from_config(self):
        try:
            tree = ET.parse(CONFIG_FILE)
            root = tree.getroot()

            pp_ins_el = root.find(".//paths/versionToTest[@name='ppIns']")
            if pp_ins_el is not None and pp_ins_el.get("value"):
                self.txt_ppIns.setText(pp_ins_el.get("value"))

            xpf_el = root.find(".//paths/dependencies/dependency[@name='XpfNavDiff']")
            if xpf_el is not None and xpf_el.get("value"):
                self.txt_xpf.setText(xpf_el.get("value"))

            gendi_el = root.find(".//paths/dependencies/dependency[@name='GenDI']")
            if gendi_el is not None and gendi_el.get("value"):
                self.txt_gendi.setText(gendi_el.get("value"))

            udt_el = root.find(".//paths/dependencies/dependency[@name='UdtExporterExe']")
            if udt_el is not None and udt_el.get("value"):
                self.txt_udt.setText(udt_el.get("value"))
        except Exception:
            pass

    def create_file_row(self, line_edit: QLineEdit, button: QPushButton) -> QWidget:
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        line_edit.setReadOnly(True)
        line_edit.setPlaceholderText("Select executable binary track...")
        lay.addWidget(line_edit, stretch=4)
        lay.addWidget(button, stretch=1)
        return row

    def pick_path(self, name: str, line_edit: QLineEdit):
            # Open a folder picker rather than an executable file dialog
            path = QFileDialog.getExistingDirectory(
                self, 
                caption=f"Select Folder for {name}",
                dir="",  # Starts at the working directory
                options=QFileDialog.Option.ShowDirsOnly  # Limits view exclusively to folders
            )
            if path:
                # os.path.normpath cleans up slash direction formatting across Windows/Linux/Mac
                line_edit.setText(os.path.normpath(path))

    def handle_save(self):
        p1 = self.txt_ppIns.text().strip()
        p2 = self.txt_xpf.text().strip()
        p3 = self.txt_gendi.text().strip()
        p4 = self.txt_udt.text().strip()
        
        if not (p1 and os.path.exists(p1) and p2 and os.path.exists(p2) and p3 and os.path.exists(p3)):
            QMessageBox.warning(self, "Invalid Paths", "All three required paths must point to valid directories on your local machine.")
            return
        
        if p4 and not os.path.exists(p4):
            QMessageBox.warning(self, "Invalid Path", "The UDT Exporter path does not exist.")
            return

        try:
            tree = ET.parse(CONFIG_FILE)
            root = tree.getroot()
            
            # Find elements and update their value attributes
            pp_ins_el = root.find(".//paths/versionToTest[@name='ppIns']")
            if pp_ins_el is not None:
                pp_ins_el.set("value", p1)
                
            xpf_el = root.find(".//paths/dependencies/dependency[@name='XpfNavDiff']")
            if xpf_el is not None:
                xpf_el.set("value", p2)
                
            gendi_el = root.find(".//paths/dependencies/dependency[@name='GenDI']")
            if gendi_el is not None:
                gendi_el.set("value", p3)
            
            if p4:
                udt_el = root.find(".//paths/dependencies/dependency[@name='UdtExporterExe']")
                if udt_el is None:
                    deps_el = root.find(".//paths/dependencies")
                    if deps_el is not None:
                        udt_el = ET.SubElement(deps_el, "dependency", name="UdtExporterExe", value="")
                udt_el.set("value", p4)
            
            # Keep structural formatting intact
            if hasattr(ET, 'indent'):
                ET.indent(tree, space="    ")
                
            tree.write(CONFIG_FILE, encoding="utf-8", xml_declaration=True)
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Write Error", f"Could not save changes to {CONFIG_FILE}:\n{str(e)}")