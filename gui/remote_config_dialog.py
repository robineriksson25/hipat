from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QSpinBox,
    QPushButton, QHBoxLayout, QMessageBox
)
import json
import os
from linker.remote_runner import RemoteRunner


class RemoteConfigDialog(QDialog):
    """Dialog for configuring SSH connection settings for remote test execution."""
    def __init__(self, project_path: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Remote Server Configuration")
        self.setFixedWidth(450)
        self.project_path = project_path
        self.config_path = os.path.join(project_path, "remote.json")

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.txt_host = QLineEdit()
        self.txt_host.setPlaceholderText("e.g. server.example.com")
        form.addRow("Host:", self.txt_host)

        self.spin_port = QSpinBox()
        self.spin_port.setRange(1, 65535)
        self.spin_port.setValue(22)
        form.addRow("Port:", self.spin_port)

        self.txt_username = QLineEdit()
        form.addRow("Username:", self.txt_username)

        self.txt_remote_tapih = QLineEdit()
        self.txt_remote_tapih.setPlaceholderText("/path/to/tapih")
        form.addRow("Remote tapih Path:", self.txt_remote_tapih)

        self.txt_remote_workdir = QLineEdit()
        self.txt_remote_workdir.setPlaceholderText("/path/to/work/directory")
        form.addRow("Remote Work Dir:", self.txt_remote_workdir)

        layout.addLayout(form)

        btn_layout = QHBoxLayout()
        btn_test = QPushButton("Test Connection")
        btn_test.clicked.connect(self._test_connection)
        btn_save = QPushButton("Save")
        btn_save.clicked.connect(self._save_and_accept)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_test)
        btn_layout.addStretch()
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_cancel)
        layout.addLayout(btn_layout)

        self._load_config()

    def _load_config(self):
        if not os.path.exists(self.config_path):
            return
        try:
            with open(self.config_path, 'r') as f:
                cfg = json.load(f)
            self.txt_host.setText(cfg.get("host", ""))
            self.spin_port.setValue(cfg.get("port", 22))
            self.txt_username.setText(cfg.get("username", ""))
            self.txt_remote_tapih.setText(cfg.get("remote_tapih_path", ""))
            self.txt_remote_workdir.setText(cfg.get("remote_work_dir", ""))
        except (json.JSONDecodeError, OSError):
            pass

    def get_config(self) -> dict:
        return {
            "host": self.txt_host.text().strip(),
            "port": self.spin_port.value(),
            "username": self.txt_username.text().strip(),
            "remote_tapih_path": self.txt_remote_tapih.text().strip(),
            "remote_work_dir": self.txt_remote_workdir.text().strip(),
        }

    def _save_and_accept(self):
        cfg = self.get_config()
        if not cfg["host"] or not cfg["username"]:
            QMessageBox.warning(self, "Missing Fields", "Host and Username are required.")
            return
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        with open(self.config_path, 'w') as f:
            json.dump(cfg, f, indent=2)
        self.accept()

    def _test_connection(self):
        cfg = self.get_config()
        runner = RemoteRunner(
            host=cfg["host"],
            port=cfg["port"],
            username=cfg["username"],
            remote_tapih_path=cfg["remote_tapih_path"],
            remote_work_dir=cfg["remote_work_dir"],
        )
        if runner.test_connection():
            QMessageBox.information(self, "Connection Test", "Connection successful!")
        else:
            QMessageBox.critical(self, "Connection Test", "Connection failed. Check your settings.")
