from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QListWidget, QGroupBox, QAbstractItemView, 
                               QCheckBox, QPushButton, QTextBrowser, QMessageBox, QGridLayout, QFrame, QProgressBar, QLabel)
from PySide6.QtCore import Qt
from pathlib import Path
import json, os
try:
    from PySide6.QtPdf import QPdfDocument
    from PySide6.QtPdfWidgets import QPdfView
    PDF_SUPPORTED = True
except ImportError:
    PDF_SUPPORTED = False
from controllers.main_controller import Controller
from linker.monitor import Monitor
class ExecutionTab(QWidget):
    def __init__(self, main_controller: Controller):
        super().__init__()
        self.controller = main_controller
        layout = QHBoxLayout(self)
        
        # Selection layout for tracking test cases and scenario resolution
        left_layout = QVBoxLayout()
        exec_control_layout = QVBoxLayout()
        tc_group = QGroupBox("Select Test Cases to Run")
        tc_lay = QVBoxLayout(tc_group)
        self.execution_tc_list = QListWidget()
        self.execution_tc_list.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self.execution_tc_list.itemSelectionChanged.connect(self.handle_execution_selection_changed)
        tc_lay.addWidget(self.execution_tc_list)

        options_grid = QGridLayout()
        exec_config_layout = QVBoxLayout()
        options_grid.setSpacing(10)  # Clean spacing between checkboxes
        exec_options = ['skipPPinsRun', 'skipXpfNavDiffRun', 'skipGenDiRun', 'skipXpf2pyRun', 'skipParamGen']
        self.checkboxes: dict[str, QCheckBox] = {}
        columns = 3

        for index, item_name in enumerate(exec_options):
            row = index // columns
            col = index % columns
            
            checkbox = QCheckBox(item_name)
            self.checkboxes[item_name] = checkbox
            
            options_grid.addWidget(checkbox, row, col)

        exec_config_layout.addLayout(options_grid)
        setall = QCheckBox("Toggle all skips")
        setall.checkStateChanged.connect(self.skips_toggle)
        
        hline = QFrame()
        hline.setFrameShape(QFrame.Shape.HLine)
        hline.setFrameShadow(QFrame.Shadow.Sunken)
        
        self.btn_run = QPushButton("Run")
        self.btn_run.setStyleSheet("""
            QPushButton { background-color: #21ba45; color: white; font-weight: bold; font-size: 15px; padding: 12px; border-radius: 4px; }
            QPushButton:disabled { background-color: #a0a0a0; color: #d0d0d0; }
        """)
        self.btn_run.clicked.connect(self.controller.trigger_pipeline_run)

        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setStyleSheet("""
            QPushButton { background-color: #db2828; color: white; font-weight: bold; font-size: 15px; padding: 12px; border-radius: 4px; }
            QPushButton:disabled { background-color: #a0a0a0; color: #d0d0d0; }
        """)
        self.btn_stop.clicked.connect(self.stop_execution)
        self.btn_stop.setEnabled(False)

        btn_layout = QHBoxLayout()
        btn_layout.addWidget(self.btn_run)
        btn_layout.addWidget(self.btn_stop)

        exec_control_layout.addWidget(tc_group)
        exec_control_layout.addLayout(exec_config_layout)
        exec_control_layout.addWidget(hline)
        exec_control_layout.addWidget(setall)
        exec_control_layout.addLayout(btn_layout)
        
        left_layout.addLayout(exec_control_layout)
        
        self.progress_group = QGroupBox("Execution Progress")
        self.progress_group.setEnabled(False)
        progress_layout = QVBoxLayout(self.progress_group)
        progress_layout.setSpacing(10)

        self.bars = {}
        bar_names = ["GenDi", "PostProIns", "XPFNavDiff"]
        for label_text in bar_names:
            lbl = QLabel(label_text)
            pbar = QProgressBar()
            pbar.setValue(0)
            pbar.setTextVisible(True)
            pbar.setStyleSheet("""
                QProgressBar {
                    border: 1px solid #bbb;
                    border-radius: 4px;
                    text-align: center;
                    background-color: #f3f3f3;
                    height: 18px;
                }
                QProgressBar::chunk {
                    background-color: #21ba45;
                    border-radius: 3px;
                }
            """)
            progress_layout.addWidget(lbl)
            progress_layout.addWidget(pbar)
            self.bars[label_text] = pbar

        left_layout.addWidget(self.progress_group)
        layout.addLayout(left_layout, stretch = 1)

        self.report_group = QGroupBox("Report Preview")
        preview_layout = QVBoxLayout(self.report_group)

        if PDF_SUPPORTED:
            self.pdf_document = QPdfDocument()
            self.pdf_view = QPdfView()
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
    
    def pdf_cleanup(self):
        if PDF_SUPPORTED:
            del self.pdf_view
            self.pdf_document.close()
            del self.pdf_document

    def show_pdf(self):
        if not self.controller.has_project:
            return
        projPath = Path(self.controller.current_project_path)
        results_dir = Path.joinpath(projPath, "results")
        if not results_dir.exists():
            return
        subdir = next(d for d in results_dir.iterdir() if d.is_dir())

        matches = list((subdir / "report").glob(f"ALIX_{projPath.name}.pdf"))

        if not matches:
            return
        
        target_pdf = matches[0]

        if PDF_SUPPORTED:
            self.pdf_document.load(str(target_pdf))
        else:
            QMessageBox.information(self, "Pipeline Run", f"File rendered outside browser framework context to:\n{target_pdf}")
    
    def refresh_test_cases(self):
        self.execution_tc_list.clear()
        tcs = self.controller.get_available_test_cases()
        self.execution_tc_list.addItems(tcs)

    def handle_execution_selection_changed(self):
        selected_tcs = [item.text() for item in self.execution_tc_list.selectedItems()]
        self.resolve_dependencies(selected_tcs)

    def resolve_dependencies(self, selected_test_cases: list) -> list:
        tc_dir = os.path.join(self.controller.current_project_path, "testcases")
        required_scenarios = set()
        
        for tc_label in selected_test_cases:
            tc_filepath = os.path.join(tc_dir, f"{tc_label}.tc.json")
            if os.path.exists(tc_filepath):
                try:
                    with open(tc_filepath, 'r') as f:
                        tc_payload = json.load(f)
                        scens = tc_payload.get("listInputScen", []) # Extract target input arrays
                        for s in scens:
                            required_scenarios.add(s)
                except Exception:
                    pass

        return sorted(list(required_scenarios))

    def get_exec_options(self):
        return {name: box.isChecked() for name, box in self.checkboxes.items()}
    
    def skips_toggle(self, state):
        checked = (state == Qt.CheckState.Checked)
        for box in self.checkboxes.values():
            box.setChecked(checked)

    def on_exec_start(self, resume: bool = False):
        self.controller.test_running = True
        self.btn_run.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.progress_group.setEnabled(True)
        self.bars["GenDi"].setRange(0, self.controller.n_runs)
        self.bars["PostProIns"].setRange(0, self.controller.n_runs)
        self.bars["XPFNavDiff"].setRange(0, 2 * self.controller.n_runs)
        self._monitor = Monitor(self, resume=resume)
        self._monitor.observe()

    def on_exec_finished(self):
        if not self.controller.test_running:
            return
        self.controller.test_running = False
        self._reset_execution_ui()

    def stop_execution(self):
        self.controller.kill_running_process()
        self._reset_execution_ui()

    def _reset_execution_ui(self):
        self.btn_run.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.progress_group.setEnabled(False)
        for bar in self.bars.values():
            bar.setValue(0)

    def update_progress(self, gendi, ppins, navdiff):
        if not self.controller.test_running:
            return
        self.bars["GenDi"].setValue(gendi)
        self.bars["PostProIns"].setValue(ppins)
        self.bars["XPFNavDiff"].setValue(navdiff)