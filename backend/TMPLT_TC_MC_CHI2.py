import fnmatch
import os
from typing import Union
import pickle
import scipy.io
import os.path as op
from tapih.sda import stats as sda_stats
import numpy as np
from qrunch import xq
from tapih import tc
from tapih.utils import array_utils as au

from backend.variables import VAR_DEFS
from backend.plotters import MCChi2Plotter


class TMPLT_TC_MC_CHI2(tc.TcConfig):
    """
    Test case template for IXN Monte-Carlo Chi-2 test.
    """


    # Test parameters

    DESCRIPTION: str  # TestCase description.
    SCENARIOS: list[str] = []
    BEGIN_TIME = None  # Verification begin time
    END_TIME = None  # Verification end time

    NB_TIRAGES_OPTI = 500  # Optimal number of valid scenario to test.
    NB_TIRAGES_MIN = 50  # Minimum number of valid scenario for test.
    FIG_RATE = None  # Figure data rate (useful when we have many points).

    FIG_TIME_UNIT = None
    FIG_CROP_TIME_INTERV = False  # Crop the figure to BEGIN_TIME, END_TIME

    PLOT_STDEVS_WITHOUT_RMS = False  # If True add the RMS to plot with std devs.

    # -- Export data options

    SAVE_DATA_TO_MAT = False  # Save data to .mat
    SAVE_DATA_TO_PKL = False  # Save data to pickle
    SAVE_IFIGS = False  # Save interactive figures

    USE_ALTITUDE_ORTHOMETRIC = True

    VARIABLES: list[str]

    # min/max absolute tolerances
    # eg : None, {"*" : 5, "heading" : 10) -> 5 for all and 10 for the heading
    CHI2_MAX_ABS_TOLS : Union[None, dict[str, float]] = None
    CHI2_MIN_ABS_TOLS : Union[None, dict[str, float]] = None

    # exclude CHI2-min threshold verification and threshold line plot
    EXCLUDE_CHI2_MIN_FOR: Union[str, list[str]] = ()

    # data are supoosed to be synchronized so a unique data is used instead of
    # keeping dates for all replays
    KEEP_UNIQUE_DATE = True

    # scenarios only for MC tests (can be used when inheriting from this class)
    _MC_SCENARIOS : list[str] = ()

    def __init__(self, **kw):
        super().__init__(**kw)

        self._tmp_data_ = dict() # to use for anything

        self.listInputScen = self.SCENARIOS
        self.description = self.DESCRIPTION
        self.set_criterias_()


    def __getstate__(self):
        # the tmp data is shouldn't be serialized.
        self._tmp_data_.clear()
        return self.__dict__


    def get_mcdata_scen_ids_(self) -> list[str]:
        """
        Get the list of scenarios to use for the MC chi-2 test.
        """

        if not self._MC_SCENARIOS:
            return list(self.scenObjs.keys())

        scen_ids = []
        for pattern in self._MC_SCENARIOS:
            scen_ids.extend(fnmatch.filter(self.scenObjs.keys(), pattern))

        return scen_ids

    def get_test_data_(self) -> tuple[dict, tuple[str, ...], np.ndarray]:
        """
        Extract the data we need to perform the analysis.
        """

        not_found_vars = set(self.VARIABLES).difference(VAR_DEFS)

        if not_found_vars:
            raise ValueError(f"Found non existing variables -> '{not_found_vars}'")

        data_idx_to_scen_id = []
        verif_ind = np.array([])
        test_data = dict()
        mcdata_setters = [getattr(self, name) for name in dir(self) if name.startswith("set_mcdata_")]


        for idx, scen_id in enumerate(self.get_mcdata_scen_ids_()):

            try:

                scen_obj = self.scenObjs[scen_id]
                scen_data = self.xpfContents[scen_id]["default"]

                _ = [ds(scen_data, scen_obj, test_data) for ds in mcdata_setters]

                verif_ind = au.get_time_indices(
                    scen_data["nav"]["mainNav_nav"]["date"].squeeze(),
                    self.BEGIN_TIME,
                    self.END_TIME
                )
                data_idx_to_scen_id.append(scen_id)

            except Exception as e:
                pass
                # self._log_msg(f"Unable to create stat data for {scen_id}. {e}",
                #               "WARNING",
                #               exc_info=True)

        # remove common data starting with "_"
        test_data = {k:v for k, v in test_data.items() if not k.startswith("_")}
        return test_data, tuple(data_idx_to_scen_id), verif_ind


    def save_mc_data_(self, test_data):
        """Export Monte-Carlo test data to pickle and/or .mat files if configured."""
        if self.SAVE_DATA_TO_MAT or self.SAVE_DATA_TO_PKL:
            os.makedirs(self.outdir, exist_ok=True)
        else:
            return

        try:
            if self.SAVE_DATA_TO_PKL:
                with open(op.join(self.outdir, self.id + "-mcdata.p"), "wb") as fwb:
                    pickle.dump(test_data, fwb)
            if self.SAVE_DATA_TO_MAT:

                # qrunch can not be directly handled, must be convert to numpy
                data = {self.id: {}}

                for var in test_data:

                    data[self.id][var] = {}
                    for nature in test_data[var]:
                        vec_2d = np.vstack(test_data[var][nature])

                        data[self.id][var][nature] = {
                            "data": vec_2d.value,
                            "unit": str(vec_2d.unit),
                        }

                scipy.io.savemat(op.join(self.outdir, self.id + "-mcdata.mat"), data)

        except Exception as e:
            self._log_msg(f"Unable to save MC data : {e}", exc_info=True)




    # # CRITERIA PARAMETERS SETTERS ###################
    ###################################################

    def set_criteria_valid_run_(self, nb_valid_draws):
        """
        Set criterias to check number of run.
        """

        ana = self.analysis
        ana[0].operator = tc.OperatorType.GREATER_EQUAL
        ana[0].saveIFigs = self.SAVE_IFIGS
        ana[0].plotter = {}

        i_crit = 0
        ana[0].criterias[i_crit].fullDescr = r"Minimum number of valid runs for $\chi^2$ test."
        ana[0].criterias[i_crit].targetVal = xq(self.NB_TIRAGES_OPTI)
        ana[0].criterias[i_crit].actualVal = xq(nb_valid_draws)
        ana[0].criterias[i_crit].tolVal = xq(self.NB_TIRAGES_MIN)  # 60# of data lowen than 1 sigma
        ana[0].criterias[i_crit].tolType = tc.ToleranceType.ABS

    def set_criteria_chi2_max_(self, var: str, var_title : str, chi2_max_prc : float):

        i_crit = len(self.analysis[0].criterias)
        descr = rf"{var_title} : time spent below $\chi^2$ max thresh."
        self.analysis[0].criterias[i_crit].fullDescr = descr
        self.analysis[0].criterias[i_crit].targetVal = xq(99.9, "%")
        self.analysis[0].criterias[i_crit].actualVal = xq(chi2_max_prc, "%")

        tol_values = self.CHI2_MAX_ABS_TOLS or {}
        tol_val = tol_values.get(var, tol_values.get("*", None))
        if tol_val is not None:
            self.analysis[0].criterias[i_crit].tolVal = xq(tol_val, "%")
            self.analysis[0].criterias[i_crit].tolType = tc.ToleranceType.ABS

    def set_criteria_chi2_min_(self, var: str, var_title : str, chi2_min_prc : float):

        i_crit = len(self.analysis[0].criterias)

        descr = rf"{var_title} : time spent above $\chi^2$ min thresh."
        self.analysis[0].criterias[i_crit].fullDescr = descr
        self.analysis[0].criterias[i_crit].targetVal = xq(99.9, "%")
        self.analysis[0].criterias[i_crit].actualVal = xq(chi2_min_prc, "%")

        tol_values = self.CHI2_MIN_ABS_TOLS or {}
        tol_val = tol_values.get(var, tol_values.get("*", None))

        if tol_val is not None:
            self.analysis[0].criterias[i_crit].tolVal = xq(tol_val, "%")
            self.analysis[0].criterias[i_crit].tolType = tc.ToleranceType.ABS

    def set_criterias_(self):
        """
        Set criteria parameters.
        """

        test_data, data_idx_to_scen_id, verif_ind = self.get_test_data_()

        # [0] ---------------------------------------------------------

        self.set_criteria_valid_run_(len(data_idx_to_scen_id))

        # Stats sur les tirages valides
        for var in self.VARIABLES:

            var_title =  VAR_DEFS[var].title
            res = sda_stats.error_std_consistency_chi2(test_data[var]["normsep"])
            th_min, th_max, _, th_min_mask, th_max_mask, _, _, _, = res

            # Get the indices where to verify data
            ind = verif_ind
            if test_data[var].get("verif_indices") is not None:
                ind = np.intersect1d(ind, test_data[var]["verif_indices"])

            chi2_min_prc = 100 * th_min_mask[ind].sum() / ind.size
            chi2_max_prc = 100 * th_max_mask[ind].sum() / ind.size

            self.set_criteria_chi2_max_(var, var_title, chi2_max_prc)

            exclude_chi2_min = (var in self.EXCLUDE_CHI2_MIN_FOR) or (tuple(self.EXCLUDE_CHI2_MIN_FOR) == ("*",))
            if not exclude_chi2_min:
                self.set_criteria_chi2_min_(var, var_title, chi2_min_prc)

            # -- Plot ----------------------
            # ------------------------------


            fig, fig_params = self.plot(
                test_data=test_data[var],
                chi2_max=th_max,
                chi2_min=None if exclude_chi2_min else th_min,
                title=var_title,
                data_idx_to_scen_id=data_idx_to_scen_id,
                time_unit=self.FIG_TIME_UNIT,
                plot_stdevs_wihout_rms=self.PLOT_STDEVS_WITHOUT_RMS,
                begin_time=self.BEGIN_TIME,
                end_time=self.END_TIME,
                rate=self.FIG_RATE,
                var=var,
                crop_time_interv=self.FIG_CROP_TIME_INTERV,
            )

            self.analysis[0].plotter[var] = fig
            
            t_begin, t_end = fig_params["time_interv"]
            
        self.description += rf"Test performed between {t_begin :.1f} and {t_end : .1f}."

        if self.SAVE_DATA_TO_PKL or self.SAVE_DATA_TO_MAT:
            self.save_mc_data_(test_data)

        return test_data, data_idx_to_scen_id, verif_ind



    # # DATA SETTERS ###################################
    # ##################################################

    def set_mcdata_pva_(self, scen_data, scen_obj, test_data: dict):
        """
        Set Position, Speed, Attitude data.
        """

        all_vars = {
            'latitude', 'longitude', 'altitude',
            'heading', 'roll', 'pitch',
            'speedNorth', 'speedEast', 'speedVertical',
        }
        selected_vars = all_vars.intersection(self.VARIABLES)

        main_nav = scen_data.nav.mainNav_nav
        err_nav = scen_data.errNav.NAV_DIFF
        normerr_nav = scen_data.normErr.normErrNav

        for var in selected_vars:

            var_data = test_data.setdefault(var, dict())

            vardef = VAR_DEFS[var]


            if var == "altitude" and self.USE_ALTITUDE_ORTHOMETRIC:
                estim_var = "orthometricHeight"
            elif var == "altitude" and not self.USE_ALTITUDE_ORTHOMETRIC:
                estim_var = "ellipsoidHeight"
            else:
                estim_var = vardef.estim

            if not self.KEEP_UNIQUE_DATE:
                var_data.setdefault("date", []).append(main_nav["date"].squeeze())
            else:
                var_data.setdefault("date", test_data.setdefault("_mainNav_date", [main_nav["date"].squeeze()]))

            var_data.setdefault("estim", []).append(main_nav[estim_var].squeeze())
            var_data.setdefault("sd", []).append(main_nav[vardef.sd].squeeze())
            var_data.setdefault("sep", []).append(err_nav[vardef.sep].squeeze())
            var_data.setdefault("normsep", []).append(normerr_nav[vardef.sep].squeeze())

    def set_mcdata_gyro_bias_(self, scen_data, scen_obj, test_data: dict):
        """
        Set GYRO bias data.
        """

        all_vars = {'gyroXv1Bias', 'gyroXv2Bias', 'gyroXv3Bias'}
        selected_vars = all_vars.intersection(self.VARIABLES)

        if not selected_vars:
            return

        fog_acc_err_data = scen_data["nav"]["FOG_ACC_ERRORS"]
        gyro_sim_err_data = scen_data["nav"]["GYRO_SIM_ERR"]

        ppins_simu_err = scen_obj.ppins.simulatedErrors[0]
        ppins_const_err = ppins_simu_err.gyrometers[0].bias[0].constantError[0]
        unit = "deg/h"
        fact = 1

        for var in selected_vars:

            idx = int(var[6])
            axis = ("X", "Y", "Z")[idx - 1]

            var_data = test_data.setdefault(var, dict())
            vardef = VAR_DEFS[var]

            if not self.KEEP_UNIQUE_DATE:
                var_data.setdefault("date", []).append(fog_acc_err_data["date"].squeeze())
            else:
                var_data.setdefault("date", test_data.setdefault("_fog_acc_err_date", [fog_acc_err_data["date"].squeeze()]))
            var_data.setdefault("estim", []).append(xq(fog_acc_err_data[vardef.estim].squeeze(), unit))
            var_data.setdefault("sd", []).append(xq(fog_acc_err_data[vardef.sd].squeeze(), unit))

            # errors
            if not ppins_const_err.is_unset():
                bias_rw_vec = gyro_sim_err_data[f"gyro{axis}BiasRW"].squeeze()
                error_simu_vec = xq(float(ppins_const_err.get_xattr(f"xv{idx}")), unit) + bias_rw_vec
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1] - error_simu_vec)
            else:
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1])

            # normalized errors
            var_data.setdefault("normsep", []).append(var_data["sep"][-1] / var_data["sd"][-1])

    def set_mcdata_gyro_sf_(self, scen_data, scen_obj, test_data: dict):
        """
        Set GYRO scale factor data.
        """

        all_vars = {'gyroXv1ScaleFactor', 'gyroXv2ScaleFactor', 'gyroXv3ScaleFactor'}
        selected_vars = all_vars.intersection(self.VARIABLES)
        if not selected_vars:
            return

        fog_acc_err_data = scen_data["nav"]["FOG_ACC_ERRORS"]
        gyro_sim_err_data = scen_data["nav"]["GYRO_SIM_ERR"]

        ppins_simu_err = scen_obj.ppins.simulatedErrors[0]
        ppins_const_err = ppins_simu_err.gyrometers[0].scaleFactor[0].constantError[0]
        fact = -1

        for var in selected_vars:

            idx = int(var[6])
            axis = ("X", "Y", "Z")[idx - 1]

            var_data = test_data.setdefault(var, dict())

            vardef = VAR_DEFS[var]

            if not self.KEEP_UNIQUE_DATE:
                var_data.setdefault("date", []).append(fog_acc_err_data["date"].squeeze())
            else:
                var_data.setdefault("date", test_data.setdefault("_fog_acc_err_date", [fog_acc_err_data["date"].squeeze()]))

            var_data.setdefault("estim", []).append(xq(fog_acc_err_data[vardef.estim].squeeze()))
            var_data.setdefault("sd", []).append(xq(fog_acc_err_data[vardef.sd].squeeze()))

            if not ppins_const_err.is_unset():
                sf_rw_vec = gyro_sim_err_data[f"gyro{axis}SFRW"].squeeze()
                error_simu_vec = xq(float(ppins_const_err.get_xattr(f"xv{idx}")) + sf_rw_vec)
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1] - error_simu_vec)
            else:
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1])

            var_data.setdefault("normsep", []).append(var_data["sep"][-1] / var_data["sd"][-1])

    def set_mcdata_gyro_misal_(self, scen_data, scen_obj, test_data: dict):
        """
        Set GYRO misalignment data.
        """

        all_vars = {'Gyro_Misal_Kappa1', 'Gyro_Misal_Kappa2', 'Gyro_Misal_Kappa3'}
        selected_vars = all_vars.intersection(self.VARIABLES)
        if not selected_vars:
            return

        gyro_err_data = scen_data["nav"]["GYRO_ERRORS"]
        gyro_sim_err_data = scen_data["nav"]["GYRO_SIM_ERR"]

        ppins_simu_err = scen_obj.ppins.simulatedErrors[0]
        ppins_const_err =  ppins_simu_err.gyrometers[0].nonOrthogonality[0].constantError[0]

        fact = -1

        for var in selected_vars:
            idx = int(var[-1])
            axis = ("X", "Y", "Z")[idx - 1]

            var_data = test_data.setdefault(var, dict())

            vardef = VAR_DEFS[var]

            if not self.KEEP_UNIQUE_DATE:
                var_data.setdefault("date", []).append(gyro_sim_err_data["date"].squeeze())
            else:
                var_data.setdefault("date", test_data.setdefault("_gyro_sim_err_date", [gyro_sim_err_data["date"].squeeze()]))

            var_data.setdefault("estim", []).append(xq(gyro_err_data[vardef.estim].squeeze()))
            var_data.setdefault("sd", []).append(xq(gyro_err_data[vardef.sd].squeeze()))

            if not ppins_const_err.is_unset():
                ortho_rw_vec = gyro_sim_err_data[f"gyro{axis}OrthoRW"].squeeze()
                error_simu_vec = xq(float(ppins_const_err.get_xattr(f"kappa{idx}")) + ortho_rw_vec)
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1] - error_simu_vec)
            else:
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1])

            var_data.setdefault("normsep", []).append(var_data["sep"][-1] / var_data["sd"][-1])

    def set_mcdata_gyro_time_corr_bias_(self, scen_data, scen_obj, test_data: dict):
        """
        Set GYRO time correlated bias data.
        """

        all_vars = {'gyroXBiasTimeCorr1', 'gyroYBiasTimeCorr1', 'gyroZBiasTimeCorr1', }
        selected_vars = all_vars.intersection(self.VARIABLES)
        if not selected_vars:
            return

        gyro_err_data = scen_data["nav"]["GYRO_ERRORS"]
        gyro_sim_err_data = scen_data["nav"]["GYRO_SIM_ERR"]

        ppins_simu_err = scen_obj.ppins.simulatedErrors[0]
        ppins_time_corr_sd = ppins_simu_err.gyrometers[0].bias[0].timeCorrelatedSd[0]

        unit = "deg/h"
        fact = 1

        for var in selected_vars:

            axis = var[4]

            var_data = test_data.setdefault(var, dict())

            vardef = VAR_DEFS[var]

            if not self.KEEP_UNIQUE_DATE:
                var_data.setdefault("date", []).append(gyro_err_data["date"].squeeze())
            else:
                var_data.setdefault("date", test_data.setdefault("_gyro_err_date", [gyro_err_data["date"].squeeze()]))

            var_data.setdefault("estim", []).append(xq(gyro_err_data[vardef.estim].squeeze(), unit))
            var_data.setdefault("sd", []).append(xq(gyro_err_data[vardef.sd].squeeze(), unit))

            if not ppins_time_corr_sd.is_unset():
                error_simu_vec = xq(gyro_sim_err_data[f"gyro{axis}BiasCN"], unit).squeeze()
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1] - error_simu_vec)
            else:
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1])

            # normalized errors
            var_data.setdefault("normsep", []).append(var_data["sep"][-1] / var_data["sd"][-1])

    def set_mcdata_acc_bias_(self, scen_data, scen_obj, test_data: dict):
        """
        Set ACC bias data.
        """


        all_vars = {'accXv1Bias', 'accXv2Bias', 'accXv3Bias'}
        selected_vars = all_vars.intersection(self.VARIABLES)
        if not selected_vars:
            return

        fog_acc_err_data = scen_data["nav"]["FOG_ACC_ERRORS"]

        ppins_simu_err = scen_obj.ppins.simulatedErrors[0]
        ppins_const_err = ppins_simu_err.accelerometers[0].bias[0].constantError[0]
        unit = "m/s2"
        fact = 1

        for var in selected_vars:
            idx = int(var[5])
            axis = ("X", "Y", "Z")[idx - 1]

            var_data = test_data.setdefault(var, dict())

            vardef = VAR_DEFS[var]

            if not self.KEEP_UNIQUE_DATE:
                var_data.setdefault("date", []).append(fog_acc_err_data["date"].squeeze())
            else:
                var_data.setdefault("date", test_data.setdefault("_fog_acc_err_date", [fog_acc_err_data["date"].squeeze()]))

            var_data.setdefault("estim", []).append(xq(fog_acc_err_data[vardef.estim].squeeze(), unit))
            var_data.setdefault("sd", []).append(xq(fog_acc_err_data[vardef.sd].squeeze(), unit))

            if not ppins_const_err.is_unset():
                bias_rw_vec = scen_data["nav"]["ACC_SIM_ERR"][f"acc{axis}BiasRW"].squeeze()
                error_simu_vec = xq(float(ppins_const_err.get_xattr(f"xv{idx}")),
                                    unit) + bias_rw_vec
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1] - error_simu_vec)
            else:
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1])

            # normalized errors
            var_data.setdefault("normsep", []).append(var_data["sep"][-1] / var_data["sd"][-1])

    def set_mcdata_acc_time_corr_bias_(self, scen_data, scen_obj, test_data: dict):
        """
        Set ACC time correlated bias data.
        """

        all_vars = {'accXBiasTimeCorr1', 'accYBiasTimeCorr1', 'accZBiasTimeCorr1'}
        selected_vars = all_vars.intersection(self.VARIABLES)
        if not selected_vars:
            return

        ppins_simu_err = scen_obj.ppins.simulatedErrors[0]
        ppins_time_corr_sd =  ppins_simu_err.accelerometers[0].bias[0].timeCorrelatedSd[0]
        acc_error_data = scen_data["nav"]["ACC_ERRORS"]
        unit = "m/s2"
        fact = 1

        for var in selected_vars:

            axis = var[3]

            var_data = test_data.setdefault(var, dict())

            vardef = VAR_DEFS[var]

            if not self.KEEP_UNIQUE_DATE:
                var_data.setdefault("date", []).append(acc_error_data["date"].squeeze())
            else:
                var_data.setdefault("date", test_data.setdefault("_acc_error_date", [acc_error_data["date"].squeeze()]))

            var_data.setdefault("estim", []).append(xq(acc_error_data[vardef.estim].squeeze(), unit))
            var_data.setdefault("sd", []).append(xq(acc_error_data[vardef.sd].squeeze(), unit))

            if not ppins_time_corr_sd.is_unset():
                error_simu_vec = xq(scen_data["nav"]["ACC_SIM_ERR"][f"acc{axis}BiasCN"], unit).squeeze()
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1] - error_simu_vec)
            else:
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1])

            var_data.setdefault("normsep", []).append(var_data["sep"][-1] / var_data["sd"][-1])

    def set_mcdata_gravi_anomaly_(self, scen_data, scen_obj, test_data: dict):
        """
        Set Gravity anomaly data.
        """

        var = "gravityAnomaly"
        if var not in self.VARIABLES:
            return

        ppins_simu_err = scen_obj.ppins.simulatedErrors[0]
        ppins_bias_sd = ppins_simu_err.environment[0].gravity[0].anomaly[0].spatiallyCorrelatedBiasSd[0]
        estim_param_data = scen_data["nav"]["ESTIMATED_PARAM"]
        unit = "m/s2"
        fact = 1

        var_data = test_data.setdefault(var, dict())

        vardef = VAR_DEFS[var]

        if not self.KEEP_UNIQUE_DATE:
            var_data.setdefault("date", []).append(estim_param_data["date"].squeeze())
        else:
            var_data.setdefault("date", test_data.setdefault("_estim_param_date", [estim_param_data["date"].squeeze()]))
        var_data.setdefault("estim", []).append(xq(estim_param_data[vardef.estim].squeeze(), unit))
        var_data.setdefault("sd", []).append(xq(estim_param_data[vardef.sd].squeeze(), unit))

        if not ppins_bias_sd.is_unset():
            error_simu_vec = xq(scen_data["nav"]["GRAVITY_MAP_ERR"][f"GravityAnomaly"], unit).squeeze()
            var_data.setdefault("sep", []).append(fact * var_data["estim"][-1] - error_simu_vec)
        else:
            var_data.setdefault("sep", []).append(fact * var_data["estim"][-1])

        var_data.setdefault("normsep", []).append(var_data["sep"][-1] / var_data["sd"][-1])

    def set_mcdata_gravi_vdn_(self, scen_data, scen_obj, test_data: dict):
        """
        Set Gravity verticalDeflectionNorth  data.
        """

        var = 'verticalDeflectionNorth'
        if var not in self.VARIABLES:
            return

        ppins_simu_err = scen_obj.ppins.simulatedErrors[0]
        ppins_corr_bias_sd = ppins_simu_err.environment[0].gravity[0].anomaly[0].spatiallyCorrelatedBiasSd

        estim_param_data = scen_data["nav"]["ESTIMATED_PARAM"]

        unit = "rad"
        fact = 1

        for idx, direction in enumerate(("North", "West")):

            var_data = test_data.setdefault(var, dict())

            vardef = VAR_DEFS[var]

            if not self.KEEP_UNIQUE_DATE:
                var_data.setdefault("date", []).append(estim_param_data["date"].squeeze())
            else:
                var_data.setdefault("date", test_data.setdefault("_estim_param_date", [estim_param_data["date"].squeeze()]))

            var_data.setdefault("estim", []).append(xq(estim_param_data[vardef.estim].squeeze(), unit))
            var_data.setdefault("sd", []).append(xq(estim_param_data[vardef.sd].squeeze(), unit))

            if ppins_corr_bias_sd is None:
                field = ("DOV_chi", "DOV_Eta")[idx]
                error_simu_vec = xq(scen_data["nav"]["GRAVITY_MAP_ERR"][field], unit).squeeze()
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1] - error_simu_vec)
            else:
                var_data.setdefault("sep", []).append(fact * var_data["estim"][-1])

            var_data.setdefault("normsep", []).append(var_data["sep"][-1] / var_data["sd"][-1])

    def plot(self, **kwargs):
       return MCChi2Plotter.plot(**kwargs)



