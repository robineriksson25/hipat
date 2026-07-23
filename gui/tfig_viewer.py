import os
import subprocess
from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTreeWidget, QTreeWidgetItem,
    QPushButton, QLabel, QMessageBox, QCheckBox, QAbstractItemView
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from controllers.main_controller import Controller

LOAD_DURATION = 2500
class TFigViewer(QWidget):
    """Browser for .tfig result files with tree view and external launcher."""
    def __init__(self, controller: 'Controller'):
        super().__init__()
        self.controller = controller
        self._spinner_frames = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏']
        self._loading_items: dict[int, tuple[QTreeWidgetItem, str, QTimer, int]] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        self.lbl_status = QLabel("No project loaded.")
        layout.addWidget(self.lbl_status)

        btn_refresh = QPushButton("Refresh")
        btn_refresh.setFixedWidth(80)
        btn_refresh.clicked.connect(self.refresh)
        layout.addWidget(btn_refresh)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["File"])
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.setStyleSheet("QTreeWidget::item { padding: 4px 0px; }")
        self.tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        layout.addWidget(self.tree)

        bottom_row = QHBoxLayout()
        btn_open = QPushButton("Open Selected")
        btn_open.setStyleSheet(
            "background-color: #2185d0; color: white; font-weight: bold; "
            "font-size: 14px; padding: 10px; border-radius: 4px;"
        )
        btn_open.clicked.connect(self._open_selected)
        bottom_row.addWidget(btn_open, stretch=1)

        self.chk_gid_view = QCheckBox("GID View")
        bottom_row.addWidget(self.chk_gid_view)
        layout.addLayout(bottom_row)

    def refresh(self):
        """Scan the results directory and populate the tree with .tfig files."""
        self.tree.clear()

        if not self.controller.has_project:
            self.lbl_status.setText("No project loaded.")
            return

        results_dir = Path(self.controller.current_project_path) / "results"
        if not results_dir.exists():
            self.lbl_status.setText("No results directory found.")
            return

        tfig_files = sorted(results_dir.rglob("*.tfig"))

        if not tfig_files:
            self.lbl_status.setText("No .tfig files found in results.")
            return

        self.lbl_status.setText(f"Found {len(tfig_files)} figure(s).")

        # Group by parent directory relative to results_dir
        groups: dict[str, list[Path]] = {}
        for f in tfig_files:
            rel = f.relative_to(results_dir)
            group_key = str(rel.parent) if str(rel.parent) != "." else ""
            groups.setdefault(group_key, []).append(f)

        for group_key in sorted(groups.keys()):
            files = groups[group_key]
            if group_key:
                parent_item = QTreeWidgetItem(self.tree, [group_key, ""])
                parent_item.setFlags(parent_item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                parent_item.setExpanded(True)
                for f in files:
                    item = QTreeWidgetItem(parent_item, [f.name])
                    item.setData(0, Qt.ItemDataRole.UserRole, str(f))
            else:
                for f in files:
                    item = QTreeWidgetItem(self.tree, [f.name])
                    item.setData(0, Qt.ItemDataRole.UserRole, str(f))

    def _get_selected_path(self) -> str | None:
        items = self.tree.selectedItems()
        if not items:
            return None
        return items[0].data(0, Qt.ItemDataRole.UserRole)

    def _on_item_double_clicked(self, item: QTreeWidgetItem, column: int):
        path = item.data(0, Qt.ItemDataRole.UserRole)
        if path:
            self._launch_tfig(path, item, duration_ms=LOAD_DURATION)

    def _open_selected(self):
        items = self.tree.selectedItems()
        launchable = [item for item in items if item.data(0, Qt.ItemDataRole.UserRole)]
        if not launchable:
            QMessageBox.information(self, "No Selection", "Select one or more .tfig files first.")
            return
        duration = LOAD_DURATION + 700 * len(launchable)
        for item in launchable:
            self._launch_tfig(item.data(0, Qt.ItemDataRole.UserRole), item, duration_ms=duration)

    def _start_loading_animation(self, item: QTreeWidgetItem, duration_ms: int = LOAD_DURATION):
        original_text = item.text(0)
        item_id = id(item)

        # Don't double-animate
        if item_id in self._loading_items:
            return

        item.setForeground(0, QColor("#2185d0"))
        frame_idx = [0]

        def tick():
            frame = self._spinner_frames[frame_idx[0] % len(self._spinner_frames)]
            item.setText(0, f"{frame}  {original_text}")
            frame_idx[0] += 1

        spin_timer = QTimer(self)
        spin_timer.timeout.connect(tick)
        spin_timer.start(50)
        tick()

        # Stop after 3 seconds
        def stop():
            spin_timer.stop()
            item.setText(0, original_text)
            item.setForeground(0, QColor())  # reset to default
            self._loading_items.pop(item_id, None)

        stop_timer = QTimer(self)
        stop_timer.setSingleShot(True)
        stop_timer.timeout.connect(stop)
        stop_timer.start(duration_ms)

        self._loading_items[item_id] = (item, original_text, spin_timer, 0)

    def _launch_tfig(self, path: str, item: QTreeWidgetItem | None = None, duration_ms: int = LOAD_DURATION):
        try:
            console_flag = subprocess.CREATE_NEW_CONSOLE if self.chk_gid_view.isChecked() else subprocess.CREATE_NO_WINDOW
            subprocess.Popen(
                ["tfig", path],
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP 
                | console_flag,
            )
            if item:
                self._start_loading_animation(item, duration_ms)
        except FileNotFoundError:
            QMessageBox.critical(
                self, "tfig Not Found",
                "The 'tfig' command was not found.\n\n"
                "Make sure it is installed and available on your PATH."
            )
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to launch tfig:\n{e}")
