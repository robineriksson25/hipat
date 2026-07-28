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

_logger = logging.getLogger(__name__)

class TapihInterface:
    """Bridges HiPAT project configuration to tapih batch execution."""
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
        """Create the batch directory structure and register in params.xml."""
        mkdir(self.batch_path)
        mkdir(op.join(self.batch_path, 'Scenarios'))
        mkdir(op.join(self.batch_path, 'TestCases'))
        
        tree = params.load_config(self.params_xml)
        params.add_batch(tree, batch_name=self.batch_name, enabled="yes")
        params.save_config(tree, self.params_xml)

    def delete_project(self):
        """Remove the batch directory and unregister from params.xml."""
        rmtree(self.batch_path)
        tree = params.load_config(self.params_xml)
        params.remove_batch(tree, self.batch_name)
        params.save_config(tree, self.params_xml)
        
    def config(self, skips):
        """Generate all tapih configuration files (params, scenarios, test cases)."""
        self.gen_params_xml(skips)
        self.gen_scenarios()
        self.gen_TC_py()
    
    def run_detached(self) -> subprocess.Popen:
        """Launch tapih as a detached background process and return the Popen handle."""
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

    def run_interactive(self) -> subprocess.Popen:
        """Launch tapih with stdout/stderr going to the terminal (for CLI use)."""
        results_dir = op.join(self.proj_path, 'results')
        data_dir = self.tapih_path
        env = os.environ.copy()
        env["PYTHONPATH"] = self.controller.hipat_home

        proc = subprocess.Popen(
            ['tapih', 'run', results_dir, data_dir],
            stdout=None,
            stderr=None,
            env=env,
        )
        return proc

    def gen_params_xml(self, skips):
        """Update params.xml with current batch scenarios and skip settings."""
        tree = params.load_config(self.params_xml)
        target_scenarios = [f"TS_{scen_name}.py" for scen_name in self.controller.run_scens]

        params.set_batch_scenarios(tree, batch_name=self.batch_name, scenario_list=target_scenarios)
        params.enable_only_batch(tree, target_batch_name=self.batch_name)
        params.configure_batch_skips(tree, batch_name=self.batch_name, skip_params=skips)
        params.save_config(tree, self.params_xml)

    def gen_scenarios(self):
        """Generate scenario .py files from project config, applying option patches."""
        with open(op.join(self.proj_path, 'project.json'), encoding='utf-8') as f:
            proj_kw = json.load(f)
        
        active_input_stream = proj_kw['active_input_stream']
        postpro_params = proj_kw['file_paths']['postpro_params']
        gendi_params = proj_kw['file_paths']['gendi_params']
        cloning_template = proj_kw['file_paths'].get('cloning_template', '')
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

        import glob
        for old_scen in glob.glob(op.join(self.batch_path, 'Scenarios', 'TS_*.py')):
            os.remove(old_scen)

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
                f.write(TS_PY(scen, active_input_stream, inputFile, gendi_new_path, postpro_new_path, scen_kw, cloning_template))

    def gen_TC_py(self):
        """Generate test case .py files from project test case JSON configurations."""
        import glob
        for old_tc in glob.glob(op.join(self.batch_path, 'TestCases', 'TC_*.py')):
            os.remove(old_tc)

        for test_case in self.controller.run_tcs:
            with open(op.join(self.proj_path, 'testcases', test_case + '.tc.json'), encoding='utf-8') as f:
                kw = json.load(f)

            tc_type = kw.get("type", "standard")
            special = (test_case == "compare_hz")
            with open(op.join(self.batch_path, 'TestCases', f'TC_{test_case}.py'), 'w', encoding='utf-8') as f:
                if tc_type == "mc_chi2":
                    f.write(TC_MC_CHI2(test_case, kw))
                elif tc_type == "compare":
                    compare_tcs = kw["compare_tcs"]
                    shared_kw = {k: v for k, v in kw.items() if k not in ("type", "compare_tcs")}
                    f.write(TC_BEGIN(test_case))
                    all_var_names = []
                    for ref_tc_name in compare_tcs:
                        with open(op.join(self.proj_path, 'testcases', ref_tc_name + '.tc.json'), encoding='utf-8') as ref_f:
                            ref_kw = json.load(ref_f)
                        ref_scens = ref_kw.get('listInputScen', [])
                        merged = {**ref_kw, **shared_kw}
                        merged.pop('type', None)
                        for scen_name in ref_scens:
                            gen_kw = dict(merged)
                            gen_kw['listInputScen'] = [scen_name]
                            var_name = f"{ref_tc_name}_{scen_name}"
                            label = f"{ref_tc_name} {scen_name}" if len(ref_scens) > 1 else ref_tc_name
                            all_var_names.append(var_name)
                            f.write(TC_COMPARE_INSTANCE(var_name, label, gen_kw))
                    f.write(TC_COMPARE(all_var_names))
                else:
                    scen_names = kw['listInputScen']
                    f.write(TC_BEGIN(test_case))
                    for scen_name in scen_names:
                        scen_kw = kw
                        scen_kw['listInputScen'] = [scen_name]
                        f.write(TC_SCEN_INSTANCE(scen_name, scen_kw))
                    body = TC_SPECIAL if special else TC_COMPARE
                    f.write(body(scen_names))




TS_PY = lambda scen, active_input_stream, inputFile, gendi_new_path, postpro_new_path, scen_kw, cloning_template: f"""\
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
        cloning_template=r"{cloning_template}",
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

TC_COMPARE_INSTANCE = lambda var_name, label, kw: f"""\
        {var_name} = TestCaseGenerator(self, 
                        label = {label!r},
                        **{kw}
                        )
"""

TC_COMPARE = lambda scen_names: f"""\
        {scen_names[-1]}.gen_testCase(others = [{', '.join(scen_names[:-1])}])
"""

TC_MC_CHI2 = lambda tc_name, kw: f"""\
from backend.TMPLT_TC_MC_CHI2 import TMPLT_TC_MC_CHI2
class TC_{tc_name}(TMPLT_TC_MC_CHI2):
    DESCRIPTION = {kw.get('description', tc_name)!r}
    SCENARIOS = {['TS_' + s for s in kw.get('listInputScen', [])]!r}
    VARIABLES = {kw.get('vars', [])!r}
    BEGIN_TIME = {kw.get('begin_time', None)!r}
    END_TIME = {kw.get('end_time', None)!r}
    NB_TIRAGES_OPTI = {kw.get('nb_tirages_opti', 500)!r}
    NB_TIRAGES_MIN = {kw.get('nb_tirages_min', 50)!r}
"""

TC_SPECIAL = lambda scen_names: f"""\
        {scen_names[-1]}.gen_testCase(others = [{', '.join(scen_names[:-1])}], special = True)
"""