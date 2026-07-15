from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from controllers.main_controller import Controller
import xml.etree.ElementTree as ET
from xmldiff import main as diff, formatting
import re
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
    
    @staticmethod
    def _strip_xml_decl(xml_str: str) -> str:
        """Removes the XML declaration to prevent lxml ValueError during diffing."""
        return re.sub(r'<\?xml[^>]*\?>', '', xml_str).strip()
        
    def option_data(self, gendi_new, postpro_new):
        formatter = formatting.DiffFormatter()
        # Read with the same encoding as your xml_editor.py
        with open(self.controller.file_paths["gendi_params"], 'r') as f:
            gendi_old = f.read()
        
        # Diff the cleaned strings
        gendi_diff = str(diff.diff_texts(self._strip_xml_decl(gendi_old), self._strip_xml_decl(gendi_new), formatter=formatter)) #type: ignore

        with open(self.controller.file_paths["postpro_params"], 'r') as f:
            postpro_old = f.read()
            
        postpro_diff = str(diff.diff_texts(self._strip_xml_decl(postpro_old), self._strip_xml_decl(postpro_new), formatter=formatter)) #type: ignore

        return {
            "option_name": self.controller.selected_option, 
            "gendi_diff": gendi_diff, 
            "postpro_diff": postpro_diff
        }