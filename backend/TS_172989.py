# -*- coding: utf-8 -*-
"""
"""

# #################### IMPORTS #####################################


from tapih import scen
from tapih.sda.wgs84 import g as geod
import numpy as np
import scipy

# #################### GLOBALS #####################################

class Config:

    """
    Configuration parameters.

    """

    def __init__(self):
        self.ins = dict()
        self.ins["accelerometer"] = 'custom'
        self.ins["equipment.ppins"] = 'phins-compact-c3'
        self.ins["equipment.gendi"] = 'phins-c3'
        self.ins["gyro"] = 'custom'

        # -- Error models ------------------------------------------------
        # ################################################################

        self.ErrorModels = dict()

        # -- Gyrometer
        self.ErrorModels["gyro.whiteNoise.sd"] = 15e-3  # deg/sqrt(h)
        self.ErrorModels["gyro.constantBias.sd"] = 0.06  # deg/h
        self.ErrorModels["gyro.randomWalkBias.sd"] = 0.005  # deg/h/sqrt(h)
        self.ErrorModels["gyro.constantScaleFactor.sd"] = 200e-6
        self.ErrorModels["gyro.scaleFactorRandomWalk.sd"] = 40e-6 / 60

        # -- Accelerometer
        self.ErrorModels["acc.whiteNoise.sd"] = 200e-5  # m/s2/sqrt(Hz)
        self.ErrorModels["acc.constantBias.sd"] = 2000e-5  # m/s2
        self.ErrorModels["acc.randomWalkBias.sd"] = 100e-5 / 60  # m/s2/sqrt(s)
        self.ErrorModels["acc.constantScaleFactor.sd"] = 400e-6
        self.ErrorModels["acc.warmUpAmplitude"] = 250e-5  # m/s2
        self.ErrorModels["acc.warmUpTime"] = 300  # seconds

        # -- Depth
        self.ErrorModels["depth.whiteNoise.sd"] = 1

        # -- EM Log
        self.ErrorModels["emlog.whiteNoise.sd"] = 0.5

        # -- GNSS
        self.ErrorModels["gnss.whiteNoise.sd"] = 3
        self.ErrorModels["gnss.timeCorrelatedBias.time"] = 1000

        # -- GenDI navigation parameters ---------------------------------
        # ################################################################

        self.GenDiNav = dict()
        # -- IMU
        self.GenDiNav["imu.freq"] = 100  # Hz

        # -- Initial conditions

        self.GenDiNav["init_cond.roll.sd"] = 10
        self.GenDiNav["init_cond.pitch.sd"] = 10
        self.GenDiNav["init_cond.altitude.sd"] = 1000  # meters
        self.GenDiNav["init_cond.current.sd"] = 0.5  # m/s
        self.GenDiNav["init_cond.latitude_range"] = (-80, 80)

        # -- PostproIns navigation parameters ----------------------------
        # ################################################################

        self.PPinsNav = dict()

        # -- Initial conditions
        self.PPinsNav["init_cond.position.sd"] = 10  # meters
        self.PPinsNav["init_cond.altitudeReference"] = "ellipsoid"


# #################### TESTCASE CLASS #############################

class TS_172989(scen.ScenConfig):
    """
    Base test case class.
    """

    TRAJ_DURATION = 60 * 60
    NB_RANDOM_DRAWS = 500
    SEED = 1000
    SENSOR_NAME = None

    def __init__(self, **kw):
        super().__init__(**kw)

        # default BitGenerator (PCG64)
        self.RNG = np.random.default_rng(seed=self.SEED)
        self.xconfig = Config()

        self.gendi.command[0].params.definitionFrame[0].frame = "geo"
        self.gendi.command[0].params.steps[0].step[0].duration = self.TRAJ_DURATION

        for idx in range(self.NB_RANDOM_DRAWS):
            self.gendi_config(idx)
            self.ppins_config(idx)

    def set_gendi_simu_errors_params_(self, params):

        # -- gyro ----------------------------------------------------------------------

        gyro_simuErr = params.sensors[0].ins[0].imu[0].gyrometers[0].simulatedError[0]
        gyro_simuErr.enabled = 1

        sd = self.xconfig.ErrorModels["gyro.whiteNoise.sd"]
        gyro_simuErr.whiteNoiseSd[0].xv1 = sd
        gyro_simuErr.whiteNoiseSd[0].xv2 = sd
        gyro_simuErr.whiteNoiseSd[0].xv3 = sd

        sd = self.xconfig.ErrorModels["gyro.constantBias.sd"]
        gyro_simuErr.bias[0].constantError[0].xv1 = self.RNG.normal(scale=sd)
        gyro_simuErr.bias[0].constantError[0].xv2 = self.RNG.normal(scale=sd)
        gyro_simuErr.bias[0].constantError[0].xv3 = self.RNG.normal(scale=sd)

        sd = self.xconfig.ErrorModels["gyro.randomWalkBias.sd"]
        gyro_simuErr.bias[0].randomWalkSd[0].xv1 = sd
        gyro_simuErr.bias[0].randomWalkSd[0].xv2 = sd
        gyro_simuErr.bias[0].randomWalkSd[0].xv3 = sd

        sd = self.xconfig.ErrorModels["gyro.constantScaleFactor.sd"]
        gyro_simuErr.scaleFactor[0].constantError[0].xv1 = self.RNG.normal(scale=sd)
        gyro_simuErr.scaleFactor[0].constantError[0].xv2 = self.RNG.normal(scale=sd)
        gyro_simuErr.scaleFactor[0].constantError[0].xv3 = self.RNG.normal(scale=sd)

        sd = self.xconfig.ErrorModels["gyro.scaleFactorRandomWalk.sd"]
        gyro_simuErr.scaleFactor[0].randomWalkSd[0].xv1 = sd
        gyro_simuErr.scaleFactor[0].randomWalkSd[0].xv2 = sd
        gyro_simuErr.scaleFactor[0].randomWalkSd[0].xv3 = sd

        # -- acc -----------------------------------------------------------------------

        acc_simuErr = params.sensors[0].ins[0].imu[0].accelerometers[0].simulatedError[0]
        acc_simuErr.enabled = 1

        sd = self.xconfig.ErrorModels["acc.whiteNoise.sd"]
        acc_simuErr.whiteNoiseSd[0].xv1 = sd
        acc_simuErr.whiteNoiseSd[0].xv2 = sd
        acc_simuErr.whiteNoiseSd[0].xv3 = sd

        sd = self.xconfig.ErrorModels["acc.constantBias.sd"]
        acc_simuErr.bias[0].constantError[0].xv1 = self.RNG.normal(scale=sd)
        acc_simuErr.bias[0].constantError[0].xv2 = self.RNG.normal(scale=sd)
        acc_simuErr.bias[0].constantError[0].xv3 = self.RNG.normal(scale=sd)

        sd = self.xconfig.ErrorModels["acc.randomWalkBias.sd"]
        acc_simuErr.bias[0].randomWalkSd[0].xv1 = sd
        acc_simuErr.bias[0].randomWalkSd[0].xv2 = sd
        acc_simuErr.bias[0].randomWalkSd[0].xv3 = sd

        sd = self.xconfig.ErrorModels["acc.constantScaleFactor.sd"]
        acc_simuErr.scaleFactor[0].constantError[0].xv1 = self.RNG.normal(scale=sd)
        acc_simuErr.scaleFactor[0].constantError[0].xv2 = self.RNG.normal(scale=sd)
        acc_simuErr.scaleFactor[0].constantError[0].xv3 = self.RNG.normal(scale=sd)

        acc_simuErr.bias[0].warmUpAmplitude[0].xv1 = self.xconfig.ErrorModels["acc.warmUpAmplitude"]
        acc_simuErr.bias[0].warmUpAmplitude[0].xv2 = self.xconfig.ErrorModels["acc.warmUpAmplitude"]
        acc_simuErr.bias[0].warmUpAmplitude[0].xv3 = self.xconfig.ErrorModels["acc.warmUpAmplitude"]
        acc_simuErr.bias[0].warmUpTime[0].xv1 = self.xconfig.ErrorModels["acc.warmUpTime"]
        acc_simuErr.bias[0].warmUpTime[0].xv2 = self.xconfig.ErrorModels["acc.warmUpTime"]
        acc_simuErr.bias[0].warmUpTime[0].xv3 = self.xconfig.ErrorModels["acc.warmUpTime"]

    def set_gendi_sensors_params_(self, params):

        # -- emlog ---------------------------------------------------------------------

        params.sensors[0].enabled = 1
        params.sensors[0].ins[0].enabled = 1
        params.sensors[0].ins[0].equipment = self.xconfig.ins["equipment.gendi"]
        params.sensors[0].ins[0].location = "vehicle"
        params.sensors[0].ins[0].leverArm[0].xv1 = 0
        params.sensors[0].ins[0].leverArm[0].xv2 = 0
        params.sensors[0].ins[0].leverArm[0].xv3 = 0
        params.sensors[0].ins[0].misalignment[0].heading = 0
        params.sensors[0].ins[0].misalignment[0].roll = 0
        params.sensors[0].ins[0].misalignment[0].pitch = 0
        params.sensors[0].ins[0].imu[0].computeGyrAcc = 0
        params.sensors[0].ins[0].imu[0].time[0].frequency = 100
        params.sensors[0].ins[0].imu[0].time[0].frequency = self.xconfig.GenDiNav["imu.freq"]


        # -- emlog ---------------------------------------------------------------------

        if self.SENSOR_NAME == 'EMLOG':

            params.sensors[0].emlog[0].enabled = 1
            params.sensors[0].emlog[0].operatingMode = "on"
            params.sensors[0].emlog[0].latency = 0.05
            params.sensors[0].emlog[0].name = "emlog_1"
            params.sensors[0].emlog[0].time[0].frequency = 1
            params.sensors[0].emlog[0].time[0].offset = 0

            emlog_simuErr = params.sensors[0].emlog[0].simulatedError[0]
            emlog_simuErr.enabled = 1
            emlog_simuErr.whiteNoiseSd[0].value = self.xconfig.ErrorModels["emlog.whiteNoise.sd"]


        # -- gnss ----------------------------------------------------------------------

        if self.SENSOR_NAME == 'GNSS':

            params.sensors[0].gnss[0].enabled = 1
            params.sensors[0].gnss[0].operatingMode[0].mode = "on"
            params.sensors[0].gnss[0].latency = 0.05
            params.sensors[0].gnss[0].quality[0].value = 1
            params.sensors[0].gnss[0].name = "gnss_1"
            params.sensors[0].gnss[0].time[0].frequency = 1
            params.sensors[0].gnss[0].time[0].offset = 0

            gnss_simuErr = params.sensors[0].gnss[0].simulatedError[0]
            gnss_simuErr.enabled = 1

            sd = self.xconfig.ErrorModels["gnss.whiteNoise.sd"]
            gnss_simuErr.whiteNoiseSd[0].horizontal = sd
            gnss_simuErr.whiteNoiseSd[0].vertical = sd
            gnss_simuErr.horizontalBias[0].timeCorrelatedSd[0].value = sd
            gnss_simuErr.altitudeBias[0].timeCorrelatedSd[0].value = sd

            timex = self.xconfig.ErrorModels["gnss.timeCorrelatedBias.time"]
            gnss_simuErr.horizontalBias[0].timeCorrelatedTime[0].value = timex
            gnss_simuErr.altitudeBias[0].timeCorrelatedTime[0].value = timex


        # -- depth ---------------------------------------------------------------------

        params.sensors[0].depth[0].enabled = 1
        params.sensors[0].depth[0].operatingMode = "on"
        params.sensors[0].depth[0].latency = 0
        params.sensors[0].depth[0].name = "depth_1"
        params.sensors[0].depth[0].time[0].frequency = 1
        params.sensors[0].depth[0].time[0].offset = 0
        depth_simuErr = params.sensors[0].depth[0].simulatedError[0]
        depth_simuErr.enabled = 1
        depth_simuErr.whiteNoiseSd[0].value = self.xconfig.ErrorModels["depth.whiteNoise.sd"]


        # -- utc
        params.sensors[0].utc[0].enabled = 1
        params.sensors[0].utc[0].time[0].frequency = 1
        params.sensors[0].utc[0].time[0].offset = 0

    def set_gendi_initcond_params_(self, params):

        # ## Initial conditions
        # #####################


        init_cond = params.trajectory[0].initialConditions[0]

        init_cond.date[0].year = 2023
        init_cond.date[0].month = 12
        init_cond.date[0].day = 21
        init_cond.date[0].hour = 15
        init_cond.date[0].minute = 46
        init_cond.date[0].second = 44

        # latitude is randomly calculate following beta distribution
        lat_min, lat_max = self.xconfig.GenDiNav["init_cond.latitude_range"]
        init_lat = scipy.stats.beta.rvs(a=1.1, b=1.1, random_state=self.RNG) * (lat_max - lat_min) + lat_min

        init_cond.position[0].latitude = init_lat
        init_cond.position[0].longitude = self.RNG.uniform(-180, 180)
        init_cond.position[0].altitude = self.RNG.normal(scale=self.xconfig.GenDiNav["init_cond.altitude.sd"])
        init_cond.vehicleMisalignment[0].heading = self.RNG.uniform(0, 360)
        init_cond.vehicleMisalignment[0].roll = self.RNG.normal(scale=self.xconfig.GenDiNav["init_cond.roll.sd"])
        init_cond.vehicleMisalignment[0].pitch = self.RNG.normal(scale=self.xconfig.GenDiNav["init_cond.pitch.sd"])

        init_cond.linearVelocity[0].north = self.RNG.normal(scale=self.xconfig.GenDiNav["init_cond.current.sd"])
        init_cond.linearVelocity[0].east = self.RNG.normal(scale=self.xconfig.GenDiNav["init_cond.current.sd"])
        init_cond.linearVelocity[0].up = 0

        params.trajectory[0].environment[0].enabled = "1"
        params.trajectory[0].environment[0].current[0].enabled = "1"
        params.trajectory[0].environment[0].current[0].mode = "constantModel"
        params.trajectory[0].environment[0].current[0].constantModel[0].north = init_cond.linearVelocity[0].north
        params.trajectory[0].environment[0].current[0].constantModel[0].east = init_cond.linearVelocity[0].east

    def set_gendi_io_params_(self, params):

        # disabled not used output files
        params.output[0].txtFile[0].enabled = 0
        params.output[0].txtFile[0].GYRACC = 0
        params.output[0].xmlFile[0].enabled = 0
        params.output[0].logFile[0].enabled = 0

    def gendi_config(self, idx):
        # generate GenDI main output inside the corresponding variant dir
        self.gendi.main[idx].id = self.variants(idx).id + "_GenDI_Main"
        self.gendi.main[idx].outdir = self.variants(idx).outdir

        self.gendi.main[idx].inTrajPath = self.gendi.command[0].xmlOutPath

        params = self.gendi.main[idx].params

        # ## Simulation
        # #############

        params.simulation[0].time[0].computationalFrequency = 100
        start, step = 10, 1000
        stop = start + (self.NB_RANDOM_DRAWS * step)
        seed_array = np.arange(start, stop, step)
        params.simulation[0].seed[0].value = seed_array[idx]

        self.set_gendi_initcond_params_(params)
        self.set_gendi_sensors_params_(params)
        self.set_gendi_simu_errors_params_(params)
        self.set_gendi_io_params_(params)

    def ppins_config(self, idx):

        # input trajs and base parameter
        self.variants(idx).inTrajPaths = [self.gendi.main[idx].xpfOutPath]

        # reference trajectory
        self.variants(idx).ref.type = scen.RefType.PERFECT_TRAJ

        # output data
        self.variants(idx).output[0].type = scen.OutFileType.DEFAULT
        self.variants(idx).output[0].channels2import = {'mainNav_nav'}

        gendi_params = self.gendi.main[idx].params
        ppins = self.variants(idx).ppins

        init_lat = gendi_params.trajectory[0].initialConditions[0].position[0].latitude
        init_lon = gendi_params.trajectory[0].initialConditions[0].position[0].longitude
        init_alt = gendi_params.trajectory[0].initialConditions[0].position[0].altitude

        self.set_ppins_ins_params_(ppins)
        self.set_ppins_insproc_params_(ppins, init_lat, init_lon, init_alt)
        self.set_ppins_err_models_params(ppins)
        self.set_ppins_sensors_params_(ppins)
        self.set_ppins_advanced_params_(ppins)
        self.set_ppins_io_params_(ppins)

    def set_ppins_err_models_params(self, ppins):

        ppins.errorModel[0].enabled = 'true'

        ppins.ins[0].gyroErrorModel = 'mdlErrGyro'
        ppins.ins[0].accErrorModel = 'mdlErrAcc'
        # -- Gyrometer error model

        gyro_errModel = ppins.errorModel[0].gyrometers[0]
        gyro_errModel.id = ppins.ins[0].gyroErrorModel

        gyro_errModel.whiteNoise[0].sd = self.xconfig.ErrorModels["gyro.whiteNoise.sd"]
        gyro_errModel.constantBias[0].activated = "true"
        gyro_errModel.constantBias[0].sd = self.xconfig.ErrorModels["gyro.constantBias.sd"]
        gyro_errModel.biasRandomWalk[0].sd = self.xconfig.ErrorModels["gyro.randomWalkBias.sd"]
        gyro_errModel.constantScaleFactor[0].activated = "true"
        gyro_errModel.constantScaleFactor[0].sd = self.xconfig.ErrorModels["gyro.constantScaleFactor.sd"]
        gyro_errModel.scaleFactorRandomWalk[0].sd = self.xconfig.ErrorModels["gyro.scaleFactorRandomWalk.sd"]

        # -- Accelerometer error model

        acc_errModel = ppins.errorModel[0].accelerometers[0]
        acc_errModel.id = ppins.ins[0].accErrorModel

        acc_errModel.whiteNoise[0].sd = self.xconfig.ErrorModels["acc.whiteNoise.sd"]
        acc_errModel.constantBias[0].activated = "true"
        acc_errModel.constantBias[0].sd = self.xconfig.ErrorModels["acc.constantBias.sd"]
        acc_errModel.biasRandomWalk[0].sd = self.xconfig.ErrorModels["acc.randomWalkBias.sd"]
        acc_errModel.constantScaleFactor[0].activated = "true"
        acc_errModel.constantScaleFactor[0].sd = self.xconfig.ErrorModels["acc.constantScaleFactor.sd"]
        acc_errModel.warmUpBias[0].activated = "true"
        acc_errModel.warmUpBias[0].sd = self.xconfig.ErrorModels["acc.warmUpAmplitude"]
        acc_errModel.warmUpBias[0].time = self.xconfig.ErrorModels["acc.warmUpTime"]

    def set_ppins_ins_params_(self, ppins):

        # -- ins

        ppins.ins[0].equipment = self.xconfig.ins["equipment.ppins"]
        ppins.ins[0].accelerometer = self.xconfig.ins["accelerometer"]
        ppins.ins[0].gyro = self.xconfig.ins["gyro"]
        ppins.ins[0].roughMisalignment[0].txt = 0

        ppins.ins[0].fineMisalignment[0].heading = 0
        ppins.ins[0].fineMisalignment[0].roll = 0
        ppins.ins[0].fineMisalignment[0].pitch = 0
        ppins.ins[0].dataSource[0].path = "file01.IMU"

    def set_ppins_insproc_params_(self, ppins, init_lat, init_lon, init_alt):

        ppins.insProcessing[0].algorithm = "basic"
        ppins.insProcessing[0].initialDirection = "forward"
        ppins.insProcessing[0].navigationMode[0].mode = "none"
        ppins.insProcessing[0].altitudeMode[0].mode = "depth"

        # -- insProcessing.initalConditions

        init_cond = ppins.insProcessing[0].initialConditions[0]

        pos_sd = self.xconfig.PPinsNav["init_cond.position.sd"]

        x_dist, y_dist = self.RNG.normal(scale=pos_sd), self.RNG.normal(scale=pos_sd)

        _, endlat, _ = geod.fwd(init_lon, init_lat, az=0, dist=y_dist)
        endlon, _, _ = geod.fwd(init_lon, init_lat, az=90, dist=x_dist)

        # x, y = tapih.sda.wgs84.lonlat2xy(init_lon, init_lat)
        # x_randn, y_randn = self.RNG.normal(loc=x, scale=pos_sd), self.RNG.normal(loc=y, scale=pos_sd)
        # longitude, latitude = tapih.sda.wgs84.xy2lonlat(x_randn, y_randn)
        altitude = self.RNG.normal(loc=init_alt, scale=pos_sd)

        init_cond.position[0].altitudeReference = self.xconfig.PPinsNav["init_cond.altitudeReference"]
        init_cond.position[0].mode = "user-defined"
        init_cond.position[0].horizontalAccuracy = pos_sd
        init_cond.position[0].verticalAccuracy = pos_sd
        init_cond.position[0].latitude[0].txt = endlat
        init_cond.position[0].longitude[0].txt = endlon
        init_cond.position[0].altitude[0].txt = altitude

    def set_ppins_sensors_params_(self, ppins):

        ppins.depthSensor[0].enabled = "yes"
        ppins.depthSensor[0].label = "depth_1"
        ppins.depthSensor[0].altitudeReference = self.xconfig.PPinsNav["init_cond.altitudeReference"]
        ppins.depthSensor[0].leverArm[0].xv1 = 0
        ppins.depthSensor[0].leverArm[0].xv2 = 0
        ppins.depthSensor[0].leverArm[0].xv3 = 0
        ppins.depthSensor[0].userSd[0].value = self.xconfig.ErrorModels["depth.whiteNoise.sd"]
        ppins.depthSensor[0].userSd[0].axis = "all"
        ppins.depthSensor[0].userSd[0].mode = "fixed"


        # -- gps
        if self.SENSOR_NAME == "GNSS":

            ppins.gps[0].enabled = "yes"
            ppins.gps[0].label = "gps_1"
            ppins.gps[0].leverArm[0].xv1 = 0
            ppins.gps[0].leverArm[0].xv2 = 0
            ppins.gps[0].leverArm[0].xv3 = 0
            ppins.gps[0].operatingMode[0].axis = "all"
            ppins.gps[0].operatingMode[0].mode = "on"
            ppins.gps[0].userSd[0].value = self.xconfig.ErrorModels["gnss.whiteNoise.sd"]
            ppins.gps[0].userSd[0].axis = "all"
            ppins.gps[0].userSd[0].mode = "fixed"

        # -- emLog
        if self.SENSOR_NAME == "EMLOG":

            ppins.emLog[0].enabled = "yes"
            ppins.emLog[0].label = "emlog_1"
            ppins.emLog[0].leverArm[0].xv1 = 0
            ppins.emLog[0].leverArm[0].xv2 = 0
            ppins.emLog[0].leverArm[0].xv3 = 0
            ppins.emLog[0].misalignment[0].heading = 0
            ppins.emLog[0].misalignment[0].roll = 0
            ppins.emLog[0].misalignment[0].pitch = 0
            ppins.emLog[0].scaleFactor[0].txt = 0.0
            ppins.emLog[0].operatingMode[0].axis = "all"
            ppins.emLog[0].operatingMode[0].mode = "on"
            ppins.emLog[0].userSd[0].value = self.xconfig.ErrorModels["emlog.whiteNoise.sd"]
            ppins.emLog[0].userSd[0].axis = "all"
            ppins.emLog[0].userSd[0].mode = "fixed"

    def set_ppins_advanced_params_(self,ppins):

        # -- advancedParameters

        ppins.advancedParameters[0].parameter[0].name = "blockHeadingSdAtStartup"
        ppins.advancedParameters[0].parameter[0].value = 0
        ppins.advancedParameters[0].parameter[1].name = "ParamKalman.emLog3.UseSpeed1DFiltered"
        ppins.advancedParameters[0].parameter[1].value = 0
        ppins.advancedParameters[0].parameter[2].name = "ActivateKalmanState.emLog3.Speed1DFiltered"
        ppins.advancedParameters[0].parameter[2].value = 0

        # -- ixnAdvancedParameters

        # Remove depth min std. dev. depending on altitude to ensure
        # to use the specified depteh std. dev.
        ppins.ixnAdvancedParameters[0].parameter[0].name = "sIXN.sESPP.vsAltSdMin(10).vdSdMin(1)"
        ppins.ixnAdvancedParameters[0].parameter[0].value = 0.001
        ppins.ixnAdvancedParameters[0].parameter[1].name = "sIXN.sESPP.vsAltSdMin(10).vdSdMin(2)"
        ppins.ixnAdvancedParameters[0].parameter[1].value = 0.001
        ppins.ixnAdvancedParameters[0].parameter[2].name = "sIXN.sESPP.vsAltSdMin(10).vdSdMin(3)"
        ppins.ixnAdvancedParameters[0].parameter[2].value = 0.001

    def set_ppins_io_params_(self, ppins):

        # -- inputFile
        ppins.inputFile[0].channelOffset[0].name = "IMU"
        ppins.inputFile[0].channelOffset[0].txt = 0.0

        # -- ouputFile
        ppins.outputFile[0].id = "output"

        # -- output
        ppins.output[0].altitudeReference = self.xconfig.PPinsNav["init_cond.altitudeReference"]
        ppins.output[0].leverArm[0].xv1 = 0
        ppins.output[0].leverArm[0].xv2 = 0
        ppins.output[0].leverArm[0].xv3 = 0
        ppins.output[0].misalignment[0].heading = 0
        ppins.output[0].misalignment[0].roll = 0
        ppins.output[0].misalignment[0].pitch = 0
        ppins.output[0].rate[0].value = 1