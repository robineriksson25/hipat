from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QComboBox,
    QListWidget, QGroupBox, QFormLayout, QSpinBox, QMessageBox, QAbstractItemView
)

class AnalysisEditor(QWidget):
    def __init__(self, node_name: str, get_scenarios_callback):
        super().__init__()
        self.node_name = node_name
        self.get_scenarios_callback = get_scenarios_callback
        
        main_layout = QHBoxLayout(self)
        
        # ---------------------------------------------------------------------
        # LEFT COLUMN: Scenario Importer Subsystem (Feeds listInputScen)
        # ---------------------------------------------------------------------
        left_panel = QVBoxLayout()
        
        import_group = QGroupBox("Import Scenario Environment")
        import_layout = QVBoxLayout(import_group)
        import_layout.addWidget(QLabel("Select scenario tracks to pull in:"))
        
        self.import_list_widget = QListWidget()
        self.import_list_widget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        import_layout.addWidget(self.import_list_widget)
        
        btn_import = QPushButton("📥 Import Selected")
        btn_import.setStyleSheet("background-color: #6c8ebf; color: white; font-weight: bold; padding: 6px;")
        btn_import.clicked.connect(self.handle_import)
        import_layout.addWidget(btn_import)
        left_panel.addWidget(import_group)
        
        active_group = QGroupBox("Test Case Track Manifest (listInputScen)")
        active_layout = QVBoxLayout(active_group)
        self.active_scenarios_list = QListWidget()
        active_layout.addWidget(self.active_scenarios_list)
        left_panel.addWidget(active_group)
        
        main_layout.addLayout(left_panel, stretch=1)
        
        # ---------------------------------------------------------------------
        # RIGHT COLUMN: True TestCaseGenerator Configuration Properties
        # ---------------------------------------------------------------------
        right_panel = QVBoxLayout()
        
        eval_group = QGroupBox("TestCaseGenerator Structural Variables")
        form_layout = QFormLayout(eval_group)
        
        # 1. Label Identifier
        self.txt_label = QLineEdit()
        self.txt_label.setPlaceholderText("e.g., Run_v1_Beta")
        form_layout.addRow("Execution Label:", self.txt_label)
        
        # 2. Evaluation Direction (Maps to DIRECTIONS mapping)
        self.combo_direction = QComboBox()
        self.combo_direction.addItems(["merge", "forward", "backward"])
        form_layout.addRow("Navigation Stream Direction:", self.combo_direction)
        
        # 3. N-Sigma Tolerance Threshold
        self.spin_n_sigma = QSpinBox()
        self.spin_n_sigma.setRange(1, 20)
        self.spin_n_sigma.setValue(5)
        form_layout.addRow("Statistical Variance (n_sigma):", self.spin_n_sigma)
        
        # 4. String Time Slicing Context Window
        self.txt_time_slice = QLineEdit()
        self.txt_time_slice.setText("[120:]")
        form_layout.addRow("Array Time Slice Constraint:", self.txt_time_slice)
        
        right_panel.addWidget(eval_group)
        
        # 5. Multiselect Sub-Arrays for Target Variables & Plot Engines
        var_plot_group = QGroupBox("Vector Variables & Plot Types Extraction")
        var_plot_layout = QVBoxLayout(var_plot_group)
        
        var_plot_layout.addWidget(QLabel("Target Evaluator Variables (vars):"))
        self.list_vars = QListWidget()
        self.list_vars.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        # Seeded default representation fields of VAR_DEFS_PVA
        for var_item in ["Position_X", "Position_Y", "Velocity_N", "Velocity_E", "Attitude_Roll", "Attitude_Pitch"]:
            self.list_vars.addItem(var_item)
            # Default to tracking everything
            self.list_vars.item(self.list_vars.count() - 1).setSelected(True)
        var_plot_layout.addWidget(self.list_vars)
        
        var_plot_layout.addWidget(QLabel("Visualization Typologies (plots):"))
        self.list_plots = QListWidget()
        self.list_plots.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        for plot_item in ["TimeSeries", "ErrorCDF", "NormErrorCDF", "SigmaBound", "SpectralDensity"]:
            self.list_plots.addItem(plot_item)
        var_plot_layout.addWidget(self.list_plots)
        
        right_panel.addWidget(var_plot_group)
        
        # Runtime Data Package Verification Context Utility
        btn_validate_setup = QPushButton("⚡ Package Generator Payload Context")
        btn_validate_setup.setStyleSheet("background-color: #21ba45; color: white; font-weight: bold; padding: 8px;")
        btn_validate_setup.clicked.connect(self.compile_generator_payload)
        right_panel.addWidget(btn_validate_setup)
        
        main_layout.addLayout(right_panel, stretch=2)
        
        self.refresh_available_scenarios()

    def refresh_available_scenarios(self):
        self.import_list_widget.clear()
        self.import_list_widget.addItems(self.get_scenarios_callback())

    def handle_import(self):
        selected_items = self.import_list_widget.selectedItems()
        if not selected_items:
            QMessageBox.information(self, "Selection Empty", "Please choose a workspace scenario to import.")
            return
            
        for item in selected_items:
            scen_name = item.text()
            existing_items = [self.active_scenarios_list.item(i).text() for i in range(self.active_scenarios_list.count())]
            if scen_name not in existing_items:
                self.active_scenarios_list.addItem(scen_name)

    def compile_generator_payload(self) -> dict:
        """
        Extracts structural states directly into the dictionary format
        expected by the TestCaseGenerator script.
        """
        selected_scenarios = [self.active_scenarios_list.item(i).text() for i in range(self.active_scenarios_list.count())]
        selected_vars = [item.text() for item in self.list_vars.selectedItems()]
        selected_plots = [item.text() for item in self.list_plots.selectedItems()]
        
        payload = {
            "label": self.txt_label.text().strip(),
            "direction": self.combo_direction.currentText(),
            "n_sigma": self.spin_n_sigma.value(),
            "timeSlice": self.txt_time_slice.text().strip(),
            "vars": selected_vars,
            "plots": selected_plots,
            "listInputScen": selected_scenarios if selected_scenarios else ["TS_A7"]
        }
        
        # Visual notification verification payload summary out to user
        summary = (
            f"Parsed Script Configuration Structure:\n\n"
            f"Label: '{payload['label']}'\n"
            f"Direction: {payload['direction']}\n"
            f"N-Sigma: {payload['n_sigma']}\n"
            f"Time Slice: {payload['timeSlice']}\n"
            f"Scenarios (listInputScen): {payload['listInputScen']}\n"
            f"Target Variables Count: {len(payload['vars'])}\n"
            f"Plot Charts Active: {len(payload['plots'])}"
        )
        QMessageBox.information(self, "TestCaseGenerator Blueprint Verified", summary)
        return payload