from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from controllers.main_controller import Controller
from PySide6.QtCore import QProcess, QProcessEnvironment
import linker.params_xml_helper as params
from xmldiff import main as diff
from os import path as op, mkdir, environ
import subprocess
import json
from numpy import random

rng = random.default_rng(seed = 0)

class TapihInterface:
    def __init__(self, controller: Controller):
        self.controller = controller
        self.proj_path = self.controller.current_project_path
        self.batch_name = op.basename(self.proj_path.rstrip("/\\"))

        self.hipat_home = self.controller.hipat_home
        self.tapih_path = op.join(self.hipat_home, 'tapih')
        self.batch_path = op.join(self.tapih_path, 'batchs', self.batch_name)
        self.params_xml = op.join(self.tapih_path, 'params.xml')

    def new_project(self):
        mkdir(self.batch_path)
        mkdir(op.join(self.batch_path, 'Scenarios'))
        mkdir(op.join(self.batch_path, 'TestCases'))
        
        tree = params.load_config(self.params_xml)
        params.add_batch(tree, batch_name=self.batch_name, enabled="yes")
        params.save_config(tree, self.params_xml)

    def config(self, skip):
        self.gen_params_xml(skip)
        self.gen_scenarios()
        self.gen_TC_py()
    
    def run(self, process: QProcess):
        tapih_command = "tapih run {results} {data}".format(results=op.join(self.proj_path, 'results'), data=self.tapih_path)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONPATH", self.controller.hipat_home)
        process.setProcessEnvironment(env)

        program = "cmd.exe"
        args = ["/c", "start", "/wait", "HiPAT Runner", "cmd", "/c", tapih_command]

        process.start(program, args)
    
    def gen_params_xml(self, skip):
        tree = params.load_config(self.params_xml)
        target_scenarios = [f"TS_{scen_name}.py" for scen_name in self.controller.run_scens]

        params.set_batch_scenarios(tree, batch_name=self.batch_name, scenario_list=target_scenarios)
        params.enable_only_batch(tree, target_batch_name=self.batch_name)
        params.configure_batch_skips(tree, batch_name=self.batch_name, skip_params={}, skip_all = skip)
        params.save_config(tree, self.params_xml)

    def gen_scenarios(self):
        with open(op.join(self.proj_path, 'project.json'), encoding='utf-8') as f:
            proj_kw = json.load(f)
        
        active_input_stream = proj_kw['active_input_stream']
        postpro_params = proj_kw['file_paths']['postpro_params']
        gendi_params = proj_kw['file_paths']['gendi_params']
        inputFile = proj_kw['file_paths'][active_input_stream]

        try:
            with open(gendi_params, 'rb') as f:
                base_gendi = f.read()
            with open(postpro_params, 'rb') as f:
                base_postpro = f.read()
        except KeyError:
            print("Error: Gendi/PostPro XML file paths are not configured.")
            return
        except Exception as e:
            print(f"Error reading base XMLs: {e}")
            return

        for scen in self.controller.run_scens:
            with open(op.join(self.proj_path, 'scenarios', scen + '.scen.json'), encoding='utf-8') as f:
                scen_kw = json.load(f)

            scen_gendi = base_gendi
            scen_postpro = base_postpro
            for opt_name, enabled in scen_kw["custom_options"].items():
                if not enabled:
                    continue

                with open(op.join(self.proj_path, 'options', opt_name + '.opt.json'), encoding='utf-8') as f:
                    opt_kw = json.load(f)
                scen_gendi = diff.patch_text(opt_kw["gendi_diff"], scen_gendi)
                scen_postpro = diff.patch_text(opt_kw["postpro_diff"], scen_postpro)
            
            gendi_new_path = op.join(self.proj_path, 'scenarios', f'gendi_params_{scen}.xml')
            with open(gendi_new_path, 'wb') as f:
                f.write(bytes(scen_gendi, encoding='utf-8')) #type: ignore

            postpro_new_path = op.join(self.proj_path, 'scenarios', f'postpro_params_{scen}.xml')
            with open(postpro_new_path, 'wb') as f:
                f.write(bytes(scen_postpro, encoding='utf-8')) #type: ignore

            with open(op.join(self.batch_path, 'Scenarios', f'TS_{scen}.py'), 'w', encoding='utf-8') as f:
                f.write(f"""\
from tapih import scen
from backend.ScenGenerator import ScenGenerator

class TS_{scen}(scen.ScenPPins):
    def __init__(self, **kw):
        super().__init__(**kw)
        ScenGenerator(self, 
        active_input_stream="{active_input_stream}", 
        inputFile=r"{inputFile}", 
        gendi_params=r"{gendi_new_path}",
        postpro_params=r"{postpro_new_path}", 
        common_kw={scen_kw["common_options"]})
""")

    def gen_TC_py(self):
        for test_case in self.controller.run_tcs:
            with open(op.join(self.proj_path, 'testcases', test_case + '.tc.json'), encoding='utf-8') as f:
                kw = json.load(f)

            with open(op.join(self.batch_path, 'TestCases', f'TC_{test_case}.py'), 'w', encoding='utf-8') as f:
                f.write(f"""\
from tapih import tc
from backend.TestCaseGenerator import TestCaseGenerator
class TC_{test_case}(tc.TcConfig):
    def __init__(self, **kw):
        super().__init__(**kw)
        TestCaseGenerator(self, 
                        **{kw}
                        ).gen_testCase()
""")