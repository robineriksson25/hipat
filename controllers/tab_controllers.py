from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from controllers.main_controller import Controller
from linker.xml_differ import xml_diff
class ScenarioController:
    """Stores and retrieves per-scenario configuration states."""
    def __init__(self):
        # Centralized memory map tracking parameters for EVERY scenario name separately
        # Format: { "Scenario_Name": { "n": 2, "trZupt": False, ... } }
        self.scenario_states = {}

    def get_state(self) -> dict:
        return self.scenario_states

    def set_state(self, states: dict):
        if states is None:
            return
        self.scenario_states = states

class AnalysisController:
    """Stores and retrieves per-test-case configuration states."""
    def __init__(self):
        # Centralized memory map tracking configuration states for each test case separately
        # Format: { "TestCase_Label": { "direction": "merge", "n_sigma": 5, ... } }
        self.test_case_states = {}

    def get_state(self) -> dict:
        return self.test_case_states

    def set_state(self, states: dict):
        if states is None:
            return
        self.test_case_states = states

class OptionController:
    """Stores and retrieves per-option diff states (gendi/postpro)."""
    def __init__(self):
        self.option_states = {}

    def get_state(self) -> dict:
        return self.option_states
    
    def set_state(self, states: dict):
        if states is None:
            return
        self.option_states = states

class ScenarioTreeController:
    """Stores the scenario branching tree structure (nodes, edges, assignments)."""
    def __init__(self):
        # Format:
        # {
        #   "base_scenario": "Scenario_Name",
        #   "nodes": {
        #       "node_id": {
        #           "parent_id": "parent_node_id_or_none",
        #           "option_assignments": {"opt1": True, "opt2": False},
        #           "scenario_name": "Generated_Name",
        #           "is_invalid": False,
        #           "pos_x": 0.0,
        #           "pos_y": 0.0
        #       }
        #   }
        # }
        self.tree_state = {"base_scenario": None, "nodes": {}}

    def get_state(self) -> dict:
        return self.tree_state

    def set_state(self, state: dict):
        if state is None:
            return
        self.tree_state = state

class OptionHandler:
    """Computes XML diffs between base config and the current editor state."""
    def __init__(self, controller: 'Controller'):
        self.controller = controller

    def option_data(self, gendi_new, postpro_new):
        """Generate gendi and postpro diffs against the base XML files."""
        with open(self.controller.file_paths["gendi_params"], 'rb') as f:
            gendi_old = f.read()

        gendi_diff = xml_diff(gendi_old, gendi_new.encode('utf-8'))

        with open(self.controller.file_paths["postpro_params"], 'rb') as f:
            postpro_old = f.read()

        postpro_diff = xml_diff(postpro_old, postpro_new.encode('utf-8'))

        return {
            "option_name": self.controller.selected_option, 
            "gendi_diff": gendi_diff, 
            "postpro_diff": postpro_diff
        }