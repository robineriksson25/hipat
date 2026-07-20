from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from controllers.main_controller import Controller
import subprocess
import os
import linker.xml_helper as params
from linker.xml_patcher import patch_xml_from_diff
from os import path as op, mkdir
import json
import logging
from shutil import rmtree
from threading import Event

_logger = logging.getLogger(__name__)

class TapihInterface:
    def __init__(self, controller: Controller):
        self.controller = controller
        self.proj_path = self.controller.current_project_path
        self.batch_name = op.basename(self.proj_path.rstrip("/\\"))
        self.log_filepath = op.join(self.proj_path, 'results', 'tapih_results.log')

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

    def delete_project(self):
        rmtree(self.batch_path)
        tree = params.load_config(self.params_xml)
        params.remove_batch(tree, self.batch_name)
        params.save_config(tree, self.params_xml)
        
    def config(self, skips):
        self.gen_params_xml(skips)
        self.gen_scenarios()
        self.gen_TC_py()
    
    def run_detached(self) -> subprocess.Popen:
        results_dir = op.join(self.proj_path, 'results')
        data_dir = self.tapih_path
        env = os.environ.copy()
        env["PYTHONPATH"] = self.controller.hipat_home

        log_fh = open(self.log_filepath, 'w')

        proc = subprocess.Popen(
            ['tapih', 'run', results_dir, data_dir],
            stdout=log_fh,
            stderr=log_fh,
            env=env,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW,
            close_fds=True,
        )
        log_fh.close()
        return proc
    
    def gen_params_xml(self, skips):
        tree = params.load_config(self.params_xml)
        target_scenarios = [f"TS_{scen_name}.py" for scen_name in self.controller.run_scens]

        params.set_batch_scenarios(tree, batch_name=self.batch_name, scenario_list=target_scenarios)
        params.enable_only_batch(tree, target_batch_name=self.batch_name)
        params.configure_batch_skips(tree, batch_name=self.batch_name, skip_params=skips)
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
            _logger.error("Gendi/PostPro XML file paths are not configured.")
            return
        except Exception as e:
            _logger.error(f"Error reading base XMLs: {e}")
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
                scen_gendi = patch_xml_from_diff(opt_kw["gendi_diff"], scen_gendi).encode('utf-8')
                scen_postpro = patch_xml_from_diff(opt_kw["postpro_diff"], scen_postpro).encode('utf-8')
            
            gendi_new_path = op.join(self.proj_path, 'scenarios', f'gendi_params_{scen}.xml')
            params.write_xml(gendi_new_path, scen_gendi)

            postpro_new_path = op.join(self.proj_path, 'scenarios', f'postpro_params_{scen}.xml')
            params.write_xml(postpro_new_path, scen_postpro)

            with open(op.join(self.batch_path, 'Scenarios', f'TS_{scen}.py'), 'w', encoding='utf-8') as f:
                f.write(TS_PY(scen, active_input_stream, inputFile, gendi_new_path, postpro_new_path, scen_kw))

    def gen_TC_py(self):
        for test_case in self.controller.run_tcs:
            with open(op.join(self.proj_path, 'testcases', test_case + '.tc.json'), encoding='utf-8') as f:
                kw = json.load(f)

            with open(op.join(self.batch_path, 'TestCases', f'TC_{test_case}.py'), 'w', encoding='utf-8') as f:
                scen_names = kw['listInputScen']
                f.write(TC_BEGIN(test_case))
                for scen_name in scen_names:
                    scen_kw = kw
                    scen_kw['listInputScen'] = [scen_name]
                    f.write(TC_SCEN_INSTANCE(scen_name, scen_kw))
                f.write(TC_COMPARE(scen_names))




TS_PY = lambda scen, active_input_stream, inputFile, gendi_new_path, postpro_new_path, scen_kw: f"""\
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
"""

TC_BEGIN = lambda tc_name: f"""\
from tapih import tc
from backend.TestCaseGenerator import TestCaseGenerator
class TC_{tc_name}(tc.TcConfig):
    def __init__(self, **kw):
        super().__init__(**kw)
"""
            
TC_SCEN_INSTANCE = lambda scen_name, kw: f"""\
        {scen_name} = TestCaseGenerator(self, 
                        label = {scen_name!r},
                        **{kw}
                        )
"""

TC_COMPARE = lambda scen_names: f"""\
        {scen_names[-1]}.gen_testCase(others = [{', '.join(scen_names[:-1])}])
"""