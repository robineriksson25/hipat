from __future__ import annotations
import os
import json
import ctypes
import ctypes.wintypes
import logging
from datetime import datetime
from typing import TYPE_CHECKING
from PySide6.QtWidgets import QMessageBox
from PySide6.QtCore import QTimer
from controllers.tab_controllers import ScenarioController, AnalysisController, OptionController, OptionHandler, ScenarioTreeController
from gui.editors.xml_editor import InlineXMLEditor
import linker.tapih_interface as tp
from shutil import rmtree, copytree, ignore_patterns

_logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    import windows.app as ap

class Controller:
    """Central application controller managing project state, file paths, and execution."""
    def __init__(self, home: str):
        self.scenarioController = ScenarioController()
        self.analysisController = AnalysisController()
        self.optionController = OptionController()
        self.scenarioTreeController = ScenarioTreeController()
        self.optionHandler = OptionHandler(self)
        self.app: ap.HiPATStudio
        self.hipat_home = home
        self.current_project_path = None
        self.tapih = None
        self.data = {}
        self.workspace_scenarios = []
        self.active_input_stream = "log_txt"
        self.file_paths = self._default_file_paths()
        self.selected_option = ""
        self.project_options = set()
        self.postpro_editor: InlineXMLEditor
        self.gendi_editor: InlineXMLEditor
        self.test_running = False
        self.process = None
        self.preferences_path = os.path.join(self.hipat_home, "preferences.json")

    @property
    def default_cloning_template(self) -> str:
        """Path to the cloning template bundled with HiPAT, used by default for any project."""
        return os.path.join(self.hipat_home, "tapih", "GENDI_CLONAGE.popudt")

    def _default_file_paths(self) -> dict:
        """Return a fresh file_paths mapping with the default cloning template applied."""
        paths = {k: '' for k in ["gendi_command", "log_txt", "trajectory_xpf", "gendi_params", "postpro_params", "cloning_template"]}
        paths["cloning_template"] = self.default_cloning_template
        return paths

    def save_preferences(self):
        try:
            prefs = {}
            if os.path.exists(self.preferences_path):
                with open(self.preferences_path, 'r', encoding='utf-8') as f:
                    prefs = json.load(f)
            prefs["last_project"] = self.current_project_path
            with open(self.preferences_path, 'w', encoding='utf-8') as f:
                json.dump(prefs, f, indent=4)
        except Exception as e:
            _logger.error(f"Failed to save preferences: {e}")

    @property
    def has_project(self) -> bool:
        return self.current_project_path is not None

    def new_project(self, path: str):
        """Initialize a fresh project at the given path and configure tapih."""
        if self.test_running:
            self.kill_running_process()
        self.test_running = False
        self.current_project_path = path
        self.tapih = tp.TapihInterface(self)
        self.workspace_scenarios = []
        self.active_input_stream = "log_txt"
        self.file_paths = self._default_file_paths()
        self.selected_option = ""
        self.scenarioController.set_state({})
        self.analysisController.set_state({})
        self.optionController.set_state({})
        self.scenarioTreeController.set_state({"base_scenario": None, "nodes": {}})
        self.project_options = set()
        self.tapih.new_project()
        self.save_project_payload()
        self.save_preferences()
        self.app.on_project_loaded()

    def open_project(self, path: str):
        """Load an existing project from disk and refresh the UI."""
        self.current_project_path = path
        self.tapih = tp.TapihInterface(self)
        self.load_project_payload(path)
        self.save_preferences()
        self.app.on_project_loaded()

    def duplicate_project(self, dest_path: str):
        """Copy the current project into dest_path, register a new tapih batch, and switch to the copy."""
        if not self.has_project:
            return

        # Persist the latest in-memory state so the copy is up to date.
        self.save_project_payload()

        src_path = self.current_project_path
        if os.path.normcase(os.path.abspath(dest_path)) == os.path.normcase(os.path.abspath(src_path)):
            raise ValueError("The destination folder is the same as the current project.")

        # Copy the project tree, skipping the transient results directory.
        copytree(src_path, dest_path, dirs_exist_ok=True, ignore=ignore_patterns("results"))

        if self.test_running:
            self.kill_running_process()
        self.test_running = False

        # Switch to the duplicated project and register a fresh tapih batch for it.
        self.current_project_path = dest_path
        self.tapih = tp.TapihInterface(self)
        self.tapih.new_project()
        self.load_project_payload(dest_path)
        self.save_project_payload()
        self.save_preferences()
        self.app.on_project_loaded()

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

    def remove_option(self, name: str) -> bool:
        removed = False

        if name in self.project_options:
            self.project_options.remove(name)
            removed = True

        opt_state = self.optionController.get_state()
        if name in opt_state:
            opt_state.pop(name, None)
            removed = True

        for scen_state in self.scenarioController.get_state().values():
            custom_options = scen_state.get("custom_options", {})
            if name in custom_options:
                custom_options.pop(name, None)
                removed = True

        if self.selected_option == name:
            self.selected_option = ""

        if self.has_project:
            opt_file = os.path.join(self.current_project_path, "options", f"{name}.opt.json")
            if os.path.exists(opt_file):
                try:
                    os.remove(opt_file)
                except OSError:
                    pass

        if removed:
            self.save_project_payload()

        return removed
        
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
        """Serialize all project state (scenarios, test cases, options) to disk."""
        if not self.has_project:
            return
        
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

            common_options = state.get("common_options", {"n": 1})

            custom_options = state.get("custom_options", {})

            for option in self.project_options:
                custom_options.setdefault(option, False)

            payload = {
                "scenario_name": name,
                "common_options": common_options,
                "custom_options": custom_options,
                "frozen": state.get("frozen", False)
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
            
        active_tc = ""
        if hasattr(self, 'app') and self.app and hasattr(self.app, 'tab_analysis'):
            curr = self.app.tab_analysis.tc_list_widget.currentItem()
            if curr:
                active_tc = curr.text()
        if not active_tc and analysis_state:
            active_tc = list(analysis_state.keys())[0]


        # Save sntr.json
        sntr_path = os.path.join(self.current_project_path, "sntr.json")
        try:
            with open(sntr_path, 'w') as f:
                json.dump(self.scenarioTreeController.get_state(), f, indent=2)
        except Exception as e:
            _logger.error(f"Failed to write sntr.json: {e}")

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
        """Deserialize project state from a project directory."""
        main_json_path = os.path.join(source_dir, "project.json")
        if not os.path.exists(main_json_path):
            QMessageBox.critical(self.app, "Read Error", "Core project.json configuration index missing.")
            return
            
        try:
            with open(main_json_path, 'r') as f:
                self.data = json.load(f)
            
            self.file_paths = self.data.get("file_paths", self.file_paths)
            if not self.file_paths.get("cloning_template"):
                self.file_paths["cloning_template"] = self.default_cloning_template
            self.active_input_stream = self.data.get("active_input_stream", "log_txt")
            self.workspace_scenarios = self.data.get("workspace_scenarios", [])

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
                        ),
                        "frozen": scen_payload.get("frozen", False)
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

            # Load sntr.json best-effort
            sntr_path = os.path.join(source_dir, "sntr.json")
            if os.path.exists(sntr_path):
                try:
                    with open(sntr_path, 'r') as f:
                        sntr_state = json.load(f)
                    # Verify nodes against workspace configurations to mark invalid nodes
                    if "nodes" in sntr_state:
                        for node_id, node_data in sntr_state["nodes"].items():
                            num_invalid = 0
                            if sntr_state.get("base_scenario") not in loaded_scenario_states:
                                num_invalid += 1
                            for opt, val in node_data.get("option_assignments", {}).items():
                                if opt not in self.project_options:
                                    num_invalid += 1
                            node_data["is_invalid"] = num_invalid > 0
                    self.scenarioTreeController.set_state(sntr_state)
                except Exception as e:
                    _logger.error(f"Failed to load sntr.json: {e}")
                    self.scenarioTreeController.set_state({"base_scenario": None, "nodes": {}})
            else:
                self.scenarioTreeController.set_state({"base_scenario": None, "nodes": {}})

            self.app.statusBar().showMessage(f"Project loaded successfully.", 3000)
        except Exception as e:
            QMessageBox.critical(self.app, "Read Error", f"Could not map target project contents:\n{str(e)}")

    def load_project_payload_headless(self, source_dir: str):
        """Deserialize project state from disk without any GUI interaction (for CLI use)."""
        main_json_path = os.path.join(source_dir, "project.json")
        if not os.path.exists(main_json_path):
            raise FileNotFoundError(f"Core project.json missing: {main_json_path}")

        with open(main_json_path, 'r') as f:
            self.data = json.load(f)

        self.file_paths = self.data.get("file_paths", {})
        if not self.file_paths.get("cloning_template"):
            self.file_paths["cloning_template"] = self.default_cloning_template
        self.active_input_stream = self.data.get("active_input_stream", "log_txt")
        self.workspace_scenarios = self.data.get("workspace_scenarios", [])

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
                    "common_options": scen_payload.get("common_options", {"n": 1}),
                    "custom_options": scen_payload.get("custom_options", {}),
                    "frozen": scen_payload.get("frozen", False),
                }
        self.scenarioController.set_state(loaded_scenario_states)

        # Deserialize Test Case Configurations
        analysis_data = self.data.get("analysis_config", {})
        test_case_paths = analysis_data.get("test_case_paths", {})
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
                    loaded_opt_states[name] = json.load(of)
        self.optionController.set_state(loaded_opt_states)

    def delete_project(self):
        """Remove the project directory and clean up tapih batch configuration."""
        rmtree(self.current_project_path)
        self.tapih.delete_project()
        self.current_project_path = None
        self.save_preferences()
        self.tapih = None
        self.workspace_scenarios = []
        self.project_options = set()
        self.scenarioController.set_state({})
        self.analysisController.set_state({})
        self.optionController.set_state({})
        self.scenarioTreeController.set_state({"base_scenario": None, "nodes": {}})
        self.app.on_project_closed()

    def register_scenario(self, name: str):
        if name not in self.workspace_scenarios:
            self.workspace_scenarios.append(name)
            self.save_project_payload()

    def get_scenario_usage_count(self, scenario_name: str) -> int:
        usage_count = 0
        for tc_state in self.analysisController.get_state().values():
            linked_scenarios = tc_state.get("listInputScen", [])
            if scenario_name in linked_scenarios:
                usage_count += 1
        return usage_count

    def remove_scenario(self, scenario_name: str) -> bool:
        scenario_exists = (
            scenario_name in self.workspace_scenarios
            or scenario_name in self.scenarioController.get_state()
        )
        if not scenario_exists:
            return False

        if scenario_name in self.workspace_scenarios:
            self.workspace_scenarios.remove(scenario_name)

        self.scenarioController.get_state().pop(scenario_name, None)

        for tc_state in self.analysisController.get_state().values():
            linked_scenarios = tc_state.get("listInputScen", [])
            tc_state["listInputScen"] = [s for s in linked_scenarios if s != scenario_name]

        if self.has_project:
            scen_file = os.path.join(self.current_project_path, "scenarios", f"{scenario_name}.scen.json")
            if os.path.exists(scen_file):
                try:
                    os.remove(scen_file)
                except OSError:
                    pass

        self.save_project_payload()

        if hasattr(self, 'app') and self.app and hasattr(self.app, 'tab_analysis'):
            self.app.tab_analysis.load_state_from_controller()
            self.app.tab_analysis.refresh_available_scenarios()

        return True

    def fetch_scenarios(self) -> list:
        return self.workspace_scenarios

    def remove_test_case(self, test_case_name: str) -> bool:
        tc_states = self.analysisController.get_state()
        if test_case_name not in tc_states:
            return False

        tc_states.pop(test_case_name, None)

        if self.has_project:
            tc_file = os.path.join(self.current_project_path, "testcases", f"{test_case_name}.tc.json")
            if os.path.exists(tc_file):
                try:
                    os.remove(tc_file)
                except OSError:
                    pass

        self.save_project_payload()

        if hasattr(self, 'app') and self.app and hasattr(self.app, 'tab_analysis'):
            self.app.tab_analysis.load_state_from_controller()

        return True
    
    def sync_active_stream_state(self):
        if self.app.rad_gendi.isChecked(): self.active_input_stream = "gendi_command"
        elif self.app.rad_log.isChecked(): self.active_input_stream = "log_txt"
        elif self.app.rad_traj.isChecked(): self.active_input_stream = "trajectory_xpf"
        
        self.app.update_on_load()
        self.save_project_payload()

    def get_available_test_cases(self) -> list:
        if not self.has_project:
            return []
        tc_dir = os.path.join(self.current_project_path, "testcases")
        if not os.path.exists(tc_dir):
            return []
        
        tcs = []
        for f in os.listdir(tc_dir):
            if f.endswith(".tc.json"):
                label = f[:-8] # Strip '.tc.json' suffix to extract raw label signature
                tcs.append(label)
        return sorted(tcs)
    
    def get_total_n_runs(self) -> int:
        total_n = 0
        suite_state = self.scenarioController.get_state()
        
        for scen_name in getattr(self, "run_scens", []):
            if scen_name in suite_state:
                scen_data = suite_state[scen_name]
                common_opts = scen_data.get("common_options", {})
                total_n += common_opts.get("n", 0) + 1
                
        return total_n
    
    def trigger_pipeline_run(self):
            exec_tab = self.app.execution_tab

            self.save_project_payload()

            self.run_tcs = [item.text() for item in exec_tab.execution_tc_list.selectedItems()]
            self.run_scens = exec_tab.resolve_dependencies(self.run_tcs)
            exec_options = exec_tab.get_exec_options()
            _logger.info(f"Target Test Cases: {self.run_tcs}")
            _logger.info(f"Target Required Scenarios: {self.run_scens}")

            self.tapih.config(exec_options)
            self.n_runs = self.get_total_n_runs()

            self.process = self.tapih.run_detached()
            self._write_run_state()
            exec_tab.on_exec_start()
            self._start_completion_poll()

    def _run_state_path(self) -> str:
        return os.path.join(self.current_project_path, 'results', '.hipat_run.json')

    def _write_run_state(self):
        os.makedirs(os.path.dirname(self._run_state_path()), exist_ok=True)
        state = {
            "pid": self.process.pid,
            "start_time": datetime.now().isoformat(),
            "n_runs": self.n_runs,
            "log_filepath": self.tapih.log_filepath,
        }
        with open(self._run_state_path(), 'w') as f:
            json.dump(state, f, indent=2)

    def _clear_run_state(self):
        path = self._run_state_path()
        if os.path.exists(path):
            os.remove(path)

    def _start_completion_poll(self):
        self._poll_timer = QTimer()
        self._poll_timer.timeout.connect(self._check_process_done)
        self._poll_timer.start(2000)

    def _check_process_done(self):
        if self.process.poll() is not None:
            self._poll_timer.stop()
            self._clear_run_state()
            self.app.execution_tab.on_exec_finished()

    def check_for_existing_run(self):
        if not self.has_project:
            return
        state_path = self._run_state_path()
        if not os.path.exists(state_path):
            return

        try:
            with open(state_path, 'r') as f:
                state = json.load(f)
        except (json.JSONDecodeError, OSError):
            os.remove(state_path)
            return

        mode = state.get('mode', 'local')
        pid = state.get('pid')
        if pid is None:
            os.remove(state_path)
            return

        if mode == 'remote':
            self._reconnect_remote_run(state)
        else:
            self._reconnect_local_run(state, pid)

    def _reconnect_local_run(self, state: dict, pid: int):
        if self._is_pid_alive(pid):
            self.n_runs = state['n_runs']
            self.test_running = True
            self._reconnect_pid = pid
            self.process = None
            self.app.execution_tab.on_exec_start(resume=True)
            self._start_reconnected_poll(pid)
        else:
            os.remove(self._run_state_path())
            self.app.execution_tab.show_pdf()
            self.app.statusBar().showMessage("Background test run completed.", 5000)

    def _reconnect_remote_run(self, state: dict):
        from linker.remote_runner import RemoteRunner
        from linker.monitor import RemoteMonitor

        runner = RemoteRunner(
            host=state["host"],
            port=state["port"],
            username=state["username"],
            remote_tapih_path=state["remote_tapih_path"],
            remote_work_dir=state["remote_work_dir"],
        )
        try:
            runner.connect()
        except Exception:
            os.remove(self._run_state_path())
            return

        pid = state["pid"]
        if runner.is_running(pid):
            self.n_runs = state['n_runs']
            self.test_running = True
            self._remote_runner = runner
            self._remote_pid = pid
            self.app.execution_tab.on_exec_start(remote=True)
            self._remote_monitor = RemoteMonitor(self.app.execution_tab, runner)
            self._start_remote_completion_poll(pid)
        else:
            results_dir = os.path.join(self.current_project_path, 'results')
            runner.download_pdf(results_dir)
            runner.disconnect()
            os.remove(self._run_state_path())
            self.app.execution_tab.show_pdf()
            self.app.statusBar().showMessage("Remote test run completed.", 5000)

    def _start_reconnected_poll(self, pid: int):
        self._poll_timer = QTimer()
        self._poll_timer.timeout.connect(lambda: self._check_pid_done(pid))
        self._poll_timer.start(2000)

    def _check_pid_done(self, pid: int):
        if not self._is_pid_alive(pid):
            self._poll_timer.stop()
            self._clear_run_state()
            self.app.execution_tab.on_exec_finished()
            self.app.execution_tab.show_pdf()

    @staticmethod
    def _is_pid_alive(pid: int) -> bool:
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        handle = ctypes.windll.kernel32.OpenProcess(
            PROCESS_QUERY_LIMITED_INFORMATION, False, pid
        )
        if not handle:
            return False
        exit_code = ctypes.wintypes.DWORD()
        result = ctypes.windll.kernel32.GetExitCodeProcess(
            handle, ctypes.byref(exit_code)
        )
        ctypes.windll.kernel32.CloseHandle(handle)
        if not result:
            return False
        return exit_code.value == STILL_ACTIVE

    def kill_running_process(self):
        if hasattr(self, '_remote_runner') and self._remote_runner:
            if hasattr(self, '_remote_pid'):
                self._remote_runner.kill_remote(self._remote_pid)
            if hasattr(self, '_remote_monitor') and self._remote_monitor:
                self._remote_monitor.stop()
            self._remote_runner.disconnect()
            self._remote_runner = None
        elif self.process is not None:
            self.process.terminate()
        elif hasattr(self, '_reconnect_pid'):
            PROCESS_TERMINATE = 0x0001
            handle = ctypes.windll.kernel32.OpenProcess(
                PROCESS_TERMINATE, False, self._reconnect_pid
            )
            if handle:
                ctypes.windll.kernel32.TerminateProcess(handle, 1)
                ctypes.windll.kernel32.CloseHandle(handle)
        self._clear_run_state()
        self.test_running = False

    def _load_remote_config(self) -> dict | None:
        config_path = os.path.join(self.current_project_path, "remote.json")
        if not os.path.exists(config_path):
            return None
        with open(config_path, 'r') as f:
            return json.load(f)

    def trigger_remote_pipeline_run(self):
        from linker.remote_runner import RemoteRunner
        from linker.monitor import RemoteMonitor

        exec_tab = self.app.execution_tab
        cfg = self._load_remote_config()
        if not cfg:
            QMessageBox.warning(self.app, "No Remote Config",
                                "Configure a remote server first (Configure Remote...).")
            return

        self.save_project_payload()

        self.run_tcs = [item.text() for item in exec_tab.execution_tc_list.selectedItems()]
        self.run_scens = exec_tab.resolve_dependencies(self.run_tcs)
        exec_options = exec_tab.get_exec_options()

        self.tapih.config(exec_options)
        self.n_runs = self.get_total_n_runs()

        runner = RemoteRunner(
            host=cfg["host"],
            port=cfg["port"],
            username=cfg["username"],
            remote_tapih_path=cfg["remote_tapih_path"],
            remote_work_dir=cfg["remote_work_dir"],
        )

        try:
            runner.connect()
            runner.upload_configs(self.tapih.tapih_path, self.tapih.batch_name)
            remote_pid = runner.start_run(self.tapih.batch_name)
        except Exception as e:
            runner.disconnect()
            QMessageBox.critical(self.app, "Remote Run Failed", f"Could not start remote run:\n{e}")
            return

        self._remote_runner = runner
        self._remote_pid = remote_pid
        self._write_remote_run_state(remote_pid, cfg)

        exec_tab.on_exec_start(remote=True)
        self._remote_monitor = RemoteMonitor(exec_tab, runner)
        self._start_remote_completion_poll(remote_pid)

    def _write_remote_run_state(self, pid: int, cfg: dict):
        os.makedirs(os.path.dirname(self._run_state_path()), exist_ok=True)
        state = {
            "mode": "remote",
            "pid": pid,
            "start_time": datetime.now().isoformat(),
            "n_runs": self.n_runs,
            "host": cfg["host"],
            "port": cfg["port"],
            "username": cfg["username"],
            "remote_tapih_path": cfg["remote_tapih_path"],
            "remote_work_dir": cfg["remote_work_dir"],
        }
        with open(self._run_state_path(), 'w') as f:
            json.dump(state, f, indent=2)

    def _start_remote_completion_poll(self, pid: int):
        self._poll_timer = QTimer()
        self._poll_timer.timeout.connect(lambda: self._check_remote_done(pid))
        self._poll_timer.start(5000)

    def _check_remote_done(self, pid: int):
        try:
            if not self._remote_runner.is_running(pid):
                self._poll_timer.stop()
                if hasattr(self, '_remote_monitor') and self._remote_monitor:
                    self._remote_monitor.stop()
                results_dir = os.path.join(self.current_project_path, 'results')
                self._remote_runner.download_pdf(results_dir)
                self._remote_runner.disconnect()
                self._remote_runner = None
                self._clear_run_state()
                self.app.execution_tab.on_exec_finished()
                self.app.execution_tab.show_pdf()
        except Exception:
            pass