# HiPAT

**A Python application for automated Monte Carlo analysis and statistical validation of inertial navigation algorithms.**
![Example usage](images/Picture4.png)
Developed during my Algorithms Engineering internship at Exail in summer 2026, HiPAT provides a graphical interface and command-line tool for configuring, executing, and analyzing large-scale Monte Carlo simulations.

The application automates the statistical validation pipeline, allowing engineers to systematically investigate the effects of sensor noise, biases, and GNSS outages on navigation algorithm performance without writing code.

## Key Features

- Automated generation and execution of hundreds of Monte Carlo simulations.
- Statistical validation using chi-squared consistency tests, sigma coverage tests, and RMS error analysis.
- Dynamic configuration of XML parameters and randomized input distributions.
- Interactive visualization and comparison of simulation results.
- Automated PDF report generation.
- Reusable and shareable experiment configurations.
- Asynchronous execution and command-line support.

## Workflow

1. Generate modified trajectories from a reference trajectory under different noise and sensor configurations.
2. Process the trajectories through inertial navigation algorithms.
3. Compare the estimated trajectories against the reference data.
4. Evaluate the statistical consistency of the estimated uncertainties.
5. Generate interactive visualizations and statistical reports.

**Note:** This project is shared with permission from Exail as a showcase of my internship work. Full execution requires proprietary internal software that is not included in this repository.
---
**An IHM to run Monte Carlo analysis on XPF trajectory files.**

HiPAT is a wrapper for `tapih` that puts all of the test config into `.json` files and makes it easier to iterate paramters; there is no coding needed. It takes a base trajectory (`.xpf`, log, or GenDI command file), modifies it in multiple variants, and runs the modified trajectories through PostProINS / ALIX to do statistics on the results.

The workflow of tapih is
1. Use **GenDI** to modify a trajectory.
2. Run **PostProINS** on the modified trajectory.
3. Use **XpfNavDiff** to compare the PostProINS output against the GenDI output.
4. Generate statistics (RMS, etc.) and plots.

Note: this is a project from an internship at Exail, permission was given by the team to share this repository as a showcase of the project. It does not work as is because it relies on internal libraries.

---

## Installation

Requires **Python 3.10+**.

```powershell
git clone <repo-url>
cd HiPAT
pip install -e .
```

This installs dependencies and registers two commands:

| Command     | Description                          |
| ----------- | ------------------------------------ |
| `hipat-gui` | Launches the IHM.  |
| `hipat`     | CLI Usage      |

On first launch, HiPAT asks you to configure the paths to PostProINS, etc., for your machine.

---

## Concepts

### Options

GenDI and PostProINS rely on XML parameter files. HiPAT can dynamically modify these files and expose the changes as **options**, ex: enable accelerometer bias, add a GNSS cut, add time-correlated noise on the GNSS, turn on `OptimWithAllKalmanStates` on the merge. Multiple options can be combined and toggled individually.

### Scenarios

A **scenario** is a set of enabled options plus a number of variants.

GenDI produces a modified trajectory (for example, changing the constant error on the accelerometer bias). Because option values support normal-distribution parsing, you can write something like:

```xml
<constantError = "N(0,0.02)"/>
```

When running multiple variants this expression is sampled each time from the normal distribution (mean `0`, standard deviation `0.02`), so every variant gets a different value. You can define multiple scenarios, each with different options enabled.

### Test Cases

Once scenarios have been generated and run through PostProINS, they are analyzed according to **test cases**. A test case defines analysis parameters such as:

- which plots to draw,
- on which variable,
- whether to look at the forward or the merge,
- how many sigma define the bounds.

In the resulting plots, all scenarios belonging to a test case are superimposed so differences are easy to compare.

### Execution

Select which test cases to run and hit **Run**. HiPAT generates the scenarios those test cases require, executes them, and produces a report PDF.

- Progress bars show estimated execution time.
- The process runs **asynchronously** so you can close the GUI and reopen it later without interrupting a running test.
- The log file is available for inspection at any time.

#### Remote Execution (WIP)

Allows tests to be executed on a remote SSH server. I don't know if it works currently.

### Plot View

Any figure that is part of a report PDF (including test cases generated previously) can be opened in interactive view. **GID view** lets you see which scenario you are clicking on, useful if many scenarios are plotted on the same axes.

### Projects

Scenarios, test cases, and options are stored in a **project folder** anywhere on your computer. You can open, create, save, and *Save As* projects, and share them with other people who have the app installed.
Each user configures the paths to PostProINS and the other external tools for their own machine (handled on first launch).

---

## CLI Usage

The `hipat` command runs a project's pipeline without the GUI:

```powershell
hipat <project> [config] [options]
```

**Arguments**

| Argument    | Description                                                                                  |
| ----------- | -------------------------------------------------------------------------------------------- |
| `project`   | Path to the HiPAT project directory (containing `project.json`).                             |
| `config`    | Optional path to `config.xml` (tapih tool configuration). Optional if one already exists in the tapih directory. |

**Options**

| Option              | Description                                                                                                   |
| ------------------- | ------------------------------------------------------------------------------------------------------------ |
| `-t`, `--testcases` | Test case names to run (default: all test cases in the project).                                             |
| `-s`, `--skip`      | Pipeline steps to skip: `PPinsRun`, `XpfNavDiffRun`, `GenDiRun`, `Xpf2pyRun`, `ParamGen`, `UdtExporterRun`.  |
| `-v`, `--verbose`   | Enable verbose/debug logging.                                                                                |

**Example**

```powershell
hipat ./my_project ./config.xml --testcases TC_forward TC_merge --skip GenDiRun ParamGen
```

**Images**
![Scenario Generation](images/Picture1.png)
![Test Case Generation](images/Picture2.png)
![Execution](images/Picture3.png)
![Plot Visualization](images/Picture4.png)
