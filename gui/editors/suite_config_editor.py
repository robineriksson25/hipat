import json
from typing import TYPE_CHECKING
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QGroupBox, QLabel, QLineEdit, QPushButton,
    QListWidget, QMessageBox, QFileDialog, QListWidgetItem, QCheckBox, QInputDialog, QTabWidget
)
from PySide6.QtCore import Qt

if TYPE_CHECKING:
    from controllers.main_controller import Controller

from gui.editors.xml_editor import InlineXMLEditor
class SuiteConfigEditor(QWidget):
    def __init__(self, main_controller: Controller):
        super().__init__()
        
        self.main_controller = main_controller
        self.controller = self.main_controller.scenarioController
        self.add_scenario_callback = self.main_controller.register_scenario
        self.get_scenarios_callback = self.main_controller.fetch_scenarios

        # Ensure our state map registry is safely instantiated on the scenario controller
        if not hasattr(self.controller, 'scenario_states'):
            self.controller.scenario_states = {}

        # Core Layout Setup
        main_layout = QHBoxLayout(self)

        # ---------------------------------------------------------------------
        # LEFT PANEL: Scenario Workspace Registry & Project IO Tools
        # ---------------------------------------------------------------------
        left_panel = QVBoxLayout()
        
        create_group = QGroupBox("Scenario Setup")
        create_layout = QVBoxLayout(create_group)
        create_layout.addWidget(QLabel("New Scenario Name:"))
        self.txt_scen_name = QLineEdit()
        self.txt_scen_name.setPlaceholderText("e.g., Nominal_Orbit_Run")
        create_layout.addWidget(self.txt_scen_name)
        
        btn_create = QPushButton("Create Scenario Workspace")
        btn_create.setStyleSheet("background-color: #9673a6; color: white; font-weight: bold; padding: 6px;")
        btn_create.clicked.connect(self.handle_create_scenario)
        create_layout.addWidget(btn_create)
        left_panel.addWidget(create_group)

        list_group = QGroupBox("Active Scenario Workspace Registry")
        list_layout = QVBoxLayout(list_group)
        self.scen_list_widget = QListWidget()
        self.scen_list_widget.itemClicked.connect(self.handle_scen_item_clicked)
        list_layout.addWidget(self.scen_list_widget)

        # File Import/Export action alignment row
        file_actions = QHBoxLayout()
        btn_import = QPushButton("Import Scenario JSON")
        btn_import.clicked.connect(self.handle_import_scen_file)
        btn_export = QPushButton("Export Selected JSON")
        btn_export.clicked.connect(self.handle_export_scen_file)
        file_actions.addWidget(btn_import)
        file_actions.addWidget(btn_export)
        list_layout.addLayout(file_actions)

        left_panel.addWidget(list_group)
        main_layout.addLayout(left_panel, stretch=1)

        # ---------------------------------------------------------------------
        # RIGHT PANEL: Horizontally Split Configuration Layout
        # ---------------------------------------------------------------------
        right_panel = QVBoxLayout()
        split_layout = QHBoxLayout()
        
        # Left side of the split: Checkable list parameters
        self.param_group = QGroupBox("Options for [No Scenario Selected]")
        param_layout = QVBoxLayout(self.param_group)

        action_bar = QHBoxLayout()
        self.btn_add_opt = QPushButton("New Option")
        self.btn_add_opt.setStyleSheet("background-color: #6c8ebf; color: white; font-weight: bold; padding: 5px;")
        self.btn_add_opt.clicked.connect(self.handle_add_custom_option)
        
        self.btn_remove_opt = QPushButton("Remove Selected")
        self.btn_remove_opt.setStyleSheet("background-color: #d9534f; color: white; font-weight: bold; padding: 5px;")
        self.btn_remove_opt.clicked.connect(self.handle_remove_custom_option)
        
        action_bar.addWidget(self.btn_add_opt)
        action_bar.addWidget(self.btn_remove_opt)
        action_bar.addStretch()
        param_layout.addLayout(action_bar)

        # Swapped from QTableWidget to a simple checkable QListWidget
        self.list_options = QListWidget()
        self.list_options.itemChanged.connect(self.auto_commit_current_form)
        self.list_options.currentItemChanged.connect(self.update_selected_option)

        param_layout.addWidget(self.list_options)
        
        split_layout.addWidget(self.param_group, stretch=1)
        
        # Right side of the split: Left completely empty per your requirements
        self.right_group = QGroupBox(f"Option Editor: [no option selected]")
        right_group_layout = QVBoxLayout(self.right_group)
        
        self.xml_tabs = QTabWidget()
        right_group_layout.addWidget(self.xml_tabs)
        
        actions_layout = QHBoxLayout()
        self.btn_save = QPushButton("Save Option")
        self.btn_save.setEnabled(False)
        self.btn_save.clicked.connect(self.main_controller.save_option)
        actions_layout.addWidget(self.btn_save)
        
        right_group_layout.addLayout(actions_layout)
        self.gendi_editor = InlineXMLEditor("GenDi Parameters", "gendi_params", self.main_controller)
        self.main_controller.gendi_editor = self.gendi_editor
        self.postpro_editor = InlineXMLEditor("PostPro Parameters", "postpro_params", self.main_controller)
        self.main_controller.postpro_editor = self.postpro_editor
        split_layout.addWidget(self.right_group, stretch=10)
        right_panel.addLayout(split_layout)

        main_layout.addLayout(right_panel, stretch=3)

        # Pull initial list setup from project context
        self.refresh_list()

    # ---------------------------------------------------------------------
    # Grid Row Modifiers
    # ---------------------------------------------------------------------
    # ---------------------------------------------------------------------
    # List Modification Controls
    # ---------------------------------------------------------------------
    def handle_add_custom_option(self):
        name, ok = QInputDialog.getText(self, "Add Scenario Option", "Option name:")
        name = name.strip().replace(" ", "_")
        if ok and name.strip():
            opt_name = name.strip()

            # Register with controller
            self.main_controller.register_option(opt_name)

            # Prevent duplicates
            for i in range(self.list_options.count()):
                item = self.list_options.item(i)
                widget = self.list_options.itemWidget(item)
                if widget and widget.label.text() == opt_name: #type: ignore
                    return

            item = QListWidgetItem()
            self.list_options.addItem(item)
            # Create a right-aligned custom widget layout
            container = QWidget()
            layout = QHBoxLayout(container)
            layout.setContentsMargins(5, 2, 5, 2)
            
            label = QLabel(opt_name)
            checkbox = QCheckBox()
            checkbox.setChecked(False)
            checkbox.stateChanged.connect(self.auto_commit_current_form)
            
            layout.addWidget(label)
            layout.addStretch()
            layout.addWidget(checkbox)
            
            # Attach references to easily read them back later
            container.label = label #type: ignore
            container.checkbox = checkbox #type: ignore
            
            self.list_options.setItemWidget(item, container)
            self.auto_commit_current_form()

    def handle_remove_custom_option(self):
        """Drops the selected row item from the custom options list."""
        curr_item = self.list_options.currentItem()
        if curr_item:
            self.list_options.takeItem(self.list_options.row(curr_item))
            self.auto_commit_current_form()
        else:
            QMessageBox.information(self, "No Selection", "Please select a specific parameter within the list to drop.")

    # ---------------------------------------------------------------------
    # Context State Synchronizers
    # ---------------------------------------------------------------------
    def get_form_state(self) -> dict:
        """Parses the right-aligned checkbox states directly into a bool dictionary."""
        custom_options_map = {}
        for i in range(self.list_options.count()):
            item = self.list_options.item(i)
            widget = self.list_options.itemWidget(item)
            if widget and hasattr(widget, 'label'):
                key = widget.label.text().strip() #type: ignore
                if key:
                    custom_options_map[key] = widget.checkbox.isChecked() #type: ignore
        return custom_options_map

    def load_scenario_to_form(self, name: str):
            """Loads target scenario configurations as option lists and updates file-backed inline XML editors."""
            self.param_group.setTitle(f"Options for [{name}]")
            state = self.controller.scenario_states.get(name, {})
            
            # 1. Rebuild the flat checkbox list (omitting any complex/XML structural parameters)
            self.list_options.blockSignals(True)
            self.list_options.clear()
            
            for key, value in state.items():
                if key in ("gendi_params", "postpro_params"):
                    continue  
                    
                item = QListWidgetItem()
                self.list_options.addItem(item)
                
                container = QWidget()
                layout = QHBoxLayout(container)
                layout.setContentsMargins(5, 2, 5, 2)
                
                label = QLabel(str(key))
                checkbox = QCheckBox()
                
                is_checked = value if isinstance(value, bool) else str(value).strip().lower() == "true"
                checkbox.setChecked(is_checked)
                checkbox.stateChanged.connect(self.auto_commit_current_form)
                
                layout.addWidget(label)
                layout.addStretch()
                layout.addWidget(checkbox)
                
                container.label = label #type: ignore
                container.checkbox = checkbox #type: ignore
                self.list_options.setItemWidget(item, container)
                
            self.list_options.blockSignals(False)

            self.create_xml_tabs()

    # ---------------------------------------------------------------------
    # Global Component Lifecycle Synchronizers
    # ---------------------------------------------------------------------

    def auto_commit_current_form(self):
        """Commits changes immediately to the controller dictionary representation."""
        current_item = self.scen_list_widget.currentItem()
        if current_item:
            name = current_item.text()
            self.controller.scenario_states[name] = self.get_form_state()

    # ---------------------------------------------------------------------
    # Workspace & File Registry Controls
    # ---------------------------------------------------------------------
    def handle_create_scenario(self):
        name = self.txt_scen_name.text().strip().replace(" ", "_")
        if not name: 
            return
        if name in self.get_scenarios_callback():
            QMessageBox.warning(self, "Duplicate Name", f"'{name}' already exists in workspace setup.")
            return
            
        # Capture the current table grid contents as the base footprint for the new scenario name
        self.controller.scenario_states[name] = self.get_form_state()
        self.add_scenario_callback(name)
        self.txt_scen_name.clear()
        self.refresh_list()
        
        # Shift selection straight to the newly configured entity context
        for i in range(self.scen_list_widget.count()):
            if self.scen_list_widget.item(i).text() == name:
                self.scen_list_widget.setCurrentRow(i)
                self.load_scenario_to_form(name)
                break

    def handle_scen_item_clicked(self, item):
        self.load_scenario_to_form(item.text())

    def handle_export_scen_file(self):
        current_item = self.scen_list_widget.currentItem()
        if not current_item:
            QMessageBox.warning(self, "No Selection", "Select a scenario configuration block to output.")
            return
        name = current_item.text()
        state = self.controller.scenario_states.get(name, {})
        file_payload = {"scenario_name": name, "parameters": state}
        
        path, _ = QFileDialog.getSaveFileName(self, "Export Scenario JSON File", f"{name}.scen.json", "Scenario Config (*.json)")
        if path:
            with open(path, 'w') as f:
                json.dump(file_payload, f, indent=2)

    def handle_import_scen_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Scenario JSON File", "", "Scenario Config (*.json)")
        if not path:
            return
        try:
            with open(path, 'r') as f:
                file_payload = json.load(f)
            name = file_payload.get("scenario_name", "Imported_Scenario")
            params = file_payload.get("parameters", {})
            
            if name in self.get_scenarios_callback():
                name = f"{name}_Imported"
                
            self.controller.scenario_states[name] = params
            self.add_scenario_callback(name)
            self.refresh_list()
            QMessageBox.information(self, "Success", f"Scenario configuration '{name}' parsed successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Parse Failure", f"Could not map scenario properties down to workspace structure:\n{str(e)}")

    def refresh_list(self):
        current_selected = self.scen_list_widget.currentItem()
        prev_name = current_selected.text() if current_selected else None
        self.scen_list_widget.clear()

        all_scens = self.get_scenarios_callback()
        self.scen_list_widget.addItems(all_scens)

        if prev_name and prev_name in all_scens:
            for i in range(self.scen_list_widget.count()):
                if self.scen_list_widget.item(i).text() == prev_name:
                    self.scen_list_widget.setCurrentRow(i)
                    self.load_scenario_to_form(prev_name)  # <-- Added this line
                    break
        elif self.scen_list_widget.count() > 0:
            self.scen_list_widget.setCurrentRow(0)
            self.load_scenario_to_form(self.scen_list_widget.currentItem().text())

    def update_selected_option(self, current, previous):
        if not current:
            return
        widget = self.list_options.itemWidget(current)
        if not widget:
            return
        self.main_controller.selected_option = widget.label.text() #type: ignore
        self.btn_save.setEnabled(True)
        self.right_group.setTitle(f'Option Editor: [{self.main_controller.selected_option}]')
        self.create_xml_tabs()

    def create_xml_tabs(self):
        self.xml_tabs.clear()
        opt_selected: bool = len(self.main_controller.selected_option) > 0
        # GenDi Parameters tab
        if self.main_controller.file_paths.get("gendi_params") and opt_selected:
            self.xml_tabs.addTab(self.gendi_editor, "GenDi Parameters")
            self.gendi_editor.refresh_from_controller()

        else:
            if opt_selected:
                msg = "Please configure the GenDi Parameters file in the Dependencies tab"
            else:
                msg = "Please select an option to edit"

            gendi_msg = QWidget()
            gendi_layout = QVBoxLayout(gendi_msg)
            gendi_label = QLabel(msg)
            gendi_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            gendi_label.setStyleSheet("padding: 20px; color: #666;")
            gendi_layout.addWidget(gendi_label)
            self.xml_tabs.addTab(gendi_msg, "GenDi Parameters")

        # PostPro Parameters tab
        if self.main_controller.file_paths.get("postpro_params") and opt_selected:
            self.xml_tabs.addTab(self.postpro_editor, "PostPro Parameters")
            self.postpro_editor.refresh_from_controller()
        else:
            if opt_selected:
                msg = "Please configure the PostPro Parameters file in the Dependencies tab"
            else:
                msg = "Please select an option to edit"
            postpro_msg = QWidget()
            postpro_layout = QVBoxLayout(postpro_msg)
            postpro_label = QLabel(msg)
            postpro_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            postpro_label.setStyleSheet("padding: 20px; color: #666;")
            postpro_layout.addWidget(postpro_label)
            self.xml_tabs.addTab(postpro_msg, "PostPro Parameters")

    