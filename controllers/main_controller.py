from windows.startup import HiPATStartupDialog
import os
import json
from PySide6.QtWidgets import QMessageBox, QApplication
from PySide6.QtCore import QProcess
import windows.app as ap
from controllers.tab_controllers import ScenarioController, AnalysisController, OptionController, OptionHandler
from gui.editors.xml_editor import InlineXMLEditor
import linker.tapih_interface as tp
from gui import terminal
class Controller:
    def __init__(self, launcher: HiPATStartupDialog, home: str):
        self.scenarioController = ScenarioController()
        self.analysisController = AnalysisController()
        self.optionController = OptionController()
        self.optionHandler = OptionHandler(self)
        self.app : ap.HiPATStudio
        self.launcher = launcher
        self.hipat_home = home
        self.current_project_path = launcher.project_path

        self.tapih = tp.TapihInterface(self)

        self.data = {}
        self.workspace_scenarios = []
        self.active_input_stream = "log_txt"
        self.file_paths = {k: '' for k in ["gendi_command", "log_txt", "trajectory_xpf", "gendi_params", "postpro_params"]}
        self.selected_option = ""
        self.project_options = set()
        self.postpro_editor: InlineXMLEditor
        self.gendi_editor: InlineXMLEditor
    
    def save_vs_load(self):
        if self.launcher.is_new:
            self.workspace_scenarios = []
            self.save_project_payload()
            self.tapih.new_project()
        else:
            self.load_project_payload(self.current_project_path)

    def register_option(self, name: str):
            """Register a new option name."""
            if name not in self.project_options:
                self.project_options.add(name)
                
                # Init empty state for the new option to ensure it gets serialized
                opt_state = self.optionController.get_state()
                opt_state[name] = {"gendi_diff": "", "postpro_diff": ""}
                
                self.save_project_payload()

    def get_options(self) -> list:
        """Return list of all registered option names."""
        return list(self.project_options)
        
    def save_option(self):
            if not len(self.selected_option):
                return
                
            gendi_new = self.gendi_editor.save_xml_content()
            postpro_new = self.postpro_editor.save_xml_content()
            
            if gendi_new and postpro_new:
                option_payload = self.optionHandler.option_data(gendi_new, postpro_new)
                
                # Update option state internally
                opt_state = self.optionController.get_state()
                opt_state[self.selected_option] = {
                    "gendi_diff": option_payload["gendi_diff"],
                    "postpro_diff": option_payload["postpro_diff"]
                }
                
                # Trigger master save to write all configured files
                self.save_project_payload()
    
    def save_project_payload(self):
        if hasattr(self, 'app') and self.app and hasattr(self.app, 'tab_analysis'):
            self.app.tab_analysis.sync_view_to_controller()
        
        opt_dir = os.path.join(self.current_project_path, "options")
        scen_dir = os.path.join(self.current_project_path, "scenarios")
        tc_dir = os.path.join(self.current_project_path, "testcases")
        os.makedirs(opt_dir, exist_ok=True)
        os.makedirs(scen_dir, exist_ok=True)
        os.makedirs(tc_dir, exist_ok=True)
        
        option_state = self.optionController.get_state()
        opt_paths = {}
        for name, data in option_state.items():
            opt_filename = f"{name}.opt.json"
            opt_filepath = os.path.join(opt_dir, opt_filename)
            with open(opt_filepath, 'w') as f:
                json.dump({"option_name": name, "gendi_diff": data["gendi_diff"], "postpro_diff": data["postpro_diff"]}, f, indent=2)
            opt_paths[name] = os.path.join("options", opt_filename)
        
        # Serialize Scenario Configurations
        suite_state = self.scenarioController.get_state()
        scenario_paths = {}
        for name, state in suite_state.items():

            scen_filename = f"{name}.scen.json"
            scen_filepath = os.path.join(scen_dir, scen_filename)

            common_options = state.get(
                "common_options",
                {
                    "n": 1
                }
            )

            custom_options = state.get(
                "custom_options",
                {}
            )

            for option in self.project_options:
                custom_options.setdefault(option, False)

            payload = {
                "scenario_name": name,
                "common_options": common_options,
                "custom_options": custom_options
            }

            with open(scen_filepath, 'w') as f:
                json.dump(payload, f, indent=2)

            scenario_paths[name] = os.path.join("scenarios", scen_filename)
            
        # Serialize Multiple Test Case Configurations
        analysis_state = self.analysisController.get_state()
        test_case_paths = {}
        for name, state_data in analysis_state.items():
            tc_filename = f"{name}.tc.json"
            tc_filepath = os.path.join(tc_dir, tc_filename)
            with open(tc_filepath, 'w') as f:
                json.dump(state_data, f, indent=2)
            test_case_paths[name] = os.path.join("testcases", tc_filename)
            
        # Determine active selection hook
        active_tc = ""
        if hasattr(self, 'app') and self.app and hasattr(self.app, 'tab_analysis'):
            curr = self.app.tab_analysis.tc_list_widget.currentItem()
            if curr:
                active_tc = curr.text()
        if not active_tc and analysis_state:
            active_tc = list(analysis_state.keys())[0]


        # Update payload
        payload = {
            "file_paths": self.file_paths,
            "active_input_stream": self.active_input_stream,
            "workspace_scenarios": self.workspace_scenarios,
            "suite_config": {"scenario_paths": scenario_paths},
            "analysis_config": {"test_case_paths": test_case_paths, "active_test_case": active_tc},
            "options": list(opt_paths.keys()),
            "option_paths": opt_paths
        }
        
        main_json_path = os.path.join(self.current_project_path, "project.json")
        try:
            with open(main_json_path, 'w') as f:
                json.dump(payload, f, indent=2)
                self.app.statusBar().showMessage(f"Project directory successfully updated: {self.current_project_path}", 3000)
        except Exception as e:
            return f"[ERROR] Could not write project index JSON: {e}"
        
        
        
    def load_project_payload(self, source_dir: str):
        main_json_path = os.path.join(source_dir, "project.json")
        if not os.path.exists(main_json_path):
            QMessageBox.critical(self.app, "Read Error", "Core project.json configuration index missing.")
            return
            
        try:
            with open(main_json_path, 'r') as f:
                self.data = json.load(f)
            
            self.file_paths = self.data.get("file_paths", self.file_paths)
            self.active_input_stream = self.data.get("active_input_stream", "log_txt")
            self.workspace_scenarios = self.data.get("workspace_scenarios", [])
            self.app.update_on_load()

            # Deserialize Scenario Configurations
            suite_data = self.data.get("suite_config", {})
            scenario_paths = suite_data.get("scenario_paths", {})
            loaded_scenario_states = {}
            for name, rel_path in scenario_paths.items():
                abs_path = os.path.normpath(os.path.join(source_dir, rel_path))
                if os.path.exists(abs_path):
                    with open(abs_path, 'r') as sf:
                        scen_payload = json.load(sf)
                    loaded_scenario_states[name] = {
                        "common_options": scen_payload.get(
                            "common_options",
                            {
                                "n": 1
                            }
                        ),
                        "custom_options": scen_payload.get(
                            "custom_options",
                            {}
                        )
                    }
            self.scenarioController.set_state(loaded_scenario_states)
            
            # Deserialize Test Case Configurations
            analysis_data = self.data.get("analysis_config", {})
            test_case_paths = analysis_data.get("test_case_paths", {})
            active_tc = analysis_data.get("active_test_case")
            
            loaded_tc_states = {}
            for name, rel_path in test_case_paths.items():
                tc_abs_path = os.path.normpath(os.path.join(source_dir, rel_path))
                if os.path.exists(tc_abs_path):
                    with open(tc_abs_path, 'r') as tcf:
                        loaded_tc_states[name] = json.load(tcf)
            self.analysisController.set_state(loaded_tc_states)

            self.project_options = set(self.data.get("options", []))
            
            # Deserialize Option Configurations
            opt_paths = self.data.get("option_paths", {})
            loaded_opt_states = {}
            for name, rel_path in opt_paths.items():
                abs_path = os.path.normpath(os.path.join(source_dir, rel_path))
                if os.path.exists(abs_path):
                    with open(abs_path, 'r') as of:
                        opt_payload = json.load(of)
                        loaded_opt_states[name] = opt_payload
            self.optionController.set_state(loaded_opt_states)

            # Sync to the editors
            if hasattr(self, 'app') and self.app:
                if hasattr(self.app, 'tab_analysis'):
                    self.app.tab_analysis.load_state_from_controller()
                    if active_tc and active_tc in loaded_tc_states:
                        for i in range(self.app.tab_analysis.tc_list_widget.count()):
                            if self.app.tab_analysis.tc_list_widget.item(i).text() == active_tc:
                                self.app.tab_analysis.tc_list_widget.setCurrentRow(i)
                                self.app.tab_analysis.load_test_case_to_form(active_tc)
                                break
                if hasattr(self.app, 'tab_suite'):
                    self.app.tab_suite.refresh_list()

            self.app.statusBar().showMessage(f"Project loaded successfully.", 3000)
        except Exception as e:
            QMessageBox.critical(self.app, "Read Error", f"Could not map target project contents:\n{str(e)}")

    def register_scenario(self, name: str):
        if name not in self.workspace_scenarios:
            self.workspace_scenarios.append(name)
            self.save_project_payload()

    def fetch_scenarios(self) -> list:
        return self.workspace_scenarios
    
    def sync_active_stream_state(self):
        if self.app.rad_gendi.isChecked(): self.active_input_stream = "gendi_command"
        elif self.app.rad_log.isChecked(): self.active_input_stream = "log_txt"
        elif self.app.rad_traj.isChecked(): self.active_input_stream = "trajectory_xpf"
        
        self.app.update_on_load()
        self.save_project_payload()

    def get_available_test_cases(self) -> list:
        tc_dir = os.path.join(self.current_project_path, "testcases")
        if not os.path.exists(tc_dir):
            return []
        
        tcs = []
        for f in os.listdir(tc_dir):
            if f.endswith(".tc.json"):
                label = f[:-8] # Strip '.tc.json' suffix to extract raw label signature
                tcs.append(label)
        return sorted(tcs)

    def resolve_dependencies(self, selected_test_cases: list) -> list:
        tc_dir = os.path.join(self.current_project_path, "testcases")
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

    def trigger_pipeline_run(self):
            self.save_project_payload()
            
            # Capture the variables right when the user clicks 'RUN TESTS'
            self.run_tcs = [item.text() for item in self.app.execution_tc_list.selectedItems()]
            self.run_scens = self.resolve_dependencies(self.run_tcs)
            enable_skips = self.app.skipBox.isChecked()
            # For validation / tracking:
            print(f"[EXECUTION] Target Test Cases: {self.run_tcs}")
            print(f"[EXECUTION] Target Required Scenarios: {self.run_scens}")

            self.tapih.config(enable_skips)
            self.process = QProcess()
            self.process.finished.connect(self.app.show_pdf)
            
            self.tapih.run(self.process)
