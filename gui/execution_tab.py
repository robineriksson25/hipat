from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QListWidget, QGroupBox, QAbstractItemView,
                               QCheckBox, QPushButton, QTextBrowser, QMessageBox, QGridLayout, QFrame, 
                               QProgressBar, QLabel, QFileDialog) # Added QFileDialog here
from PySide6.QtCore import Qt
from pathlib import Path
import json, os, shutil # Added shutil for copying files

try:
    from PySide6.QtPdf import QPdfDocument
    from PySide6.QtPdfWidgets import QPdfView
    PDF_SUPPORTED = True
except ImportError:
    PDF_SUPPORTED = False

from controllers.main_controller import Controller
from linker.monitor import Monitor
from linker.xml_helper import DEFAULT_SKIPS
class ExecutionTab(QWidget):
    """UI tab for running test pipelines, tracking progress, and previewing PDF reports."""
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
        exec_options = list(DEFAULT_SKIPS.keys())
        self.checkboxes: dict[str, QCheckBox] = {}
        columns = 3

        for index, item_name in enumerate(exec_options):
            row = index // columns
            col = index % columns
            
            checkbox = QCheckBox(item_name)
            checkbox.setChecked(DEFAULT_SKIPS[item_name] == "yes")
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

        self.btn_run_remote = QPushButton("Run Remote")
        self.btn_run_remote.setStyleSheet("""
            QPushButton { background-color: #2185d0; color: white; font-weight: bold; font-size: 15px; padding: 12px; border-radius: 4px; }
            QPushButton:disabled { background-color: #a0a0a0; color: #d0d0d0; }
        """)
        self.btn_run_remote.clicked.connect(self.controller.trigger_remote_pipeline_run)

        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setStyleSheet("""
            QPushButton { background-color: #db2828; color: white; font-weight: bold; font-size: 15px; padding: 12px; border-radius: 4px; }
            QPushButton:disabled { background-color: #a0a0a0; color: #d0d0d0; }
        """)
        self.btn_stop.clicked.connect(self.stop_execution)
        self.btn_stop.setEnabled(False)

        self.btn_remote_config = QPushButton("Configure Remote...")
        self.btn_remote_config.clicked.connect(self._open_remote_config)

        btn_layout = QHBoxLayout()
        btn_layout.addWidget(self.btn_run)
        btn_layout.addWidget(self.btn_run_remote)
        btn_layout.addWidget(self.btn_stop)

        exec_control_layout.addWidget(tc_group)
        exec_control_layout.addLayout(exec_config_layout)
        exec_control_layout.addWidget(hline)
        exec_control_layout.addWidget(setall)
        exec_control_layout.addLayout(btn_layout)
        exec_control_layout.addWidget(self.btn_remote_config)
        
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

        # --- Added Download Button here ---
        self.btn_download = QPushButton("Download PDF Report")
        self.btn_download.setIcon(self.style().standardIcon(self.style().StandardPixmap.SP_DialogSaveButton))
        self.btn_download.setStyleSheet("""
            QPushButton { font-weight: bold; padding: 8px; margin-top: 5px; }
        """)
        self.btn_download.clicked.connect(self.download_pdf)
        preview_layout.addWidget(self.btn_download)
        # ----------------------------------

        layout.addWidget(self.report_group, stretch=3)
    
    def pdf_cleanup(self):
        if PDF_SUPPORTED:
            del self.pdf_view
            self.pdf_document.close()
            del self.pdf_document

    def _get_target_pdf_path(self) -> Path | None:
        """Helper to discover the generated PDF file path."""
        if not self.controller.has_project:
            return None
        projPath = Path(self.controller.current_project_path)
        results_dir = projPath / "results"
        if not results_dir.exists():
            return None
        try:
            subdir = next(d for d in results_dir.iterdir() if d.is_dir())
        except StopIteration:
            return None

        matches = list((subdir / "report").glob(f"ALIX_{projPath.name}.pdf"))
        return matches[0] if matches else None

    def show_pdf(self):
        target_pdf = self._get_target_pdf_path()
        if not target_pdf:
            return

        if PDF_SUPPORTED and hasattr(self, 'pdf_document'):
            self.pdf_document.load(str(target_pdf))
        else:
            QMessageBox.information(self, "Pipeline Run", f"File rendered outside browser framework context to:\n{target_pdf}")
    
    def download_pdf(self):
        """Prompts the user to save the PDF report to a chosen location."""
        target_pdf = self._get_target_pdf_path()
        
        if not target_pdf or not target_pdf.exists():
            QMessageBox.warning(self, "Download Error", "No generated PDF report was found to download.")
            return

        # Prompt user for destination file path
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save PDF Report As",
            str(Path.home() / target_pdf.name),
            "PDF Files (*.pdf)"
        )
        
        if save_path:
            try:
                shutil.copy(target_pdf, save_path)
                QMessageBox.information(self, "Success", f"Report saved successfully to:\n{save_path}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to save the PDF report:\n{str(e)}")

    def refresh_test_cases(self):
        """Reload the test case list from the controller."""
        self.execution_tc_list.clear()
        tcs = self.controller.get_available_test_cases()
        self.execution_tc_list.addItems(tcs)

    def reset_for_new_project(self):
        """Full reset of the execution tab for a new/different project."""
        self.execution_tc_list.clear()
        self._reset_execution_ui()
        if PDF_SUPPORTED and hasattr(self, 'pdf_document'):
            self.pdf_document.close()

    def handle_execution_selection_changed(self):
        selected_tcs = [item.text() for item in self.execution_tc_list.selectedItems()]
        self.resolve_dependencies(selected_tcs)

    def resolve_dependencies(self, selected_test_cases: list) -> list:
        """Collect all scenario dependencies required by the selected test cases."""
        tc_dir = os.path.join(self.controller.current_project_path, "testcases")
        required_scenarios = set()
        
        def _collect_scenarios(tc_label):
            tc_filepath = os.path.join(tc_dir, f"{tc_label}.tc.json")
            if not os.path.exists(tc_filepath):
                return
            try:
                with open(tc_filepath, 'r') as f:
                    tc_payload = json.load(f)
                if tc_payload.get("type") == "compare":
                    for ref_tc in tc_payload.get("compare_tcs", []):
                        _collect_scenarios(ref_tc)
                else:
                    for s in tc_payload.get("listInputScen", []):
                        required_scenarios.add(s)
            except Exception:
                pass

        for tc_label in selected_test_cases:
            _collect_scenarios(tc_label)

        return sorted(list(required_scenarios))

    def get_exec_options(self):
        return {name: box.isChecked() for name, box in self.checkboxes.items()}
    
    def skips_toggle(self, state):
        checked = (state == Qt.CheckState.Checked)
        for box in self.checkboxes.values():
            box.setChecked(checked)

    def on_exec_start(self, resume: bool = False, remote: bool = False):
        """Prepare UI for an active run and start the log monitor."""
        self.controller.test_running = True
        self.btn_run.setEnabled(False)
        self.btn_run_remote.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.progress_group.setEnabled(True)
        self.bars["GenDi"].setRange(0, self.controller.n_runs)
        self.bars["PostProIns"].setRange(0, self.controller.n_runs)
        self.bars["XPFNavDiff"].setRange(0, 2 * self.controller.n_runs)
        if not remote:
            self._monitor = Monitor(self, resume=resume)
            self._monitor.observe()

    def on_exec_finished(self):
        """Handle pipeline completion: reset UI and refresh the PDF preview."""
        if not self.controller.test_running:
            return
        self.controller.test_running = False
        self._reset_execution_ui()
        # Automatically update/refresh preview window on complete if file arrived
        self.show_pdf() 

    def stop_execution(self):
        """Kill the running process and reset the execution UI."""
        self.controller.kill_running_process()
        self._reset_execution_ui()

    def _reset_execution_ui(self):
        self.btn_run.setEnabled(True)
        self.btn_run_remote.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.progress_group.setEnabled(False)
        for bar in self.bars.values():
            bar.setValue(0)

    def _open_remote_config(self):
        if not self.controller.has_project:
            QMessageBox.warning(self, "No Project", "Open or create a project first.")
            return
        from gui.remote_config_dialog import RemoteConfigDialog
        dialog = RemoteConfigDialog(self.controller.current_project_path, parent=self)
        dialog.exec()

    def update_progress(self, gendi, ppins, navdiff):
        """Update progress bars from monitor signal."""
        if not self.controller.test_running:
            return
        self.bars["GenDi"].setValue(gendi)
        self.bars["PostProIns"].setValue(ppins)
        self.bars["XPFNavDiff"].setValue(navdiff)