from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QCheckBox,
    QPushButton, QListWidget, QGroupBox, QFormLayout, QSpinBox, QMessageBox
)

class SuiteConfigEditor(QWidget):
    def __init__(self, node_name: str, add_scenario_callback, get_scenarios_callback, run_callback=None):
        super().__init__()
        self.node_name = node_name
        self.add_scenario_callback = add_scenario_callback
        self.get_scenarios_callback = get_scenarios_callback
        self.run_generator_logic = run_callback
        
        main_layout = QHBoxLayout(self)
        
        # ---------------------------------------------------------------------
        # LEFT COLUMN: Scenario Identity & Master Workspace Registry
        # ---------------------------------------------------------------------
        left_panel = QVBoxLayout()
        
        create_group = QGroupBox("Scenario Identity Manager")
        create_layout = QVBoxLayout(create_group)
        create_layout.addWidget(QLabel("New Scenario Name:"))
        self.txt_scen_name = QLineEdit()
        self.txt_scen_name.setPlaceholderText("e.g., Atlans_Urban_Outage_Profile")
        create_layout.addWidget(self.txt_scen_name)
        
        btn_create = QPushButton("➕ Save & Register Scenario")
        btn_create.setStyleSheet("background-color: #9673a6; color: white; font-weight: bold; padding: 6px;")
        btn_create.clicked.connect(self.handle_create_scenario)
        create_layout.addWidget(btn_create)
        left_panel.addWidget(create_group)
        
        list_group = QGroupBox("Active Workspace Registry")
        list_layout = QVBoxLayout(list_group)
        self.scen_list_widget = QListWidget()
        list_layout.addWidget(self.scen_list_widget)
        left_panel.addWidget(list_group)
        
        main_layout.addLayout(left_panel, stretch=1)
        
        # ---------------------------------------------------------------------
        # RIGHT COLUMN: True ScenGenerator Configuration Parameters
        # ---------------------------------------------------------------------
        right_panel = QVBoxLayout()
        
        param_group = QGroupBox("ScenGenerator Operational Parameters")
        form_layout = QFormLayout(param_group)
        
        # 1. Variant Count (n)
        self.spin_n = QSpinBox()
        self.spin_n.setRange(1, 100)
        self.spin_n.setValue(2)
        form_layout.addRow("Number of Variants (n):", self.spin_n)
        
        # 2. Zero Velocity Updates Boolean Switch (trZupt)
        self.chk_tr_zupt = QCheckBox("Enable Zero Velocity Updates (trZupt)")
        self.chk_tr_zupt.setToolTip("Switches XML base path to 'params_replay_atlans_trzupt.xml'")
        form_layout.addRow("Trajectory Profile:", self.chk_tr_zupt)
        
        # 3. GNSS Cut Simulation Outages Switch (gnssCuts)
        self.chk_gnss_cuts = QCheckBox("Simulate Timed GNSS Cuts (gnssCuts)")
        self.chk_gnss_cuts.setToolTip("Applies 5-minute outages across predefined timestamp intervals")
        form_layout.addRow("Signal Constraints:", self.chk_gnss_cuts)
        
        # 4. GPS Correlated Noise Model Selector (gpsCorrNoise)
        self.chk_gps_noise = QCheckBox("Activate Correlated Noise Matrix (gpsCorrNoise)")
        self.chk_gps_noise.setChecked(True)
        form_layout.addRow("Error Modelling:", self.chk_gps_noise)
        
        # 5. Gyrometer Injected Variances Switch (gyroError)
        self.chk_gyro_err = QCheckBox("Inject Gyroscope Stochastics (gyroError)")
        self.chk_gyro_err.setChecked(True)
        form_layout.addRow("IMU Gyro Hardware:", self.chk_gyro_err)
        
        # 6. Accelerometer Injected Variances Switch (accError)
        self.chk_acc_err = QCheckBox("Inject Accelerometer Stochastics (accError)")
        self.chk_acc_err.setChecked(True)
        form_layout.addRow("IMU Accel Hardware:", self.chk_acc_err)
        
        right_panel.addWidget(param_group)
        
        # Action button to validate/package parameters matching AnalysisEditor behavior
        btn_generate = QPushButton("⚡ Package Scenario Generator Payload")
        btn_generate.setStyleSheet("background-color: #21ba45; color: white; font-weight: bold; padding: 10px;")
        btn_generate.clicked.connect(self.handle_local_generation)
        right_panel.addWidget(btn_generate)
        
        right_panel.addStretch()
        main_layout.addLayout(right_panel, stretch=2)
        
        self.refresh_list()

    def handle_create_scenario(self):
        name = self.txt_scen_name.text().strip().replace(" ", "_")
        if not name:
            QMessageBox.warning(self, "Invalid Name", "Scenario name cannot be empty.")
            return
        if name in self.get_scenarios_callback():
            QMessageBox.warning(self, "Duplicate Name", f"'{name}' already exists in workspace.")
            return
            
        self.add_scenario_callback(name)
        self.txt_scen_name.clear()
        self.refresh_list()
        
    def handle_local_generation(self):
        """
        Extracts execution states directly into the dictionary format
        expected by the ScenGenerator script environment.
        """
        payload = {
            "n": self.spin_n.value(),
            "trZupt": self.chk_tr_zupt.isChecked(),
            "gnssCuts": self.chk_gnss_cuts.isChecked(),
            "gpsCorrNoise": self.chk_gps_noise.isChecked(),
            "gyroError": self.chk_gyro_err.isChecked(),
            "accError": self.chk_acc_err.isChecked()
        }
        
        summary = (
            f"Parsed Scenario Generation Profile:\n\n"
            f"Variant Loops (n): {payload['n']}\n"
            f"Zero Velocity Profile (trZupt): {payload['trZupt']}\n"
            f"GNSS Outages Active (gnssCuts): {payload['gnssCuts']}\n"
            f"Correlated Noise Model (gpsCorrNoise): {payload['gpsCorrNoise']}\n"
            f"Gyrometer Stochastic State (gyroError): {payload['gyroError']}\n"
            f"Accelerometer Stochastic State (accError): {payload['accError']}\n\n"
            f"Base Template Path Target: "
            f"{'params_replay_atlans_trzupt.xml' if payload['trZupt'] else 'params_replay_atlans.xml'}"
        )
        
        if self.run_generator_logic:
            self.run_generator_logic(payload)
        else:
            QMessageBox.information(self, "ScenGenerator Payload Packaged", summary)

    def refresh_list(self):
        self.scen_list_widget.clear()
        self.scen_list_widget.addItems(self.get_scenarios_callback())