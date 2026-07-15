import os
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QTabWidget, QLabel, QPushButton, QGroupBox, QFileDialog, QRadioButton, 
    QButtonGroup, QLineEdit, QMessageBox, QTextBrowser, QListWidget, QAbstractItemView, QCheckBox, QSizePolicy
)
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from controllers.main_controller import Controller
try:
    from PySide6.QtPdf import QPdfDocument
    from PySide6.QtPdfWidgets import QPdfView
    PDF_SUPPORTED = True
except ImportError:
    PDF_SUPPORTED = False

from gui.editors.suite_config_editor import SuiteConfigEditor
from gui.editors.analysis_editor import AnalysisEditor
from pathlib import Path

class HiPATStudio(QMainWindow):
    def __init__(self, controller: Controller):
        super().__init__()
        self.controller = controller
        self.controller.app = self

        self.update_window_title()
        self.resize(1300, 850)

        self.orange_style = "background-color: #ffe6cc; border: 1px solid #d79b00; font-weight: bold; padding: 6px; border-radius: 3px;"
        self.green_style = "background-color: #21ba45; color: white; font-weight: bold; font-size: 15px; padding: 12px; border-radius: 4px;"

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        
        self.tab_inputs = self.build_inputs_tab()
        
        # FIX: Pass the actual sub-controllers instead of descriptive string titles!
        self.tab_suite = SuiteConfigEditor(self.controller)
        self.tab_analysis = AnalysisEditor(self.controller)
        
        self.tab_execution = self.build_execution_tab()

        self.tabs.addTab(self.tab_inputs, "Dependencies")
        self.tabs.addTab(self.tab_suite, "Scenarios")
        self.tabs.addTab(self.tab_analysis, "Test Cases")
        self.tabs.addTab(self.tab_execution, "Execution")

        self.tabs.currentChanged.connect(self.handle_tab_changed)
        self.create_menu_actions()

        controller.save_vs_load()
        self.tab_suite.refresh_list()

    def update_window_title(self):
            # Parse the directory name properly
            folder_name = os.path.basename(self.controller.current_project_path.rstrip("/\\"))
            self.setWindowTitle(f"HiPAT - [{folder_name}]")

    def create_menu_actions(self):
        menu = self.menuBar().addMenu("&Project")
        act_save = menu.addAction("💾 Save Master Project")
        act_save.setShortcut("Ctrl+S")
        act_save.triggered.connect(lambda: self.controller.save_project_payload())
        
        act_save_as = menu.addAction("📝 Save Project As...")
        act_save_as.triggered.connect(self.handle_save_project_as)


    def handle_save_project_as(self):
        path = QFileDialog.getExistingDirectory(self, "Select or Create an Empty Folder for Project Export Location")
        if path:
            self.controller.current_project_path = path
            self.update_window_title()
            self.controller.save_project_payload()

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

        self.txt_traj_xpf = QLineEdit()
        btn_traj = QPushButton("Browse...")
        btn_traj.clicked.connect(
            lambda: self.pick_file("trajectory_xpf", self.txt_traj_xpf, "Binary Tracks (*.xpf)")
        )
        input_form.addRow(
            "Trajectory XPF File:",
            self.create_file_row(self.txt_traj_xpf, btn_traj),
        )

        inputs_layout.addLayout(input_form)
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

    def build_execution_tab(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        
        # Selection layout for tracking test cases and scenario resolution
        left_layout = QVBoxLayout()
        
        tc_group = QGroupBox("Select Test Cases to Run")
        tc_lay = QVBoxLayout(tc_group)
        self.execution_tc_list = QListWidget()
        self.execution_tc_list.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self.execution_tc_list.itemSelectionChanged.connect(self.handle_execution_selection_changed)
        tc_lay.addWidget(self.execution_tc_list)
        left_layout.addWidget(tc_group, stretch=1)
        
        layout.addLayout(left_layout, stretch = 1)
        
        command_layout = QHBoxLayout()
        self.skipBox = QCheckBox("Enable Skips")

        btn_run = QPushButton("Run")
        btn_run.setStyleSheet(self.green_style)
        btn_run.clicked.connect(self.controller.trigger_pipeline_run)
        command_layout.addWidget(btn_run, stretch = 4)
        command_layout.addWidget(self.skipBox, stretch=1)

        left_layout.addLayout(command_layout, stretch=3)
        self.report_group = QGroupBox("Report Preview")
        preview_layout = QVBoxLayout(self.report_group)

        if PDF_SUPPORTED:
            self.pdf_document = QPdfDocument(self)
            self.pdf_view = QPdfView(self)
            self.pdf_view.setDocument(self.pdf_document)
            self.pdf_view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
            self.pdf_view.setPageMode(QPdfView.PageMode.MultiPage)
            preview_layout.addWidget(self.pdf_view)
            self.show_pdf()
        else:
            self.fallback_browser = QTextBrowser()
            self.fallback_browser.setHtml("<h3 style='text-align:center; margin-top:50px;'>Native PDF Module Missing</h3>")
            preview_layout.addWidget(self.fallback_browser)

        layout.addWidget(self.report_group, stretch=3)
        return page

    def show_pdf(self):
        projPath = Path(self.controller.current_project_path)
        results_dir = Path.joinpath(projPath, "results")
        if not results_dir.exists():
            return
        subdir = next(d for d in results_dir.iterdir() if d.is_dir())

        matches = list((subdir / "report").glob(f"ALIX_{projPath.name}.pdf"))

        if len(matches) != 1:
            raise RuntimeError(f"Expected one matching PDF, found {len(matches)}.")

        target_pdf = matches[0]

        if PDF_SUPPORTED:
            self.pdf_document.load(str(target_pdf))
        else:
            QMessageBox.information(self, "Pipeline Run", f"File rendered outside browser framework context to:\n{target_pdf}")

    def handle_tab_changed(self, index: int):
            active_widget = self.tabs.widget(index)
            if isinstance(active_widget, AnalysisEditor):
                active_widget.refresh_available_scenarios()
            elif isinstance(active_widget, SuiteConfigEditor):
                active_widget.refresh_list()
            elif index == 3: # Execution Tab UI Index Context
                self.refresh_execution_tab_test_cases()

    def refresh_execution_tab_test_cases(self):
        self.execution_tc_list.clear()
        tcs = self.controller.get_available_test_cases()
        self.execution_tc_list.addItems(tcs)

    def handle_execution_selection_changed(self):
        selected_tcs = [item.text() for item in self.execution_tc_list.selectedItems()]
        resolved_scens = self.controller.resolve_dependencies(selected_tcs)

    def update_on_load(self):
        self.txt_gendi_cmd.setText(self.controller.file_paths.get("gendi_command") or "")
        self.txt_log_txt.setText(self.controller.file_paths.get("log_txt") or "")
        self.txt_traj_xpf.setText(self.controller.file_paths.get("trajectory_xpf") or "")
        self.txt_gendi_p.setText(self.controller.file_paths.get("gendi_params") or "")
        self.txt_postpro_p.setText(self.controller.file_paths.get("postpro_params") or "")
            
        if self.controller.active_input_stream == "gendi_command": self.rad_gendi.setChecked(True)
        elif self.controller.active_input_stream == "log_txt": self.rad_log.setChecked(True)
        elif self.controller.active_input_stream == "trajectory_xpf": self.rad_traj.setChecked(True)
        
        self.txt_gendi_cmd.setStyleSheet(self.orange_style if self.controller.active_input_stream == "gendi_command" else "")
        self.txt_log_txt.setStyleSheet(self.orange_style if self.controller.active_input_stream == "log_txt" else "")
        self.txt_traj_xpf.setStyleSheet(self.orange_style if self.controller.active_input_stream == "trajectory_xpf" else "")