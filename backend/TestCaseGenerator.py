from qrunch import xq
from matplotlib import pyplot as plt
from tapih import tc
import numpy as np
from backend.variables import VAR_DEFS, VAR_DEFS_PVA
from backend.fetcher import Fetcher
import backend.plotters as plotters
import logging
from scipy.ndimage import uniform_filter1d
_logger = logging.getLogger(__name__)

DEFAULT_VALS = {'direction': 'merge',
               'n_sigma': 5,
               'vars': VAR_DEFS_PVA.keys(),
               'timeSlice': '[120::]',
               'plots': [],
               'listInputScen': [],
               'label': '',
               'resync': True,
               'smoothing': 1,
               'special': False
               }

DIRECTIONS = {'merge': 'default',
        'forward': 'insFw',
        'backward': 'insBw'}
def to_numpy(arr):
    """Convert a qrunch array to numpy."""
    return arr.squeeze().value

PLOT_HEIGHT = 3
class TestCaseGenerator:
    """Extracts multi-scenario statistics and generates comparison plots for a test case."""
    def __init__(self, testCase: tc.TcConfig, **kw):
        self.testCase = testCase
        self.fetch = Fetcher(DEFAULT_VALS, **kw).fetch

        self.label = self.fetch('label')
        self.testCase.listInputScen = ['TS_' + scen_name for scen_name in self.fetch('listInputScen')]

        self.direction = DIRECTIONS[self.fetch('direction')]
        self.testCase.tracker_id = None
        self.testCase.xpfContents.pop(f'{self.testCase.listInputScen[0]}_V1', None) #type: ignore
        self.variables = [VAR_DEFS[var_name] for var_name in self.fetch('vars')]
        self.timeSlice = self.fetch('timeSlice')

        self.data = self.get_data()

    def get_data(self) -> dict[str, dict[str, np.ndarray]]:
        """Load scenario XPF outputs and compute error statistics for all variables."""
        N = len(self.testCase.xpfContents) #type: ignore
        first_scenario = next(iter(self.testCase.xpfContents.values())) #type: ignore
        time = to_numpy(first_scenario[self.direction]["nav"]["mainNav_nav"]["date"].to("s"))
        time_idx = plotters.parse_time_slice(self.timeSlice, time)
        time = time[time_idx]
        T = len(time)
        data = {"N": N, "T": T, "time": time}
        for var in self.variables:
            values = np.empty((N, T))
            errs = np.empty((N, T))
            sigmas = np.empty((N, T))

            for i, scenario in enumerate(self.testCase.xpfContents.values()): #type: ignore
                nav_diff = scenario[self.direction]["errNav"]["NAV_DIFF"] #type: ignore
                nav = scenario[self.direction]["nav"]["mainNav_nav"] #type: ignore
                values[i] = to_numpy(nav[var.estim])[time_idx]
                errs[i] = to_numpy(nav_diff[var.sep])[time_idx]
                sigmas[i] = to_numpy(nav[var.sd])[time_idx]

            if self.fetch('resync'):
                sigmas[:, 1:] = sigmas[:, :-1]

            smoothing = self.fetch('smoothing')

            if smoothing > 1:
                values = uniform_filter1d(values, size=smoothing, axis=1, mode="nearest")
                errs = uniform_filter1d(errs, size=smoothing, axis=1, mode="nearest")
                sigmas = uniform_filter1d(sigmas, size=smoothing, axis=1, mode="nearest")

            norm_errs = errs / sigmas
            mean_value = np.mean(values, axis=0)
            mean_err = np.mean(errs, axis=0)
            mean_sigma = np.mean(sigmas, axis=0)

            rms = np.sqrt(np.mean(errs**2, axis=0))
            
            epsilon = np.mean((errs / sigmas)**2, axis=0)

            data[var.estim] = {"values": values, "errs": errs, "sigmas": sigmas, "norm_errs": norm_errs, 
                         "mean_value": mean_value, "mean_err": mean_err, "mean_sigma": mean_sigma,
                         "rms": rms, "epsilon": epsilon}
            print(f"scenario {self.label} has avg. {var.estim} = {np.mean(epsilon)}")
        return data

    def gen_testCase(self, others:list[TestCaseGenerator] = [], special: bool = False) -> None:
        """Build matplotlib figures for all configured plot types and attach to analysis."""
        ana = self.testCase.analysis
        plots = self.fetch('plots')

        n_plots = len(plots)
        if n_plots > 5:
            _logger.warning(f"Number of plots ({n_plots}) may not fit on page.")

        for j, var in enumerate(self.variables):
            _n_plots = 2 if special else n_plots
            fig, axes = plt.subplots(_n_plots,
                figsize=(8, PLOT_HEIGHT * _n_plots),
                squeeze=False,
                constrained_layout=True,
            )
            axes = axes.ravel()

            fig.suptitle(var.title, fontweight="bold")

            _title = f"{self.fetch('direction')} {var.title}" if special else var.title
            for ax in axes:
                ax.locator_params(axis="y", nbins=6)
                ax.grid(True, alpha=0.3)
                ax.set_ylabel(_title)

            if special:
                scenarios = others + [self]
                
                plotters.compare_special(axes, scenarios, var, n_sigma = self.fetch('n_sigma'))

                                
            else:
                for i, plot_type in enumerate(plots):
                    plot = plotters.PlotType(plot_type)
                    ax = axes[i]
                    if len(others):
                        plotters.compare(ax, plotters.PLOTTERS[plot], [self] + others, var, n_sigma = self.fetch('n_sigma'))  
                    else:  
                        plotters.PLOTTERS[plot](ax, self.data, var, self.label, n_sigma = self.fetch('n_sigma'))
                    
                    if plot not in (plotters.PlotType.ErrorCDF, plotters.PlotType.NormErrorCDF):
                        ax.set_xlabel("Time [s]")

            ana[j].plotter = {"Fig": fig}
            ana[j].saveIFigs = True
            crit = ana[j].criterias[0]
            crit.operator = tc.OperatorType.GREATER_EQUAL
            crit.actualVal = xq(0)
            crit.targetVal = xq(0)

