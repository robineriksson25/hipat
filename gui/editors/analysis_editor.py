import json
import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QComboBox,
    QListWidget, QGroupBox, QFormLayout, QSpinBox, QCheckBox, QMessageBox, QAbstractItemView, QFileDialog, QMenu
)
from PySide6.QtCore import Qt
from controllers.main_controller import Controller
from backend.variables import VAR_DEFS_PVA, VAR_DEFS
from backend.plotters import PlotType
class AnalysisEditor(QWidget):
    """Editor for creating, configuring, and managing test case definitions."""
    def __init__(self, main_controller: Controller):
        super().__init__()
        self.main_controller = main_controller
        self.controller = main_controller.analysisController
        self.get_scenarios_callback = self.main_controller.fetch_scenarios
        self.inject_scenario_callback = self.main_controller.register_scenario
        
        self.create_ui()
        self.refresh_available_scenarios()
        self.refresh_tc_list()

    def create_ui(self):
        main_layout = QHBoxLayout(self)
        
        # LEFT COLUMN: Test Case Workspace Registry
        left_panel = QVBoxLayout()
        create_group = QGroupBox("Test Case Manager")
        create_layout = QVBoxLayout(create_group)
        create_layout.addWidget(QLabel("New Test Case Name:"))
        self.txt_tc_name = QLineEdit()
        self.txt_tc_name.setPlaceholderText("e.g., forward_smoothing")
        create_layout.addWidget(self.txt_tc_name)
        
        btn_create = QPushButton("Create Test Case")
        btn_create.setStyleSheet("background-color: #9673a6; color: white; font-weight: bold; padding: 6px;")
        btn_create.clicked.connect(self.handle_create_test_case)
        create_layout.addWidget(btn_create)
        left_panel.addWidget(create_group)
        
        list_group = QGroupBox("Active Workspace Registry")
        list_layout = QVBoxLayout(list_group)
        self.tc_list_widget = QListWidget()
        self.tc_list_widget.itemClicked.connect(self.handle_tc_item_clicked)
        self.tc_list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tc_list_widget.customContextMenuRequested.connect(self.show_test_case_context_menu)
        list_layout.addWidget(self.tc_list_widget)
        
        file_actions_layout = QHBoxLayout()
        btn_import_tc = QPushButton("Import Test Case JSON")
        btn_import_tc.clicked.connect(self.handle_import_tc_file)
        btn_export_tc = QPushButton("Export Selected JSON")
        btn_export_tc.clicked.connect(self.handle_export_tc_file)
        file_actions_layout.addWidget(btn_import_tc)
        file_actions_layout.addWidget(btn_export_tc)
        list_layout.addLayout(file_actions_layout)
        left_panel.addWidget(list_group)
        
        main_layout.addLayout(left_panel, stretch=1)
        
        # RIGHT COLUMN: Param Configuration Form
        right_panel = QVBoxLayout()
        self.param_group = QGroupBox("TestCase Operational Parameters [No Test Case Selected]")
        form_container = QVBoxLayout(self.param_group)
        
        # Test Case Type selector
        type_layout = QFormLayout()
        self.combo_tc_type = QComboBox()
        self.combo_tc_type.addItems(["standard", "mc_chi2", "compare"])
        self.combo_tc_type.currentIndexChanged.connect(self._on_type_changed)
        type_layout.addRow("Test Case Type:", self.combo_tc_type)
        form_container.addLayout(type_layout)

        # === Standard-mode fields ===
        self.standard_widget = QWidget()
        standard_layout = QVBoxLayout(self.standard_widget)
        standard_layout.setContentsMargins(0, 0, 0, 0)

        # Structural variables
        self.struct_layout = struct_layout = QFormLayout()
        self.combo_direction = QComboBox()
        self.combo_direction.addItems(["merge", "forward", "backward"])
        self.combo_direction.currentIndexChanged.connect(self.auto_commit_current_form)
        struct_layout.addRow("Direction:", self.combo_direction)
        
        self.spin_n_sigma = QSpinBox()
        self.spin_n_sigma.setRange(1, 20)
        self.spin_n_sigma.setValue(5)
        self.spin_n_sigma.valueChanged.connect(self.auto_commit_current_form)
        struct_layout.addRow("N Sigma Bounds:", self.spin_n_sigma)

        
        self.txt_time_slice = QLineEdit()
        self.txt_time_slice.setText("[120::]")
        self.txt_time_slice.textChanged.connect(self.auto_commit_current_form)
        struct_layout.addRow("Time Slice Filter:", self.txt_time_slice)

        # Added Resync Option (Boolean)
        self.chk_resync = QCheckBox()
        self.chk_resync.setChecked(True)
        self.chk_resync.stateChanged.connect(self.auto_commit_current_form)
        struct_layout.addRow("Fix sigma/error desync:", self.chk_resync)

        # Added Smoothing Option (Int)
        self.spin_smoothing = QSpinBox()
        self.spin_smoothing.setRange(1, 1000)
        self.spin_smoothing.setValue(1)
        self.spin_smoothing.valueChanged.connect(self.auto_commit_current_form)
        struct_layout.addRow("Smoothing Window:", self.spin_smoothing)
        standard_layout.addLayout(struct_layout)
        
        # Sub-lists: Variables & Plots side by side
        lists_layout = QHBoxLayout()
        
        var_group = QGroupBox("Variables")
        var_layout = QVBoxLayout(var_group)
        self.list_vars = QListWidget()
        self.list_vars.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        for var_item in VAR_DEFS.keys():
            self.list_vars.addItem(var_item)
        self.list_vars.itemSelectionChanged.connect(self.auto_commit_current_form)
        var_layout.addWidget(self.list_vars)
        lists_layout.addWidget(var_group)
        
        plot_group = QGroupBox("Plot Types")
        plot_layout = QVBoxLayout(plot_group)
        self.list_plots = QListWidget()
        self.list_plots.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        for plot_item in [plot.value for plot in PlotType]:
            self.list_plots.addItem(plot_item)
        self.list_plots.itemSelectionChanged.connect(self.auto_commit_current_form)
        plot_layout.addWidget(self.list_plots)
        lists_layout.addWidget(plot_group)
        
        standard_layout.addLayout(lists_layout)
        form_container.addWidget(self.standard_widget)

        # === MC Chi-2 mode fields ===
        self.mc_widget = QWidget()
        mc_layout = QVBoxLayout(self.mc_widget)
        mc_layout.setContentsMargins(0, 0, 0, 0)

        mc_form = QFormLayout()
        self.txt_mc_description = QLineEdit()
        self.txt_mc_description.setPlaceholderText("e.g., Monte Carlo Chi2 PVA test")
        self.txt_mc_description.textChanged.connect(self.auto_commit_current_form)
        mc_form.addRow("Description:", self.txt_mc_description)

        self.spin_mc_begin_time = QSpinBox()
        self.spin_mc_begin_time.setRange(0, 999999)
        self.spin_mc_begin_time.setValue(120)
        self.spin_mc_begin_time.setSpecialValueText("None")
        self.spin_mc_begin_time.valueChanged.connect(self.auto_commit_current_form)
        mc_form.addRow("Begin Time (s):", self.spin_mc_begin_time)

        self.spin_mc_end_time = QSpinBox()
        self.spin_mc_end_time.setRange(0, 999999)
        self.spin_mc_end_time.setValue(0)
        self.spin_mc_end_time.setSpecialValueText("None")
        self.spin_mc_end_time.valueChanged.connect(self.auto_commit_current_form)
        mc_form.addRow("End Time (s):", self.spin_mc_end_time)

        self.spin_mc_tirages_opti = QSpinBox()
        self.spin_mc_tirages_opti.setRange(1, 10000)
        self.spin_mc_tirages_opti.setValue(500)
        self.spin_mc_tirages_opti.valueChanged.connect(self.auto_commit_current_form)
        mc_form.addRow("Optimal Draws:", self.spin_mc_tirages_opti)

        self.spin_mc_tirages_min = QSpinBox()
        self.spin_mc_tirages_min.setRange(1, 10000)
        self.spin_mc_tirages_min.setValue(50)
        self.spin_mc_tirages_min.valueChanged.connect(self.auto_commit_current_form)
        mc_form.addRow("Minimum Draws:", self.spin_mc_tirages_min)

        mc_layout.addLayout(mc_form)

        mc_var_group = QGroupBox("Variables")
        mc_var_layout = QVBoxLayout(mc_var_group)
        self.list_mc_vars = QListWidget()
        self.list_mc_vars.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        for var_item in VAR_DEFS.keys():
            self.list_mc_vars.addItem(var_item)
        self.list_mc_vars.itemSelectionChanged.connect(self.auto_commit_current_form)
        mc_var_layout.addWidget(self.list_mc_vars)
        mc_layout.addWidget(mc_var_group)

        form_container.addWidget(self.mc_widget)
        self.mc_widget.setVisible(False)
        
        # Linked Input Scenario assignment framework 
        self.scen_link_group = scen_link_group = QGroupBox("Linked Input Scenarios Assignment")
        scen_link_layout = QHBoxLayout(scen_link_group)
        
        avail_layout = QVBoxLayout()
        self.lbl_available = QLabel("Available Workspace Scenarios:")
        avail_layout.addWidget(self.lbl_available)
        self.import_list_widget = QListWidget()
        self.import_list_widget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        avail_layout.addWidget(self.import_list_widget)
        btn_import = QPushButton("Add to Test Case ➡️")
        btn_import.setStyleSheet("background-color: #6c8ebf; color: white; font-weight: bold; padding: 4px;")
        btn_import.clicked.connect(self.handle_import)
        avail_layout.addWidget(btn_import)
        scen_link_layout.addLayout(avail_layout)
        
        used_layout = QVBoxLayout()
        self.lbl_used = QLabel("Input Scenarios Used by Test:")
        used_layout.addWidget(self.lbl_used)
        self.active_scenarios_list = QListWidget()
        self.active_scenarios_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        used_layout.addWidget(self.active_scenarios_list)
        btn_remove = QPushButton("⬅️ Remove Selected")
        btn_remove.setStyleSheet("background-color: #d9534f; color: white; font-weight: bold; padding: 4px;")
        btn_remove.clicked.connect(self.handle_remove)
        used_layout.addWidget(btn_remove)
        scen_link_layout.addLayout(used_layout)
        
        form_container.addWidget(scen_link_group)
        
        right_panel.addWidget(self.param_group)
        main_layout.addLayout(right_panel, stretch=3)

    def handle_create_test_case(self):
        name = self.txt_tc_name.text().strip().replace(" ", "_")
        if not name: return
        if name in self.controller.test_case_states:
            QMessageBox.warning(self, "Duplicate Name", f"'{name}' already exists in registry.")
            return
            
        self.controller.test_case_states[name] = self.get_form_state()
        self.txt_tc_name.clear()
        self.refresh_tc_list()
        
        for i in range(self.tc_list_widget.count()):
            if self.tc_list_widget.item(i).text() == name:
                self.tc_list_widget.setCurrentRow(i)
                self.load_test_case_to_form(name)
                break

    def handle_tc_item_clicked(self, item):
        self.load_test_case_to_form(item.text())

    def show_test_case_context_menu(self, pos):
        item = self.tc_list_widget.itemAt(pos)
        if not item:
            return

        self.tc_list_widget.setCurrentItem(item)
        test_case_name = item.text()

        menu = QMenu(self)
        delete_action = menu.addAction("Delete Test Case")
        selected_action = menu.exec(self.tc_list_widget.mapToGlobal(pos))

        if selected_action == delete_action:
            self.handle_delete_test_case(test_case_name)

    def handle_delete_test_case(self, test_case_name: str):
        was_removed = self.main_controller.remove_test_case(test_case_name)
        if not was_removed:
            return

        self.refresh_tc_list()
        self.param_group.setTitle("TestCase Operational Parameters [No Test Case Selected]")
        if self.tc_list_widget.count() == 0:
            self.active_scenarios_list.clear()

    def get_form_state(self) -> dict:
        tc_type = self.combo_tc_type.currentText()
        selected_scenarios = [self.active_scenarios_list.item(i).text() for i in range(self.active_scenarios_list.count())]
        
        if tc_type == "mc_chi2":
            selected_mc_vars = [item.text() for item in self.list_mc_vars.selectedItems()]
            return {
                "type": "mc_chi2",
                "description": self.txt_mc_description.text().strip(),
                "begin_time": self.spin_mc_begin_time.value() or None,
                "end_time": self.spin_mc_end_time.value() or None,
                "nb_tirages_opti": self.spin_mc_tirages_opti.value(),
                "nb_tirages_min": self.spin_mc_tirages_min.value(),
                "vars": selected_mc_vars,
                "listInputScen": selected_scenarios,
            }
        
        selected_vars = [item.text() for item in self.list_vars.selectedItems()]
        selected_plots = [item.text() for item in self.list_plots.selectedItems()]

        if tc_type == "compare":
            return {
                "type": "compare",
                "compare_tcs": selected_scenarios,
                "n_sigma": self.spin_n_sigma.value(),
                "resync": self.chk_resync.isChecked(),
                "smoothing": self.spin_smoothing.value(),
                "timeSlice": self.txt_time_slice.text().strip(),
                "vars": selected_vars,
                "plots": selected_plots,
            }

        return {
            "type": "standard",
            "direction": self.combo_direction.currentText(),
            "n_sigma": self.spin_n_sigma.value(),
            "resync": self.chk_resync.isChecked(),
            "smoothing": self.spin_smoothing.value(),
            "timeSlice": self.txt_time_slice.text().strip(),
            "vars": selected_vars,
            "plots": selected_plots,
            "listInputScen": selected_scenarios
        }

    def load_test_case_to_form(self, name: str):
        """Populate the form fields from the stored state of the named test case."""
        self.param_group.setTitle(f"TestCase Parameters [{name}]")
        state = self.controller.test_case_states.get(name, {
            "type": "standard", "direction": "merge", "n_sigma": 5, "resync": False, "smoothing": 0, "timeSlice": "[120::]", "vars": [], "plots": [], "listInputScen": []
        })

        tc_type = state.get("type", "standard")
        
        self.combo_tc_type.blockSignals(True)
        self.combo_tc_type.setCurrentText(tc_type)
        self.combo_tc_type.blockSignals(False)
        self._update_type_visibility(tc_type)

        if tc_type == "mc_chi2":
            self.txt_mc_description.blockSignals(True)
            self.spin_mc_begin_time.blockSignals(True)
            self.spin_mc_end_time.blockSignals(True)
            self.spin_mc_tirages_opti.blockSignals(True)
            self.spin_mc_tirages_min.blockSignals(True)
            self.list_mc_vars.blockSignals(True)

            self.txt_mc_description.setText(state.get("description", ""))
            self.spin_mc_begin_time.setValue(state.get("begin_time") or 0)
            self.spin_mc_end_time.setValue(state.get("end_time") or 0)
            self.spin_mc_tirages_opti.setValue(state.get("nb_tirages_opti", 500))
            self.spin_mc_tirages_min.setValue(state.get("nb_tirages_min", 50))

            for i in range(self.list_mc_vars.count()):
                item = self.list_mc_vars.item(i)
                item.setSelected(item.text() in state.get("vars", []))

            self.txt_mc_description.blockSignals(False)
            self.spin_mc_begin_time.blockSignals(False)
            self.spin_mc_end_time.blockSignals(False)
            self.spin_mc_tirages_opti.blockSignals(False)
            self.spin_mc_tirages_min.blockSignals(False)
            self.list_mc_vars.blockSignals(False)
        else:
            self.combo_direction.blockSignals(True)
            self.spin_n_sigma.blockSignals(True)
            self.chk_resync.blockSignals(True)
            self.spin_smoothing.blockSignals(True)
            self.txt_time_slice.blockSignals(True)
            self.list_vars.blockSignals(True)
            self.list_plots.blockSignals(True)
            
            self.combo_direction.setCurrentText(state.get("direction", "merge"))
            self.spin_n_sigma.setValue(state.get("n_sigma", 5))
            self.chk_resync.setChecked(state.get("resync", False))
            self.spin_smoothing.setValue(state.get("smoothing", 0))
            self.txt_time_slice.setText(state.get("timeSlice", "[120::]"))
            
            for i in range(self.list_vars.count()):
                item = self.list_vars.item(i)
                item.setSelected(item.text() in state.get("vars", []))
                
            for i in range(self.list_plots.count()):
                item = self.list_plots.item(i)
                item.setSelected(item.text() in state.get("plots", []))
            
            self.combo_direction.blockSignals(False)
            self.spin_n_sigma.blockSignals(False)
            self.chk_resync.blockSignals(False)
            self.spin_smoothing.blockSignals(False)
            self.txt_time_slice.blockSignals(False)
            self.list_vars.blockSignals(False)
            self.list_plots.blockSignals(False)

        self.active_scenarios_list.clear()
        if tc_type == "compare":
            self.active_scenarios_list.addItems(state.get("compare_tcs", []))
        else:
            self.active_scenarios_list.addItems(state.get("listInputScen", []))

    def auto_commit_current_form(self):
        current_item = self.tc_list_widget.currentItem()
        if current_item:
            name = current_item.text()
            self.controller.test_case_states[name] = self.get_form_state()

    def _on_type_changed(self, index: int):
        tc_type = self.combo_tc_type.currentText()
        self._update_type_visibility(tc_type)
        self.auto_commit_current_form()

    def _update_type_visibility(self, tc_type: str):
        self.standard_widget.setVisible(tc_type in ("standard", "compare"))
        self.mc_widget.setVisible(tc_type == "mc_chi2")
        self.struct_layout.setRowVisible(self.combo_direction, tc_type == "standard")
        if tc_type == "compare":
            self.scen_link_group.setTitle("Linked Test Cases for Comparison")
            self.lbl_available.setText("Available Test Cases:")
            self.lbl_used.setText("Test Cases to Compare:")
            self._refresh_available_for_compare()
        else:
            self.scen_link_group.setTitle("Linked Input Scenarios Assignment")
            self.lbl_available.setText("Available Workspace Scenarios:")
            self.lbl_used.setText("Input Scenarios Used by Test:")
            self.refresh_available_scenarios()

    def refresh_available_scenarios(self):
        self.import_list_widget.clear()
        self.import_list_widget.addItems(self.get_scenarios_callback())

    def _refresh_available_for_compare(self):
        current_item = self.tc_list_widget.currentItem()
        current_name = current_item.text() if current_item else None
        self.import_list_widget.clear()
        for name in self.controller.test_case_states:
            state = self.controller.test_case_states[name]
            if name != current_name and state.get("type", "standard") != "compare":
                self.import_list_widget.addItem(name)

    def handle_import(self):
        for item in self.import_list_widget.selectedItems():
            scen_name = item.text()
            existing = [self.active_scenarios_list.item(i).text() for i in range(self.active_scenarios_list.count())]
            if scen_name not in existing:
                self.active_scenarios_list.addItem(scen_name)
        self.auto_commit_current_form()

    def handle_remove(self):
        for item in reversed(self.active_scenarios_list.selectedItems()):
            self.active_scenarios_list.takeItem(self.active_scenarios_list.row(item))
        self.auto_commit_current_form()

    def handle_export_tc_file(self):
        current_item = self.tc_list_widget.currentItem()
        if not current_item:
            QMessageBox.warning(self, "No Selection", "Select a test case from the registry to export.")
            return
        name = current_item.text()
        state = self.controller.test_case_states.get(name, self.get_form_state())
        path, _ = QFileDialog.getSaveFileName(self, "Export Test Case JSON File", f"{name}.tc.json", "Test Case Config (*.json)")
        if path:
            with open(path, 'w') as f:
                json.dump(state, f, indent=2)

    def handle_import_tc_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Test Case JSON File", "", "Test Case Config (*.json)")
        if not path: return
        try:
            with open(path, 'r') as f:
                state = json.load(f)
            
            base_name = os.path.basename(path).split('.')[0]
            name = base_name or "Imported_TestCase"
            if name in self.controller.test_case_states:
                name = f"{name}_Imported"
                
            imported_scenarios = state.get("listInputScen", [])
            workspace_scenarios = self.get_scenarios_callback()
            resolved_missing = []
            
            for scen in imported_scenarios:
                if scen not in workspace_scenarios:
                    resolved_missing.append(scen)
                    if self.inject_scenario_callback:
                        self.inject_scenario_callback(scen)
            
            self.controller.test_case_states[name] = state
            self.refresh_tc_list()
            
            for i in range(self.tc_list_widget.count()):
                if self.tc_list_widget.item(i).text() == name:
                    self.tc_list_widget.setCurrentRow(i)
                    self.load_test_case_to_form(name)
                    break
                    
            if resolved_missing:
                QMessageBox.information(self, "Dependencies Resolved", f"Notice: Missing scenarios added:\n{', '.join(resolved_missing)}")
        except Exception as e:
            QMessageBox.critical(self, "Parse Failure", f"Could not read test case file: {e}")

    def refresh_tc_list(self):
        current_selected = self.tc_list_widget.currentItem()
        prev_name = current_selected.text() if current_selected else None
        self.tc_list_widget.clear()
        
        all_tcs = list(self.controller.test_case_states.keys())
        self.tc_list_widget.addItems(all_tcs)
        
        if prev_name and prev_name in all_tcs:
            for i in range(self.tc_list_widget.count()):
                if self.tc_list_widget.item(i).text() == prev_name:
                    self.tc_list_widget.setCurrentRow(i)
                    self.load_test_case_to_form(prev_name)
                    break
        elif self.tc_list_widget.count() > 0:
            self.tc_list_widget.setCurrentRow(0)
            self.load_test_case_to_form(self.tc_list_widget.item(0).text())
        else:
            self.param_group.setTitle("TestCase Operational Parameters [No Test Case Selected]")
            self.combo_direction.blockSignals(True)
            self.spin_n_sigma.blockSignals(True)
            self.chk_resync.blockSignals(True)
            self.spin_smoothing.blockSignals(True)
            self.txt_time_slice.blockSignals(True)
            self.list_vars.blockSignals(True)
            self.list_plots.blockSignals(True)
            
            self.combo_direction.setCurrentIndex(0)
            self.spin_n_sigma.setValue(5)
            self.chk_resync.setChecked(False)
            self.spin_smoothing.setValue(0)
            self.txt_time_slice.setText("[120::]")
            
            self.list_vars.clearSelection()
            self.list_plots.clearSelection()
            self.active_scenarios_list.clear()
            
            self.combo_direction.blockSignals(False)
            self.spin_n_sigma.blockSignals(False)
            self.chk_resync.blockSignals(False)
            self.spin_smoothing.blockSignals(False)
            self.txt_time_slice.blockSignals(False)
            self.list_vars.blockSignals(False)
            self.list_plots.blockSignals(False)

    def sync_view_to_controller(self):
        self.auto_commit_current_form()

    def load_state_from_controller(self):
        self.refresh_tc_list()