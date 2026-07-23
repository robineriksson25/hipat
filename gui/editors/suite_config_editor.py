import json
from typing import TYPE_CHECKING
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QGroupBox, QLabel, QLineEdit, QPushButton,
    QListWidget, QMessageBox, QFileDialog, QListWidgetItem, QCheckBox, QInputDialog, QTabWidget, QSpinBox, QMenu
)
from PySide6.QtCore import Qt

if TYPE_CHECKING:
    from controllers.main_controller import Controller

from gui.editors.xml_editor import InlineXMLEditor
class SuiteConfigEditor(QWidget):
    """Editor for managing scenario configurations and their custom option assignments."""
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
        self.create_ui()

        # Pull initial list setup from project context
        self.refresh_list()

    def create_ui(self):
        main_layout = QHBoxLayout(self)

        # ---------------------------------------------------------------------
        # LEFT PANEL: Scenario Workspace Registry & Project IO Tools
        # ---------------------------------------------------------------------
        left_panel = QVBoxLayout()
        
        create_group = QGroupBox("Scenario Setup")
        create_layout = QVBoxLayout(create_group)
        create_layout.addWidget(QLabel("New Scenario Name:"))
        self.txt_scen_name = QLineEdit()
        self.txt_scen_name.setPlaceholderText("e.g., Atlans_Corr_Noise")
        create_layout.addWidget(self.txt_scen_name)
        
        btn_create = QPushButton("Create Scenario")
        btn_create.setStyleSheet("background-color: #9673a6; color: white; font-weight: bold; padding: 6px;")
        btn_create.clicked.connect(self.handle_create_scenario)
        create_layout.addWidget(btn_create)
        left_panel.addWidget(create_group)

        list_group = QGroupBox("Active Scenario Workspace Registry")
        list_layout = QVBoxLayout(list_group)
        self.scen_list_widget = QListWidget()
        self.scen_list_widget.itemClicked.connect(self.handle_scen_item_clicked)
        self.scen_list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.scen_list_widget.customContextMenuRequested.connect(self.show_scenario_context_menu)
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
        options_layout = QVBoxLayout()
        #predefined options
        n_layout = QHBoxLayout()

        n_label = QLabel("Number of Iterations:")
        self.n_box = QSpinBox()
        self.n_box.setRange(1, 1000)
        self.n_box.setValue(1)
        self.n_box.valueChanged.connect(self.auto_commit_current_form)
        n_layout.addWidget(n_label)
        n_layout.addWidget(self.n_box)

        options_layout.addLayout(n_layout)
        #custom options
        self.custom_option_group = QGroupBox("Custom Options for [No Scenario Selected]")
        custom_option_layout = QVBoxLayout(self.custom_option_group)

        custom_action_bar = QHBoxLayout()
        self.btn_add_opt = QPushButton("New Custom Option")
        self.btn_add_opt.setStyleSheet("background-color: #6c8ebf; color: white; font-weight: bold; padding: 5px;")
        self.btn_add_opt.clicked.connect(self.handle_add_custom_option)
        
        self.btn_remove_opt = QPushButton("Remove Selected")
        self.btn_remove_opt.setStyleSheet("background-color: #d9534f; color: white; font-weight: bold; padding: 5px;")
        self.btn_remove_opt.clicked.connect(self.handle_remove_custom_option)
        
        custom_action_bar.addWidget(self.btn_add_opt)
        custom_action_bar.addWidget(self.btn_remove_opt)
        custom_action_bar.addStretch()
        custom_option_layout.addLayout(custom_action_bar)

        # Swapped from QTableWidget to a simple checkable QListWidget
        self.list_options = QListWidget()
        self.list_options.itemChanged.connect(self.auto_commit_current_form)
        self.list_options.currentItemChanged.connect(self.update_selected_option)

        custom_option_layout.addWidget(self.list_options)
        

        options_layout.addWidget(self.custom_option_group)
        split_layout.addLayout(options_layout, stretch=1)
        # split_layout.addWidget(self.custom_option_group, stretch=1)
        
        # Right side of the split: Left completely empty per your requirements
        self.right_group = QGroupBox(f"Custom Option Editor: [no option selected]")
        right_group_layout = QVBoxLayout(self.right_group)
        
        self.xml_tabs = QTabWidget()
        right_group_layout.addWidget(self.xml_tabs)
        
        actions_layout = QHBoxLayout()
        self.btn_save = QPushButton("Save Option")
        self.btn_save.setEnabled(False)
        self.btn_save.clicked.connect(self.main_controller.save_option)
        actions_layout.addWidget(self.btn_save)
        
        right_group_layout.addLayout(actions_layout)
        self.gendi_editor = InlineXMLEditor("GenDi Parameters", "gendi_params", self.main_controller, "gendi")
        self.main_controller.gendi_editor = self.gendi_editor
        self.postpro_editor = InlineXMLEditor("PostPro Parameters", "postpro_params", self.main_controller, "postpro")
        self.main_controller.postpro_editor = self.postpro_editor
        split_layout.addWidget(self.right_group, stretch=10)
        right_panel.addLayout(split_layout)

        main_layout.addLayout(right_panel, stretch=5)
    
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
        """Removes the selected option globally from project and all scenarios."""
        curr_item = self.list_options.currentItem()
        if curr_item:
            widget = self.list_options.itemWidget(curr_item)
            if not widget or not hasattr(widget, "label"):
                return

            option_name = widget.label.text().strip() #type: ignore
            was_removed = self.main_controller.remove_option(option_name)
            if not was_removed:
                return

            current_scen_item = self.scen_list_widget.currentItem()
            if current_scen_item:
                self.load_scenario_to_form(current_scen_item.text())
            else:
                self.list_options.clear()
        else:
            QMessageBox.information(self, "No Selection", "Please select a specific parameter within the list to drop.")

    # ---------------------------------------------------------------------
    # Context State Synchronizers
    # ---------------------------------------------------------------------
    def get_form_state(self) -> dict:
        """Returns the complete scenario state split into common and custom options."""

        custom_options = {}

        for i in range(self.list_options.count()):
            item = self.list_options.item(i)
            widget = self.list_options.itemWidget(item)

            if widget and hasattr(widget, "label"):
                key = widget.label.text().strip() #type: ignore
                if key:
                    custom_options[key] = widget.checkbox.isChecked() #type: ignore

        return {
            "common_options": {
                "n": self.n_box.value()
            },
            "custom_options": custom_options
        }

    def load_scenario_to_form(self, name: str):
            """Loads target scenario configurations as option lists and updates file-backed inline XML editors."""
            self.custom_option_group.setTitle(f"Options for [{name}]")
            state = self.controller.scenario_states.get(
                name,
                {
                    "common_options": {"n": 1},
                    "custom_options": {}
                }
                )

            is_frozen = state.get("frozen", False)
            
            common_options = state.get("common_options", {})
            custom_options = state.get("custom_options", {})
            
            # 1. Rebuild the flat checkbox list (omitting any complex/XML structural parameters)
            self.list_options.blockSignals(True)
            self.list_options.clear()
            
            self.n_box.blockSignals(True)
            self.n_box.setValue(common_options.get("n", 1))
            self.n_box.setEnabled(not is_frozen)
            self.n_box.blockSignals(False)

            for key, value in custom_options.items():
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
                checkbox.setEnabled(not is_frozen)
                checkbox.stateChanged.connect(self.auto_commit_current_form)
                
                layout.addWidget(label)
                layout.addStretch()
                layout.addWidget(checkbox)
                
                container.label = label #type: ignore
                container.checkbox = checkbox #type: ignore
                self.list_options.setItemWidget(item, container)
                
            self.list_options.blockSignals(False)

            self.btn_add_opt.setEnabled(not is_frozen)
            self.btn_remove_opt.setEnabled(not is_frozen)
            self.txt_scen_name.setEnabled(not is_frozen)
            
            if is_frozen:
                self.custom_option_group.setTitle(f"Options for [{name}] (FROZEN - Tree Scenario)")

            self.create_xml_tabs()

    # ---------------------------------------------------------------------
    # Global Component Lifecycle Synchronizers
    # ---------------------------------------------------------------------

    def auto_commit_current_form(self):
        """Commits changes immediately to the controller dictionary representation."""

        current_item = self.scen_list_widget.currentItem()

        if current_item:
            name = current_item.text()

            state = self.controller.scenario_states.get(name, {})
            if state.get("frozen", False):
                return

            new_state = self.get_form_state()
            new_state["frozen"] = False
            self.controller.scenario_states[name] = new_state

            self.main_controller.save_project_payload()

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
        self.controller.scenario_states[name] = {
            "common_options": {
                "n": self.n_box.value()
            },
            "custom_options": self.get_form_state()["custom_options"]
        }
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

    def show_scenario_context_menu(self, pos):
        item = self.scen_list_widget.itemAt(pos)
        if not item:
            return

        self.scen_list_widget.setCurrentItem(item)
        scenario_name = item.text()

        menu = QMenu(self)
        remove_action = menu.addAction("Remove Scenario")
        selected_action = menu.exec(self.scen_list_widget.mapToGlobal(pos))

        if selected_action == remove_action:
            self.handle_remove_scenario(scenario_name)

    def handle_remove_scenario(self, scenario_name: str):
        usage_count = self.main_controller.get_scenario_usage_count(scenario_name)

        if usage_count > 0:
            confirmation = QMessageBox.question(
                self,
                "Confirm Scenario Removal",
                f"are you sure? {scenario_name} is used in {usage_count} test cases",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )

            if confirmation != QMessageBox.StandardButton.Yes:
                return

        was_removed = self.main_controller.remove_scenario(scenario_name)
        if was_removed:
            self.refresh_list()

    def handle_export_scen_file(self):
        current_item = self.scen_list_widget.currentItem()

        if not current_item:
            QMessageBox.warning(self, "No Selection", "Select a scenario configuration block to output.")
            return

        name = current_item.text()

        state = self.controller.scenario_states.get(
            name, 
            {"common_options": {"n": 1}, "custom_options": {}})

        file_payload = {
            "scenario_name": name,
            "common_options": state.get("common_options", {"n": 1}),
            "custom_options": state.get("custom_options", {})
        }

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Scenario JSON File",
            f"{name}.scen.json",
            "Scenario Config (*.json)")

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
            # New format
            state = {"common_options": file_payload.get("common_options"), 
                     "custom_options": file_payload.get("custom_options")}

            if name in self.get_scenarios_callback():
                name = f"{name}_Imported"

            self.controller.scenario_states[name] = state
            self.add_scenario_callback(name)
            self.refresh_list()
            QMessageBox.information(
                self,
                "Success",
                f"Scenario configuration '{name}' parsed successfully."
            )

        except Exception as e:
            QMessageBox.critical(
                self,
                "Parse Failure",
                f"Could not map scenario properties down to workspace structure:\n{str(e)}"
            )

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
                    self.load_scenario_to_form(prev_name)
                    break
        elif self.scen_list_widget.count() > 0:
            self.scen_list_widget.setCurrentRow(0)
            self.load_scenario_to_form(self.scen_list_widget.item(0).text())
        else:
            self.custom_option_group.setTitle("Custom Options for [No Scenario Selected]")
            self.list_options.blockSignals(True)
            self.list_options.clear()
            self.list_options.blockSignals(False)
            
            self.n_box.blockSignals(True)
            self.n_box.setValue(1)
            self.n_box.setEnabled(False)
            self.n_box.blockSignals(False)

            self.btn_add_opt.setEnabled(False)
            self.btn_remove_opt.setEnabled(False)
            
            # Switch XML Editors to unselected state
            if hasattr(self.main_controller, 'postpro_editor') and self.main_controller.postpro_editor: 
                self.main_controller.postpro_editor.editor.clear()
                self.main_controller.postpro_editor.editor.setReadOnly(True)
            if hasattr(self.main_controller, 'gendi_editor') and self.main_controller.gendi_editor: 
                self.main_controller.gendi_editor.editor.clear()
                self.main_controller.gendi_editor.editor.setReadOnly(True)

    def update_selected_option(self, current, previous):
        if not current:
            return
        widget = self.list_options.itemWidget(current)
        if not widget:
            return

        current_scen_item = self.scen_list_widget.currentItem()
        is_frozen = False
        if current_scen_item:
            state = self.controller.scenario_states.get(current_scen_item.text(), {})
            is_frozen = state.get("frozen", False)

        self.main_controller.selected_option = widget.label.text() #type: ignore
        self.btn_save.setEnabled(not is_frozen)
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

    