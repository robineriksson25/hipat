import logging
from numpy.random import default_rng
from tapih import gendi, scen
from backend.fetcher import Fetcher
import re

_logger = logging.getLogger(__name__)

NORMAL_RE = re.compile(
    r"^N\(\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*,\s*"
    r"([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*\)$"
)

class ScenGenerator:
    def __init__(self, scenario: scen.ScenPPins, active_input_stream: str, inputFile: str, gendi_params: str, postpro_params: str, common_kw: dict):
        self.inputMode = active_input_stream
        self.inputFile = inputFile
        self.gendi_params = gendi_params
        self.postpro_params = postpro_params
        self.testScenario = scenario
        self.kw = common_kw
        self.rng = default_rng(seed = 0)
        self.gen_scenarios()
    
    def walk(self, d: dict | None):
        if d is None:
            return
        for key, value in d.items():
            yield d, key, value

            if isinstance(value, dict):
                yield from self.walk(value)

            elif isinstance(value, list):
                for child in value:
                    if isinstance(child, dict):
                        yield from self.walk(child)

    def replace_normal_distributions(self, params: dict | None):
        for parent, key, value in self.walk(params):
            if not isinstance(value, str):
                continue

            match = NORMAL_RE.fullmatch(value.strip())
            if match:
                mean = float(match.group(1))
                std = float(match.group(2))
                parent[key] = self.rng.normal(mean, std)

    def gen_scenarios(self):
        n = self.kw.get('n', 1) + 1 #first scenario is always messed up, we ignore it later
        
        for i in range(n):
            var = self.testScenario.variants(i)
            gendi_main = self.testScenario.gendi.main[i]

            match self.inputMode:
                case "gendi_command":
                    gendi_cmd = self.testScenario.gendi.command[i]
                    gendi_cmd.xmlBasePath = self.inputFile
                    gendi_main.inTrajPath = gendi_cmd.xmlOutPath
                case "log_txt":
                    gendi_main.inTrajPath = self.inputFile
                case _:
                    _logger.warning("trajectory xpf input not yet available due to ixTaste bug")
                    return

            gendi_main.xmlBasePath = self.gendi_params
            gendi_main.outdir
            gendi_main.id = var.id + "_GenDI_Main"
            gendi_main.outdir = var.outdir
            gendi_main.params.simulation[0].emptyFrameAtT0[0].enabled = "1" #type: ignore
            gendi_main.params.simulation[0].seed[0].value = self.rng.integers(0, 1 << 24) #type: ignore
            
            self.replace_normal_distributions(gendi_main.params)

            var.xmlBasePath = self.postpro_params
            var.inTrajPaths = [gendi_main.xpfOutPath]

            var.ref.type = scen.RefType.INPUT_TRAJ
        
            var.output[0].type = scen.OutFileType.DEFAULT
            var.output[0].channels2import = ['mainNav_nav', 'MERGE_STATUS']

            var.output[1].type = scen.OutFileType.INS_FW
            var.output[1].channels2import = ['mainNav_nav']