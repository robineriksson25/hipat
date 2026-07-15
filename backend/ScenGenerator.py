from tapih import gendi, scen
from linker.tapih_interface import rng
from sys import stderr
from backend.fetcher import Fetcher


defaultVals = {'n': 2,
               'trZupt': False,
                'gnssCuts': False,
                'gpsCorrNoise': True,
                'gpsWhiteNoise': False,
                'gyroError': True,
                'accError': True,}

class ScenGenerator:
    def __init__(self, scenario: scen.ScenPPins, active_input_stream: str, inputFile: str, gendi_params: str, postpro_params: str, **kw):
        self.inputMode = active_input_stream
        self.inputFile = inputFile
        self.gendi_params = gendi_params
        self.postpro_params = postpro_params
        self.testScenario = scenario
        self.fetch = Fetcher(defaultVals, **kw).fetch
        self.gen_scenarios()
    
    @staticmethod
    def draw_var(var, sd):
        var.xv1 = rng.normal(loc=0, scale=sd)
        var.xv2 = rng.normal(loc=0, scale=sd)
        var.xv3 = rng.normal(loc=0, scale=sd)

    def gen_scenarios(self):
        n = self.fetch('n')
        
        for i in range(n):
            var = self.testScenario.variants(i)
            gendi_main = self.testScenario.gendi.main[i]
            gyroError = gendi_main.params.sensors[0].ins[0].imu[0].gyrometers[0].simulatedError[0] #type: ignore
            accError = gendi_main.params.sensors[0].ins[0].imu[0].accelerometers[0].simulatedError[0] #type: ignore

            match self.inputMode:
                case "gendi_command":
                    gendi_cmd = self.testScenario.gendi.command[i]
                    gendi_cmd.xmlBasePath = self.inputFile
                    gendi_main.inTrajPath = gendi_cmd.xmlOutPath
                case "log_txt":
                    gendi_main.inTrajPath = self.inputFile
                case _:
                    print("trajectory xpf input not yet available due to ixTaste bug")
                    return
                # case "trajectory_xpf":
                #     gendi_cln = self.testScenario.gendi.cloning[i]
                #     ...

            gendi_main.xmlBasePath = self.gendi_params

            gendi_main.id = var.id + "_GenDI_Main"
            gendi_main.outdir = var.outdir
            gendi_main.params.simulation[0].emptyFrameAtT0[0].enabled = "1" #type: ignore
            gendi_main.params.simulation[0].seed[0].value = rng.integers(0, 1 << 24) #type: ignore
            
            if self.fetch('gyroError'):
                ScenGenerator.draw_var(gyroError.bias[0].constantError[0], sd = 0.06)
                ScenGenerator.draw_var(gyroError.scaleFactor[0].constantError[0], sd = 0.02e-2)
                # ScenGenerator.draw_var(gyroError.whiteNoiseSd[0], sd = 0.015)

            if self.fetch('accError'):
                ScenGenerator.draw_var(accError.bias[0].constantError[0], sd = 0.02)
                ScenGenerator.draw_var(accError.scaleFactor[0].constantError[0], sd = 0.04e-2)
                # ScenGenerator.draw_var(accError.whiteNoiseSd[0], sd = 0.002)
            
            if self.fetch('gnssCuts'):
                gps = self.testScenario.ppins.gps[0] #type: ignore
                length = len(gps.operatingMode)
                for j, t in enumerate((1447, 2212, 2740, 3180, 3720, 4190, 5324, 6180)):
                    gps.operatingMode[length + j].mode = 'off' 
                    gps.operatingMode[length + j].xfrom = t
                    gps.operatingMode[length + j].to = t + 5 * 60

            if not self.fetch('gpsCorrNoise'):
                err_gps = self.testScenario.ppins.errorModel[0].gps[0] #type: ignore
                err_gps.horizontalCorrelatedBias[0].activated = "false"
                err_gps.verticalCorrelatedBias[0].activated = "false"
            
            if self.fetch('gpsWhiteNoise'):
                gps_noise = gendi_main.params.sensors[0].gnss[0].simulatedError[0].whiteNoiseSd[0] #type:ignore
                gps_noise.horizontal = 10e-2
                gps_noise.vertical = 10e-2
                
            var.xmlBasePath = self.postpro_params
            var.inTrajPaths = [gendi_main.xpfOutPath]

            var.ref.type = scen.RefType.INPUT_TRAJ
            # var.ref.channelNavRef = 'INS_NAV' # optional by default='INS_NAV'
        
            var.output[0].type = scen.OutFileType.DEFAULT
            var.output[0].channels2import = ['mainNav_nav', 'MERGE_STATUS']

            var.output[1].type = scen.OutFileType.INS_FW
            var.output[1].channels2import = ['mainNav_nav']

            var.output[2].type = scen.OutFileType.INS_BW
            var.output[2].channels2import = ['mainNav_nav']