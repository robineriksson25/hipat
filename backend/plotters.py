import numpy as np
from enum import Enum
from math import erf, sqrt
from scipy.stats import chi2, norm
import re
class PlotType(Enum):
    NEES = "NEES"
    Error = "Error"
    NormError = "NormError"
    Sigma = "Sigma"
    PSigma = "PSigma"
    RMSSigma = "RMSSigma"
    ErrorCDF = "ErrorCDF"
    NormErrorCDF = "NormErrorCDF"
    Value = "Value"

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
    for gen in gens:
        plotter(ax, gen.data, var, gen.label, **kw)

def plot_members(ax, x, ys):
    for y in ys:
        ax.plot(x, y, alpha = 0.2, linewidth = 1)

def plot_nees(ax, data, var, label, **kw):
    confidence = erf(kw["n_sigma"] / sqrt(2))
    alpha = 1 - confidence
    N = data["N"]
    lower = (1 / N) * float(chi2.ppf(alpha / 2, df = N))
    upper = (1 / N) * float(chi2.ppf(1 - alpha / 2, df = N))
    
    ax.axhline(lower, ls="--", color="tab:red", alpha=0.8)
    ax.axhline(upper, ls="--", color="tab:red", alpha=0.8)
    ax.plot(data["time"], data[var.estim]["epsilon"], label=f"{label} NEES")
    ax.set_ylim(lower - 0.1 * upper, upper * 1.1)
    ax.set_title(r"$\chi^2$ Consistency Test")
    ax.legend(fontsize = "x-small", loc = "upper left")

def plot_errors(ax, data, var, label, **kw):
    plot_members(ax, data["time"], data[var.estim]["errs"])
    ax.plot(data["time"], data[var.estim]["mean_err"], label=f"{label} Mean")
    ax.set_title("Errors")
    ax.legend(fontsize = "x-small", loc = "upper left")

def plot_norm_errs(ax, data, var, label, **kw):
    plot_members(ax, data["time"], data[var.estim]["norm_errs"])
    ax.axhline(1, color="tab:red", ls="--", alpha=0.6)
    ax.axhline(-1, color="tab:red", ls="--", alpha=0.6)
    ax.set_title("Normalized Errors")

def plot_sigmas(ax, data, var, label, **kw):
    plot_members(ax, data["time"], data[var.estim]["sigmas"])
    ax.plot(data["time"], data[var.estim]["mean_sigma"], color="tab:red", label=f"{label} Mean σ")
    ax.set_title("Estimated Standard Deviations")
    ax.legend(fontsize = "x-small", loc = "upper left")

def _plot_psigma(ax, time, norm_errs, label, n, err_sigma = 2):
    pz = erf(n / sqrt(2))
    ax.plot(time, np.mean(np.abs(norm_errs) < n, axis=0), label=f"{label} Within {n}σ")
    ax.axhline(pz, color="tab:red", ls="--", alpha=0.8)
    sd = sqrt((1/ len(norm_errs)) * pz * (1 - pz))
    ax.fill_between(time, pz - err_sigma * sd, pz + err_sigma * sd, alpha = 0.3)

def plot_psigmas(ax, data, var, label, **kw):
    time = data["time"]
    norm_errs = data[var.estim]["norm_errs"]
    for n in (1, 2):
        _plot_psigma(ax, time, norm_errs, label, n)
    ax.set_ylim(0.5, 1.05)
    ax.set_title("Sigma Cover")
    ax.legend(fontsize = "x-small", loc = "upper left")

def plot_rmssigmas(ax, data, var, label, **kw):
    ax.plot(data["time"], data[var.estim]["mean_sigma"], label=f"{label} Mean σ")
    ax.plot(data["time"], data[var.estim]["rms"], label=f"{label} RMS error")
    ax.set_title("RMS Error vs Standard Deviation")
    ax.legend(fontsize = "x-small", loc = "upper left")

def plot_error_cdf(ax, data, var, label, **kw):
    x = np.sort(np.abs(data[var.estim]["errs"].ravel()))
    y = (np.arange(len(x)) + 1) / len(x)
    ax.plot(x, y, label = label)
    ax.set_xscale('log')
    ax.set_yscale('logit')
    ax.grid(True, which="both", alpha=0.3)
    ax.set_title("Absolute Error CDF")
    ax.legend(fontsize = "x-small", loc = "upper left")

def plot_norm_error_cdf(ax, data, var, label, **kw):
    x = np.sort(np.ravel(data[var.estim]["norm_errs"]))
    y = (np.arange(len(x)) + 1) / len(x)
    ax.plot(x, y, label = label)
    x = np.linspace(-4, 4, 500)
    ax.plot(x, norm.cdf(x), '--')
    ax.set_title("Norm. Error CDF")
    ax.legend(fontsize = "x-small", loc = "upper left")

def plot_values(ax, data, var, label, **kw):
    plot_members(ax, data["time"], data[var.estim]["values"])
    ax.plot(data["time"], data[var.estim]["mean_value"], label=f"{label} Mean")
    ax.set_title("Estimation")
    ax.legend(fontsize = "x-small", loc = "upper left")

PLOTTERS = {PlotType.NEES: plot_nees, PlotType.Error: plot_errors, PlotType.NormError: plot_norm_errs, PlotType.Sigma: plot_sigmas,
            PlotType.PSigma: plot_psigmas, PlotType.RMSSigma: plot_rmssigmas, PlotType.ErrorCDF: plot_error_cdf, 
            PlotType.NormErrorCDF: plot_norm_error_cdf, PlotType.Value : plot_values}
