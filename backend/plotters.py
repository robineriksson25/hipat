import numpy as np
from enum import Enum
from math import erf, sqrt
from scipy.stats import chi2, norm
import re
import pickle
# from qrunch import xq
from matplotlib.figure import Figure
from backend.variables import VAR_DEFS

class PlotType(Enum):
    """Enumeration of available plot types for test case visualization."""
    Chi2 = "Chi2"
    Error = "Error"
    NormError = "NormError"
    Sigma = "Sigma"
    PSigma = "PSigma"
    RMSSigma = "RMSSigma"
    ErrorCDF = "ErrorCDF"
    NormErrorCDF = "NormErrorCDF"
    Value = "Value"
    CompareHz = "CompareHz"


_SLICE_RE = re.compile(
    r"""
    \[
        \s*([+-]?\d*\.?\d*)?
        \s*:\s*
        ([+-]?\d*\.?\d*)?
        (?:\s*:\s*(\d+))?
        \s*
    \]
    """,
    re.VERBOSE,
)

def parse_time_slice(expr: str, time: np.ndarray) -> np.ndarray:
    """Parse a time-slice expression like '[start:stop:step]' and return matching indices."""
    m = _SLICE_RE.fullmatch(expr)
    if m is None:
        raise ValueError(f"Invalid time slice: {expr!r}")

    start_str, stop_str, step_str = m.groups()

    start = float(start_str) if start_str else None
    stop = float(stop_str) if stop_str else None
    step = int(step_str) if step_str else 1

    mask = np.ones(len(time), dtype=bool)

    if start is not None:
        mask &= time >= start

    if stop is not None:
        mask &= time < stop

    return np.flatnonzero(mask)[::step]

def compare(ax, plotter, gens, var, **kw):
    """Overlay the same plot type from multiple generators on one axis."""
    for gen in gens:
        plotter(ax, gen.data, var, gen.label, **kw)

def compare_special(axes, gens, var, **kw):
    axes[0].set_title("Forward")
    axes[1].set_title("Merge")

    for gen in gens:
        label = gen.label
        gen.direction = 'insFw'
        fwd_data = gen.get_data()
        gen.direction = 'default'
        merge_data = gen.get_data()
        linestyle = '--' if "100hz" in label else '-'
        for quantity in "sigmas", "errs", "norm_errs":
            lbl = f"{label} {quantity}"
            line_fwd, = axes[0].plot(fwd_data["time"], fwd_data[var.estim][quantity][-1], linestyle, label=lbl, gid=lbl)
            axes[1].plot(merge_data["time"], merge_data[var.estim][quantity][-1], linestyle, label=lbl, gid=lbl, color = line_fwd.get_color())

    for ax in axes:
        ax.legend(fontsize = "x-small", loc = "upper left")

def plot_members(ax, x, ys, label, **kw):
    """Plot individual Monte-Carlo member traces with low opacity."""
    for i, y in enumerate(ys):
        ax.plot(x, y, alpha = kw.get("alpha", 0.2), linewidth = kw.get("linewidth", 1), gid=f"{label}_V_{i + 1}", picker = 5)

def plot_chi2(ax, data, var, label, **kw):
    """Plot Chi2 (chi-squared consistency) with confidence bounds."""
    confidence = erf(kw["n_sigma"] / sqrt(2))
    alpha = 1 - confidence
    N = data["N"]
    lower = (1 / N) * float(chi2.ppf(alpha / 2, df = N))
    upper = (1 / N) * float(chi2.ppf(1 - alpha / 2, df = N))
    
    ax.axhline(lower, ls="--", color="tab:red", alpha=0.8)
    ax.axhline(upper, ls="--", color="tab:red", alpha=0.8)
    ax.plot(data["time"], data[var.estim]["epsilon"], label=label, gid=label, picker=5)
    ax.set_ylim(lower - 0.1 * upper, upper * 1.5)
    ax.set_title(r"$\chi^2$ Consistency Test")
    ax.legend(fontsize = "x-small", loc = "upper left")

def plot_errors(ax, data, var, label, **kw):
    """Plot individual error traces with their mean."""
    plot_members(ax, data["time"], data[var.estim]["errs"], label, **kw)
    ax.plot(data["time"], data[var.estim]["mean_err"], label=f"{label} Mean", gid=f"{label}_Mean", picker=5)
    ax.set_title("Errors")
    ax.legend(fontsize = "x-small", loc = "upper left")

def plot_norm_errs(ax, data, var, label, **kw):
    """Plot normalized errors with ±1 reference lines."""
    plot_members(ax, data["time"], data[var.estim]["norm_errs"], label, **kw)
    ax.axhline(1, color="tab:red", ls="--", alpha=0.6)
    ax.axhline(-1, color="tab:red", ls="--", alpha=0.6)
    ax.set_title("Normalized Errors")

def plot_sigmas(ax, data, var, label, **kw):
    """Plot estimated standard deviations per member plus their mean."""
    plot_members(ax, data["time"], data[var.estim]["sigmas"], label, **kw)
    ax.plot(data["time"], data[var.estim]["mean_sigma"], color="tab:red", label=f"{label} Mean σ", gid=f"{label}_Mean_σ", picker=5)
    ax.set_title("Estimated Standard Deviations")
    ax.legend(fontsize = "x-small", loc = "upper left")

def plot_psigmas(ax, data, var, label, **kw):
    time = data["time"]
    norm_errs = data[var.estim]["norm_errs"]

    p1 = erf(1 / sqrt(2))
    ax.axhline(p1, color="tab:red", ls="--")
    sd1 = sqrt((1/ len(norm_errs)) * p1 * (1 - p1))
    ax.fill_between(time, p1 - 2 * sd1, p1 + 2 * sd1, alpha = 0.3)
    line1, = ax.plot(time, np.mean(np.abs(norm_errs) < 1, axis=0))

    p2 = erf(2 / sqrt(2))
    ax.axhline(p2, color="tab:red", ls="--")
    sd2 = sqrt((1/ len(norm_errs)) * p2 * (1 - p2))
    ax.fill_between(time, p2 - 2 * sd2, p2 + 2 * sd2, alpha = 0.3)
    ax.plot(time, np.mean(np.abs(norm_errs) < 2, axis=0), color = line1.get_color(), label=label)

    ax.set_ylim(0.5, 1.05)
    ax.set_title("Sigma Cover")
    ax.legend(fontsize = "x-small", loc = "upper left")


def plot_rmssigmas(ax, data, var, label, **kw):
    """Plot RMS error vs. mean standard deviation."""
    ax.plot(data["time"], data[var.estim]["mean_sigma"], label=f"{label} Mean σ", gid=f"{label}_Mean_σ", picker=5)
    ax.plot(data["time"], data[var.estim]["rms"], label=f"{label} RMS error", gid=f"{label}_RMS_error", picker=5)
    ax.set_title("RMS Error vs Standard Deviation")
    ax.legend(fontsize = "x-small", loc = "upper left")

def plot_error_cdf(ax, data, var, label, **kw):
    """Plot empirical CDF of absolute errors on log-logit scale."""
    x = np.sort(np.abs(data[var.estim]["errs"].ravel()))
    y = (np.arange(len(x)) + 1) / len(x)
    ax.plot(x, y, label = label, gid = label, picker = 5)
    ax.set_xscale('log')
    ax.set_yscale('logit')
    ax.grid(True, which="both", alpha=0.3)
    ax.set_title("Absolute Error CDF")
    ax.legend(fontsize = "x-small", loc = "upper left")

def plot_norm_error_cdf(ax, data, var, label, **kw):
    """Plot empirical CDF of normalized errors against standard normal."""
    x = np.sort(np.ravel(data[var.estim]["norm_errs"]))
    y = (np.arange(len(x)) + 1) / len(x)
    ax.plot(x, y, label = label, gid = label, picker = 5)
    x = np.linspace(-4, 4, 500)
    ax.plot(x, norm.cdf(x), '--')
    ax.set_title("Norm. Error CDF")
    ax.legend(fontsize = "x-small", loc = "upper left")

def plot_values(ax, data, var, label, **kw):
    """Plot raw estimated values per member with their mean."""
    plot_members(ax, data["time"], data[var.estim]["values"], label, **kw)
    ax.plot(data["time"], data[var.estim]["mean_value"], label=f"{label} Mean", gid = label, picker = 5)
    ax.set_title("Estimation")
    ax.legend(fontsize = "x-small", loc = "upper left")

def plot_comphz(ax, data, var, label, stack={}, **kw):
    """Compare normalized errors between 1 Hz and 100 Hz outputs."""

    style = "--" if label == 'scen_100hz' else "-"
    # ax.plot(data["time"], data[var.estim]["sigmas"][-1], style, label=f"{label} sigma", gid = f"{label} sigma", picker = 5)
    # ax.plot(data["time"], data[var.estim]["errs"][-1], style, label=f"{label} error", gid = f"{label} error", picker = 5)
    # if stack.get(f"ax2-{var.estim}"):
    #     ax2 = stack.get(f"ax2-{var.estim}")
    # else:
    #     ax2 = stack.setdefault(f"ax2-{var.estim}", ax.twinx())
    ax.plot(data["time"], data[var.estim]["norm_errs"][-1], style, label=f"{label} norm. error", gid = f"{label} norm. error", picker = 5)
    ax.set_title("Comparaison 1hz vs 100hz")
    ax.legend(loc = "upper left")
    # lines1, labels1 = ax.get_legend_handles_labels()
    # lines2, labels2 = ax2.get_legend_handles_labels()
    # ax.legend(
    # lines1 + lines2,
    # labels1 + labels2,
    # fontsize="x-small",
    # loc="upper left"
    # )

PLOTTERS = {PlotType.Chi2: plot_chi2, PlotType.Error: plot_errors, PlotType.NormError: plot_norm_errs, PlotType.Sigma: plot_sigmas,
            PlotType.PSigma: plot_psigmas, PlotType.RMSSigma: plot_rmssigmas, PlotType.ErrorCDF: plot_error_cdf, 
            PlotType.NormErrorCDF: plot_norm_error_cdf, PlotType.Value : plot_values, PlotType.CompareHz: plot_comphz}

from qrunch import xq
class MCChi2Plotter:
    """
    Plot error/std chi-2 consistency test metrics.
    """

    @classmethod
    def _check_fig_rate(cls, rate, test_data) -> int:

        if rate is None:
            if test_data["date"][0].max() > xq(1, "h"):
                rate = 30
            else:
                rate = 1

        return rate

    @classmethod
    def _check_time_unit(cls, time_unit, test_data) -> str:

        if time_unit is None:
            time_unit = "h" if test_data["date"][0].max() > xq(2, "h") else "min"

        return time_unit

    @classmethod
    def _check_params(
            cls,
            test_data: dict[str, list[xq]],
            time_unit: str,
            data_idx_to_scen_id: tuple,
            rate: int,
            nb_plots: int,
            fig,
    ):

        if fig is None:
            fig = Figure(figsize=(10, 12))
            fig.subplots(nrows=4, ncols=1, sharex=True)

        data_idx_to_scen_id = (np.arange(len(test_data["sep"]))
                               if not data_idx_to_scen_id else data_idx_to_scen_id)[
                              :nb_plots]

        time_unit = cls._check_time_unit(time_unit, test_data)
        rate = cls._check_fig_rate(rate, test_data)

        # -- get time unit and rate indices --------------------------------------
        time_vec = test_data["date"][0].to(time_unit)

        ind = cls._get_ind_from_rate(time_vec, rate)
        time_vec = time_vec[ind]

        return time_vec, ind, rate, time_unit, data_idx_to_scen_id, fig

    @classmethod
    def _get_time_interval(cls, begin_time, end_time, time_vec, time_unit) -> xq:

        begin_time = (begin_time if begin_time is not None else time_vec[0])
        end_time = (end_time if end_time is not None else time_vec[-1])

        return xq([begin_time, end_time]).to(time_unit)

    @classmethod
    def _get_data_arrays(cls, test_data, nb_plots):

        nb_plots = nb_plots or len(test_data["estim"])
        meas_vec2d = xq(test_data["estim"][:nb_plots])
        sep_vec2d = xq(test_data["sep"][:nb_plots])
        sd_vec2d = xq(test_data["sd"][:nb_plots])
        sep_rms_vec = sep_vec2d.rms()
        sepnorm_rms_vec = (sep_vec2d / sd_vec2d).rms

        return meas_vec2d, sep_vec2d, sd_vec2d, sep_rms_vec, sepnorm_rms_vec

    @classmethod
    def _get_ind_from_rate(cls, ref_vec, rate):

        # extract the indices according to rate and also always add the last index
        ind = np.arange(ref_vec.size)[::rate].tolist()
        ind.append(ref_vec.size - 1) if ind[-1] == ref_vec.size - 1 else ...

        return ind

    @classmethod
    def plot(
            cls,
            *,
            test_data: dict[str, list[xq]],
            title: str,
            chi2_max: xq,
            time_unit: str,
            chi2_min: xq = None,
            data_idx_to_scen_id=(),
            plot_stdevs_wihout_rms=True,
            begin_time=None,
            end_time=None,
            rate=None,
            nb_plots=None,
            fig=None,
            crop_time_interv=False,
            **kwargs,

    ) -> tuple[Figure, dict]:


        time_vec, ind, rate, time_unit, data_idx_to_scen_id, fig = cls._check_params(
            test_data,
            time_unit,
            data_idx_to_scen_id,
            rate,
            nb_plots,
            fig,
        )

        axs = fig.axes

        meas_vec2d, sep_vec2d, sd_vec2d, sep_rms_vec, sepnorm_rms_vec = cls._get_data_arrays(
            test_data, nb_plots)

        time_interv = cls._get_time_interval(begin_time, end_time, time_vec, time_unit)

        axs[0].plot(time_vec, sepnorm_rms_vec[ind], label=r'RMS $Error/\sigma$')
        axs[0].plot(time_vec[[0, -1]], [chi2_max] * 2, 'r--',
                    label=rf'Min{"/Max" * (chi2_min is not None)} $\chi^2$ thresholds',
                    alpha=0.5, lw=1.8)

        if chi2_min is not None:
            axs[0].plot(time_vec[[0, -1]], [chi2_min] * 2, 'r--', alpha=0.5, lw=1.8)

        axs[0].set_title(fr'{title} :  $\chi^2$ test')
        axs[0].legend()
        axs[0].grid()
        axs[0].set_ylabel('(-)')

        # -- plot random draws
        # --------------------

        for idx in range(sep_vec2d.shape[0]):

            gid = data_idx_to_scen_id[idx]

            axs[1].plot(time_vec, sep_vec2d[idx][ind], picker=True, gid=f"idx={gid}")
            axs[2].plot(time_vec, meas_vec2d[idx][ind], picker=True, gid=f"idx={gid}")
            if idx == 0:
                label = None if plot_stdevs_wihout_rms else "Std.devs."
                axs[3].plot(time_vec, sd_vec2d[idx][ind], picker=True, gid=f"idx={gid}",
                            label=label)
            else:
                axs[3].plot(time_vec, sd_vec2d[idx][ind], picker=True, gid=f"idx={gid}")

        if not plot_stdevs_wihout_rms:
            axs[3].plot(time_vec, sep_rms_vec[ind], "-ro", label='Error RMS', alpha=0.5,
                        markersize=0.7)
            axs[3].set_title("Error RMS against standard deviations")
            axs[3].legend()
        else:
            axs[3].set_title("Standard deviations")

        axs[1].set_title('Errors')
        axs[1].grid()
        axs[1].set_ylabel(f"({sep_vec2d.unit})")

        axs[2].set_title("Estimations")
        axs[2].grid()
        axs[2].set_ylabel(F"({meas_vec2d.unit})")

        axs[3].grid()
        axs[3].set_ylabel(f"({sd_vec2d.unit})")
        axs[3].set_xlabel(F"Time ({time_vec.unit})")

        if crop_time_interv:
            axs[3].set_xlim(*time_interv.value)

        params = {"time_unit": time_unit, "rate": rate, "time_interv": time_interv}

        return fig, params


class MCChi2SimCovPlotter(MCChi2Plotter):
    """
    Plot error/std chi-2 consistency test metrics and scenario system
    std (covariance simulation).
    """

    @classmethod
    def plot(
            cls,
            *,
            scen_syst_dpath,
            **kwargs

    ) -> tuple[Figure, dict]:
        """

        Parameters
        ----------
        scen_syst_dpath : str
            Data path of the scenario 'system-mode'.

        **kwargs
            Additional parameters passed to `MCChi2Plotter`.


        Returns
        -------
        fig : matpotlib.Figure
            The figure object.
        params : dict
            Advanced prepocessed parameters.
        """

        fig, params = super().plot(**kwargs)

        with open(scen_syst_dpath, "rb") as frb:
            scen_data = pickle.load(frb)

        vardef = VAR_DEFS[kwargs["var"]]
        nav_data = scen_data["default"]["nav"]["mainNav_nav"]

        time_vec = nav_data["date"].squeeze().to(params["time_unit"])

        ax = fig.axes[3]
        ind = cls._get_ind_from_rate(time_vec, params["rate"])
        ax.plot(time_vec[ind], nav_data[vardef.sd].squeeze()[ind], "-go",
                label="Std.dev. system",
                alpha=0.7, markersize=0.7)

        ax.legend()
        fig.axes[3].legend().get_texts()[0].set_text("Std.devs. world")

        return fig, params


