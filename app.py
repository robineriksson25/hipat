import sys
import os
from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QTabWidget, QLabel, QPushButton, QGroupBox, QFileDialog, QRadioButton, 
    QButtonGroup, QLineEdit, QMessageBox, QTextBrowser
)

# Native PySide6 PDF Engine Imports (with safety fallback handling)
try:
    from PySide6.QtPdf import QPdfDocument
    from PySide6.QtPdfWidgets import QPdfView
    PDF_SUPPORTED = True
except ImportError:
    PDF_SUPPORTED = False

# Core Modular Subcomponents
from editors.suite_config_editor import SuiteConfigEditor
from editors.analysis_editor import AnalysisEditor

class IxTasteTabbedStudio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("IxTaste Production Pipeline Studio")
        self.resize(1300, 850)
        
        # Central Shared Pipeline State Variables
        self.workspace_scenarios = ["Default_Highway_Env", "Standard_Braking_Profile"]
        self.active_input_stream = "gendi_command"  # default toggle state
        
        self.file_paths = {
            "gendi_command": None,
            "log_txt": None,
            "trajectory_xpf": None,
            "config_xml": None,
            "gendi_params": None,
            "postpro_params": None
        }

        # Global UI Styling Sheets
        self.orange_style = "background-color: #ffe6cc; border: 1px solid #d79b00; font-weight: bold; padding: 6px; border-radius: 3px;"
        self.blue_style = "background-color: #dae8fc; border: 1px solid #6c8ebf; padding: 6px; border-radius: 3px;"
        self.green_style = "background-color: #21ba45; color: white; font-weight: bold; font-size: 15px; padding: 12px; border-radius: 4px;"

        # Setup Core Tab Framework
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        
        # Build and Attach the 4 Explicit Tabs
        self.tab_inputs = self.build_inputs_tab()
        self.tab_suite = SuiteConfigEditor("Scenario Config", self.register_scenario, self.fetch_scenarios)
        self.tab_analysis = AnalysisEditor("Test Case Config", self.fetch_scenarios)
        self.tab_execution = self.build_execution_tab()

        self.tabs.addTab(self.tab_inputs, "1. Input Streams & Files")
        self.tabs.addTab(self.tab_suite, "2. Suite Config Editor")
        self.tabs.addTab(self.tab_analysis, "3. Analysis Editor")
        self.tabs.addTab(self.tab_execution, "4. Pipeline Run & Report")

        # Sync registry manifest automatically when user hops over to the Analysis tab
        self.tabs.currentChanged.connect(self.handle_tab_changed)

    # =========================================================================
    # TAB 1: INPUT STREAMS & DATA CONFIGURATION
    # =========================================================================
    def build_inputs_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        # Section A: Exclusive Stream Selector
        stream_group = QGroupBox("Primary Execution Stream Toggle")
        stream_layout = QVBoxLayout(stream_group)
        stream_layout.addWidget(QLabel("Select which source track drives the execution pipeline processing block:"))

        radio_layout = QHBoxLayout()
        self.rad_gendi = QRadioButton("gendi_command.xml")
        self.rad_log = QRadioButton("log.txt")
        self.rad_traj = QRadioButton("trajectory.xpf")
        
        self.rad_gendi.setChecked(True)
        
        self.stream_button_group = QButtonGroup(self)
        for rad, key in [(self.rad_gendi, "gendi_command"), (self.rad_log, "log_txt"), (self.rad_traj, "trajectory_xpf")]:
            self.stream_button_group.addButton(rad)
            radio_layout.addWidget(rad)
        
        self.stream_button_group.buttonClicked.connect(self.sync_active_stream_state)
        stream_layout.addLayout(radio_layout)
        layout.addWidget(stream_group)

        # Section B: File Picker Controls Form Map
        files_group = QGroupBox("Source Code & Configuration File Bindings")
        form = QFormLayout(files_group)
        form.setVerticalSpacing(12)

        # 1. Primary Toggled Stream Files Group
        self.txt_gendi_cmd = QLineEdit()
        btn_browse_gendi = QPushButton("Browse...")
        btn_browse_gendi.clicked.connect(lambda: self.pick_file("gendi_command", self.txt_gendi_cmd, "XML Files (*.xml)"))
        form.addRow("gendi_command.xml File Source:", self.create_file_row(self.txt_gendi_cmd, btn_browse_gendi))

        self.txt_log_txt = QLineEdit()
        btn_browse_log = QPushButton("Browse...")
        btn_browse_log.clicked.connect(lambda: self.pick_file("log_txt", self.txt_log_txt, "Text Log Files (*.txt)"))
        form.addRow("log.txt Reference Engine Source:", self.create_file_row(self.txt_log_txt, btn_browse_log))

        self.txt_traj_xpf = QLineEdit()
        btn_browse_traj = QPushButton("Browse...")
        btn_browse_traj.clicked.connect(lambda: self.pick_file("trajectory_xpf", self.txt_traj_xpf, "Binary Tracks (*.xpf)"))
        form.addRow("trajectory.xpf Trajectory Input:", self.create_file_row(self.txt_traj_xpf, btn_browse_traj))

        # Divider line
        form.addRow(QLabel("<hr/>"))

        # 2. Master Config XML and Underlying Engine Parameter Frameworks
        self.txt_config_xml = QLineEdit()
        btn_browse_config = QPushButton("Browse...")
        btn_browse_config.clicked.connect(lambda: self.pick_file("config_xml", self.txt_config_xml, "XML System Configurations (*.xml)"))
        form.addRow("config.xml Target Context Mapping:", self.create_file_row(self.txt_config_xml, btn_browse_config))

        self.txt_gendi_p = QLineEdit()
        btn_browse_gendi_p = QPushButton("Browse...")
        btn_browse_gendi_p.clicked.connect(lambda: self.pick_file("gendi_params", self.txt_gendi_p, "XML Parameters (*.xml)"))
        form.addRow("gendi_params.xml Logic Modifiers:", self.create_file_row(self.txt_gendi_p, btn_browse_gendi_p))

        self.txt_postpro_p = QLineEdit()
        btn_browse_postpro_p = QPushButton("Browse...")
        btn_browse_postpro_p.clicked.connect(lambda: self.pick_file("postpro_params", self.txt_postpro_p, "XML Parameters (*.xml)"))
        form.addRow("postpro_params.xml Rules Definition:", self.create_file_row(self.txt_postpro_p, btn_browse_postpro_p))

        layout.addWidget(files_group)
        layout.addStretch()
        
        # Enforce initial styling rules reflecting standard toggles
        self.sync_active_stream_state()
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
        file_path, _ = QFileDialog.getOpenFileName(self, f"Bind Pipeline Resource Target", "", file_filter)
        if file_path:
            self.file_paths[storage_key] = file_path
            line_edit.setText(file_path)

    def sync_active_stream_state(self):
        """Highlights the active driving stream and styles unselected ones as neutral."""
        if self.rad_gendi.isChecked():
            self.active_input_stream = "gendi_command"
            self.txt_gendi_cmd.setStyleSheet(self.orange_style)
            self.txt_log_txt.setStyleSheet("")
            self.txt_traj_xpf.setStyleSheet("")
        elif self.rad_log.isChecked():
            self.active_input_stream = "log_txt"
            self.txt_gendi_cmd.setStyleSheet("")
            self.txt_log_txt.setStyleSheet(self.orange_style)
            self.txt_traj_xpf.setStyleSheet("")
        elif self.rad_traj.isChecked():
            self.active_input_stream = "trajectory_xpf"
            self.txt_gendi_cmd.setStyleSheet("")
            self.txt_log_txt.setStyleSheet("")
            self.txt_traj_xpf.setStyleSheet(self.orange_style)

    # =========================================================================
    # TAB 4: RUN TIME EXECUTION PIPELINE & IN-WINDOW PDF RENDERING
    # =========================================================================
    def build_execution_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(15, 15, 15, 15)

        # Pipeline Command Action Strip
        control_panel = QHBoxLayout()
        btn_run = QPushButton("▶   RUN COMPILATION PIPELINE SEQUENCE")
        btn_run.setStyleSheet(self.green_style)
        btn_run.clicked.connect(self.trigger_pipeline_run)
        control_panel.addWidget(btn_run)
        layout.addLayout(control_panel)

        # Embedded Report Container Area
        self.report_group = QGroupBox("Interactive Compilation Performance Report Preview")
        preview_layout = QVBoxLayout(self.report_group)

        if PDF_SUPPORTED:
            # Native Qt Engineering PDF Document & Canvas Setup
            self.pdf_document = QPdfDocument(self)
            self.pdf_view = QPdfView(self)
            self.pdf_view.setDocument(self.pdf_document)
            self.pdf_view.setPageMode(QPdfView.PageMode.SinglePage) # View individual sheets scrolling down
            preview_layout.addWidget(self.pdf_view)
        else:
            # Robust fallback interface if local environment lacks system binaries
            self.fallback_browser = QTextBrowser()
            self.fallback_browser.setHtml(
                "<div style='text-align: center; margin-top: 50px; color: #555;'>"
                "<h3>Native PySide6 PDF Render Module Unresolved</h3>"
                "<p>The application can still compile your analysis scripts cleanly. Once run complete, "
                "reports will launch outside this runtime via your system default desktop browser engine.</p></div>"
            )
            preview_layout.addWidget(self.fallback_browser)

        layout.addWidget(self.report_group, stretch=1)
        return page

    def trigger_pipeline_run(self):
        print("\n" + "="*60)
        print("🚀 DEPLOYING INTEGRATED IXTASTE PROCESSING PIPELINE SEQUENCE")
        print("="*60)
        print(f"[STREAM TARGET] Driving Input Engine Node: {self.active_input_stream.upper()}")
        print(f"                Mapping Location Path:     {self.file_paths[self.active_input_stream]}")
        print(f"[CONFIGURATION] Global Infrastructure XML: {self.file_paths['config_xml']}")
        print(f"[WORKSPACE]     Scenarios Active:          {self.workspace_scenarios}")
        print("-"*60)
        print("Parsing configurations... Iterating variation sequences... Verification metrics calculated.")
        print("="*60 + "\n")

        # Define the target report output path
        target_pdf = os.path.abspath("ixtaste_execution_report.pdf")
        
        # Simulating automated document creation if none exists for demo runtime testing
        if not os.path.exists(target_pdf):
            print("[SIMULATION] Creating runtime mock PDF document reference...")
            with open(target_pdf, "w") as f:
                f.write("%PDF-1.5 Dummy Document Body Structure For Testing Layout Views")

        # Load the document dynamically into the running interface canvas
        if PDF_SUPPORTED:
            self.pdf_document.load(target_pdf)
            print(f"[GUI ENGINE] Native QPdfDocument pipeline loaded reference location: {target_pdf}")
        else:
            QMessageBox.information(
                self, 
                "Pipeline Run Success", 
                f"Execution sequence completed!\n\nDocument written safely out to disk:\n{target_pdf}"
            )

    # =========================================================================
    # BACKEND CALLBACK MANAGEMENT HANDLERS
    # =========================================================================
    def register_scenario(self, name: str):
        if name not in self.workspace_scenarios:
            self.workspace_scenarios.append(name)
            print(f"[REGISTRY] Shared Array Updated: Added scenario identifier '{name}'")

    def fetch_scenarios(self) -> list:
        return self.workspace_scenarios

    def handle_tab_changed(self, index: int):
        """Forces custom UI child components to refresh data lists when tabs are brought to foreground focus."""
        active_widget = self.tabs.widget(index)
        if isinstance(active_widget, AnalysisEditor):
            active_widget.refresh_available_scenarios()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = IxTasteTabbedStudio()
    window.show()
    sys.exit(app.exec())