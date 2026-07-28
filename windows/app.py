import os
import json
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QTabWidget, QLabel, QPushButton, QGroupBox, QFileDialog, QRadioButton,
    QButtonGroup, QLineEdit, QMessageBox, QTextBrowser, QListWidget, QAbstractItemView, QCheckBox,
)
from PySide6.QtCore import QTimer
from PySide6.QtGui import QCloseEvent
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from controllers.main_controller import Controller

from gui.editors.suite_config_editor import SuiteConfigEditor
from gui.editors.analysis_editor import AnalysisEditor
# from gui.editors.scenario_tree_editor import ScenarioTreeEditor
from gui.execution_tab import ExecutionTab, PDF_SUPPORTED
from gui.log_viewer import LogViewer
from gui.tfig_viewer import TFigViewer

class HiPATStudio(QMainWindow):
    """Main application window with tabbed interface for all HiPAT workflows."""
    def __init__(self, controller: Controller):
        super().__init__()
        self.controller = controller
        self.controller.app = self

        # self.resize(1920, 1080)

        self.orange_style = "background-color: #ffe6cc; border: 1px solid #d79b00; font-weight: bold; padding: 6px; border-radius: 3px;"
        self.green_style = "background-color: #21ba45; color: white; font-weight: bold; font-size: 15px; padding: 12px; border-radius: 4px;"

        self.autosave_timer = QTimer(self)
        self.autosave_timer.timeout.connect(self.controller.save_project_payload)
    
        self.tabs = QTabWidget()
        self.tabs.tabBar().setExpanding(True)
        self.setCentralWidget(self.tabs)

        self.tab_inputs = self.build_inputs_tab()

        self.tab_suite = SuiteConfigEditor(self.controller)
        # self.tab_tree = ScenarioTreeEditor(self.controller)
        self.tab_analysis = AnalysisEditor(self.controller)

        self.execution_tab = ExecutionTab(self.controller)
        self.log_viewer = LogViewer(self.controller)
        self.tfig_viewer = TFigViewer(self.controller)

        self.tabs.addTab(self.tab_inputs, "Dependencies")
        self.tabs.addTab(self.tab_suite, "Scenarios")
        # self.tabs.addTab(self.tab_tree, "Scenario Branching")
        self.tabs.addTab(self.tab_analysis, "Test Cases")
        self.tabs.addTab(self.execution_tab, "Execution")
        self.tabs.addTab(self.log_viewer, "Log")
        self.tabs.addTab(self.tfig_viewer, "Plot Viewer")

        self.tabs.currentChanged.connect(self.handle_tab_changed)
        self.create_menu_actions()

        self._set_project_ui_enabled(False)
        self.update_window_title()

    def update_window_title(self):
        if self.controller.has_project:
            folder_name = os.path.basename(self.controller.current_project_path.rstrip("/\\"))
            self.setWindowTitle(f"HiPAT - [{folder_name}]")
        else:
            self.setWindowTitle("HiPAT - [No Project]")

    def _set_project_ui_enabled(self, enabled: bool):
        for i in range(self.tabs.count()):
            self.tabs.widget(i).setEnabled(enabled)

    def on_project_loaded(self):
        self._set_project_ui_enabled(True)
        self.update_window_title()
        self.update_on_load()
        self.tab_suite.refresh_list()
        self.tab_analysis.refresh_available_scenarios()
        self.tab_analysis.refresh_tc_list()
        self.execution_tab.reset_for_new_project()
        self.execution_tab.refresh_test_cases()
        self.execution_tab.show_pdf()
        self.log_viewer.refresh()
        
        # self.tab_tree.refresh_list()
        self.autosave_timer.start(60000)
        self.controller.check_for_existing_run()

    def on_project_closed(self):
        self.autosave_timer.stop()
        self._set_project_ui_enabled(False)
        self.update_window_title()

    def closeEvent(self, event: QCloseEvent):
        if self.controller.test_running:
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Test Running")
            dialog.setText("A test is still running.")
            dialog.setInformativeText(
                "Would you like to keep it running in the background, or cancel it?"
            )
            btn_keep = dialog.addButton("Keep Running", QMessageBox.ButtonRole.AcceptRole)
            btn_cancel = dialog.addButton("Cancel Test", QMessageBox.ButtonRole.DestructiveRole)
            btn_back = dialog.addButton("Go Back", QMessageBox.ButtonRole.RejectRole)
            dialog.setDefaultButton(btn_back)
            dialog.exec()

            clicked = dialog.clickedButton()
            if clicked == btn_keep:
                event.accept()
            elif clicked == btn_cancel:
                self.controller.kill_running_process()
                event.accept()
            else:
                event.ignore()
                return

        if hasattr(self, 'execution_tab'):
            self.execution_tab.pdf_cleanup()
        super().closeEvent(event)

    def create_menu_actions(self):
        menu = self.menuBar().addMenu("&Project")

        act_new = menu.addAction("New Project")
        act_new.triggered.connect(self.handle_new_project)

        act_open = menu.addAction("Open Project")
        act_open.triggered.connect(self.handle_open_project)

        menu.addSeparator()

        act_save = menu.addAction("Save")
        act_save.setShortcut("Ctrl+S")
        act_save.triggered.connect(lambda: self.controller.save_project_payload())

        act_save_as = menu.addAction("Save As...")
        act_save_as.triggered.connect(self.handle_save_project_as)

        act_duplicate = menu.addAction("Duplicate Project...")
        act_duplicate.triggered.connect(self.handle_duplicate_project)

        menu.addSeparator()

        act_delete = menu.addAction("Delete")
        act_delete.triggered.connect(self.handle_delete_project)

        paths_menu = self.menuBar().addMenu("Manage &Paths")
        act_deps = paths_menu.addAction("Configure Dependencies...")
        act_deps.triggered.connect(self.handle_manage_paths)

    def handle_new_project(self):
        path = QFileDialog.getExistingDirectory(self, "Select New Project Folder")
        if path:
            self.controller.new_project(path)

    def handle_open_project(self):
        path = QFileDialog.getExistingDirectory(self, "Open Existing HiPAT Project Folder")
        if path:
            if not os.path.exists(os.path.join(path, "project.json")):
                QMessageBox.warning(self, "Invalid Directory", "The selected folder does not contain a 'project.json' file.")
                return
            self.controller.open_project(path)

    def handle_save_project_as(self):
        if not self.controller.has_project:
            return
        path = QFileDialog.getExistingDirectory(self, "Select or Create an Empty Folder for Project Export Location")
        if path:
            self.controller.current_project_path = path
            self.update_window_title()
            self.controller.save_project_payload()

    def handle_duplicate_project(self):
        if not self.controller.has_project:
            return
        path = QFileDialog.getExistingDirectory(self, "Select or Create an Empty Folder for the Duplicated Project")
        if not path:
            return
        if os.path.exists(os.path.join(path, "project.json")):
            QMessageBox.warning(self, "Invalid Directory", "The selected folder already contains a HiPAT project.")
            return
        try:
            self.controller.duplicate_project(path)
        except ValueError as e:
            QMessageBox.warning(self, "Cannot Duplicate Project", str(e))
        except Exception as e:
            QMessageBox.critical(self, "Error Duplicating Project", f"Could not duplicate the project:\n\n{e}")

    def handle_delete_project(self):
        if not self.controller.has_project:
            return
        confirm = QMessageBox.question(
            self, "Delete Project",
            f"Are you sure you want to delete this project?\n\n{self.controller.current_project_path}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        self.execution_tab.pdf_cleanup()
        try:
            self.controller.delete_project()
        except PermissionError as e:
            QMessageBox.critical(
                self,
                "Error Deleting Project",
                f"Could not delete project directory because a file is locked.\n\n"
                f"Please ensure you have closed any external PDF viewers displaying "
                f"the project report and try again.\n\n{e}"
            )

    def handle_manage_paths(self):
        from windows.dependencies import DependencyConfigDialog
        dialog = DependencyConfigDialog()
        dialog.exec()

    def build_inputs_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        # ==========================
        # Input Files
        # ==========================
        inputs_group = QGroupBox("Input Files")
        inputs_layout = QVBoxLayout(inputs_group)

        inputs_layout.addWidget(QLabel("Select GenDI Input Mode"))

        radio_layout = QHBoxLayout()
        self.rad_gendi = QRadioButton("Gendi Command File")
        self.rad_log = QRadioButton("Log File")
        self.rad_traj = QRadioButton("Xpf File")
        self.rad_gendi.setChecked(True)

        self.stream_button_group = QButtonGroup(self)
        for rad in (self.rad_gendi, self.rad_log, self.rad_traj):
            self.stream_button_group.addButton(rad)
            radio_layout.addWidget(rad)

        self.stream_button_group.buttonClicked.connect(self.controller.sync_active_stream_state)
        inputs_layout.addLayout(radio_layout)

        input_form = QFormLayout()
        input_form.setVerticalSpacing(12)

        self.txt_gendi_cmd = QLineEdit()
        btn_gendi = QPushButton("Browse...")
        btn_gendi.clicked.connect(
            lambda: self.pick_file("gendi_command", self.txt_gendi_cmd, "XML Files (*.xml)")
        )

        input_form.addRow(QLabel("<hr/>"))
        input_form.addRow(
            "GenDI Command File:",
            self.create_file_row(self.txt_gendi_cmd, btn_gendi),
        )

        self.txt_log_txt = QLineEdit()
        btn_log = QPushButton("Browse...")
        btn_log.clicked.connect(
            lambda: self.pick_file("log_txt", self.txt_log_txt, "Text Log Files (*.txt)")
        )
        input_form.addRow(
            "Trajectory Log File:",
            self.create_file_row(self.txt_log_txt, btn_log),
        )

        inputs_layout.addLayout(input_form)

        # --- XPF Cloning sub-group ---
        cloning_group = QGroupBox("XPF Cloning")
        cloning_form = QFormLayout(cloning_group)
        cloning_form.setVerticalSpacing(12)

        self.txt_traj_xpf = QLineEdit()
        btn_traj = QPushButton("Browse...")
        btn_traj.clicked.connect(
            lambda: self.pick_file("trajectory_xpf", self.txt_traj_xpf, "Binary Tracks (*.xpf)")
        )
        cloning_form.addRow(
            "Trajectory XPF File:",
            self.create_file_row(self.txt_traj_xpf, btn_traj),
        )

        self.txt_cloning_t = QLineEdit()
        btn_cloning_t = QPushButton("Browse...")
        btn_cloning_t.clicked.connect(
            lambda: self.pick_file("cloning_template", self.txt_cloning_t, "Cloning Templates (*.popudt)")
        )
        cloning_form.addRow(
            "Cloning Template:",
            self.create_file_row(self.txt_cloning_t, btn_cloning_t),
        )

        inputs_layout.addWidget(cloning_group)
        layout.addWidget(inputs_group)

        # ==========================
        # Parameter Files
        # ==========================
        params_group = QGroupBox("Parameter Files")
        params_form = QFormLayout(params_group)
        params_form.setVerticalSpacing(12)

        self.txt_gendi_p = QLineEdit()
        btn_gendi_p = QPushButton("Browse...")
        btn_gendi_p.clicked.connect(
            lambda: self.pick_file("gendi_params", self.txt_gendi_p, "XML Parameters (*.xml)")
        )
        params_form.addRow(
            "GenDI Parameters:",
            self.create_file_row(self.txt_gendi_p, btn_gendi_p),
        )

        self.txt_postpro_p = QLineEdit()
        btn_postpro_p = QPushButton("Browse...")
        btn_postpro_p.clicked.connect(
            lambda: self.pick_file("postpro_params", self.txt_postpro_p, "XML Parameters (*.xml)")
        )
        params_form.addRow(
            "PostProINS Parameters:",
            self.create_file_row(self.txt_postpro_p, btn_postpro_p),
        )

        layout.addWidget(params_group)

        layout.addStretch()
        return page

    def create_file_row(self, line_edit: QLineEdit, button: QPushButton) -> QWidget:
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        line_edit.setReadOnly(True)
        line_edit.setPlaceholderText("No resource location bound yet...")
        lay.addWidget(line_edit, stretch=4)
        lay.addWidget(button, stretch=1)
        return row

    def pick_file(self, storage_key: str, line_edit: QLineEdit, file_filter: str):
        file_path, _ = QFileDialog.getOpenFileName(self, "Bind Pipeline Resource Target", "", file_filter)
        if file_path:
            self.controller.file_paths[storage_key] = file_path #type: ignore
            line_edit.setText(file_path)
            self.controller.save_project_payload()

    def handle_tab_changed(self, index: int):
            self._save_last_tab(index)
            active_widget = self.tabs.widget(index)
            if isinstance(active_widget, AnalysisEditor):
                active_widget.refresh_available_scenarios()
                active_widget.refresh_tc_list()
            elif isinstance(active_widget, SuiteConfigEditor):
                active_widget.refresh_list()
            # elif isinstance(active_widget, ScenarioTreeEditor):
            #     active_widget.refresh_list()
            elif isinstance(active_widget, ExecutionTab):
                self.execution_tab.refresh_test_cases()
            elif isinstance(active_widget, LogViewer):
                active_widget.refresh()
            elif isinstance(active_widget, TFigViewer):
                active_widget.refresh()

    def _save_last_tab(self, index: int):
        try:
            prefs = {}
            if os.path.exists(self.controller.preferences_path):
                with open(self.controller.preferences_path, 'r', encoding='utf-8') as f:
                    prefs = json.load(f)
            prefs["last_tab"] = index
            with open(self.controller.preferences_path, 'w', encoding='utf-8') as f:
                json.dump(prefs, f, indent=4)
        except Exception:
            pass

    def restore_last_tab(self):
        try:
            if os.path.exists(self.controller.preferences_path):
                with open(self.controller.preferences_path, 'r', encoding='utf-8') as f:
                    prefs = json.load(f)
                tab_index = prefs.get("last_tab", 0)
                if 0 <= tab_index < self.tabs.count():
                    self.tabs.setCurrentIndex(tab_index)
        except Exception:
            pass

    def update_on_load(self):
        self.txt_gendi_cmd.setText(self.controller.file_paths.get("gendi_command") or "")
        self.txt_log_txt.setText(self.controller.file_paths.get("log_txt") or "")
        self.txt_traj_xpf.setText(self.controller.file_paths.get("trajectory_xpf") or "")
        self.txt_gendi_p.setText(self.controller.file_paths.get("gendi_params") or "")
        self.txt_postpro_p.setText(self.controller.file_paths.get("postpro_params") or "")
        self.txt_cloning_t.setText(self.controller.file_paths.get("cloning_template") or "")
            
        if self.controller.active_input_stream == "gendi_command": self.rad_gendi.setChecked(True)
        elif self.controller.active_input_stream == "log_txt": self.rad_log.setChecked(True)
        elif self.controller.active_input_stream == "trajectory_xpf": self.rad_traj.setChecked(True)
        
        self.txt_gendi_cmd.setStyleSheet(self.orange_style if self.controller.active_input_stream == "gendi_command" else "")
        self.txt_log_txt.setStyleSheet(self.orange_style if self.controller.active_input_stream == "log_txt" else "")
        self.txt_traj_xpf.setStyleSheet(self.orange_style if self.controller.active_input_stream == "trajectory_xpf" else "")