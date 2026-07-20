from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from controllers.main_controller import Controller
from linker.xml_differ import xml_diff
class ScenarioController:
    def __init__(self):
        # Centralized memory map tracking parameters for EVERY scenario name separately
        # Format: { "Scenario_Name": { "n": 2, "trZupt": False, ... } }
        self.scenario_states = {}

    def get_state(self) -> dict:
        return self.scenario_states

    def set_state(self, states: dict):
        if not states:
            return
        self.scenario_states = states

class AnalysisController:
    def __init__(self):
        # Centralized memory map tracking configuration states for each test case separately
        # Format: { "TestCase_Label": { "direction": "merge", "n_sigma": 5, ... } }
        self.test_case_states = {}

    def get_state(self) -> dict:
        return self.test_case_states

    def set_state(self, states: dict):
        if not states:
            return
        self.test_case_states = states

class OptionController:
    def __init__(self):
        self.option_states = {}

    def get_state(self) -> dict:
        return self.option_states
    
    def set_state(self, states: dict):
        if not states:
            return
        self.option_states = states

class OptionHandler:
    def __init__(self, controller: 'Controller'):
        self.controller = controller

    def option_data(self, gendi_new, postpro_new):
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