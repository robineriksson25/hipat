"""
Usage:
    python cli.py <project_path> <config_xml> [--testcases TC1 TC2 ...] [--verbose]
"""

import argparse
import os
import sys
import json
import shutil
import logging
import subprocess
from datetime import datetime

_logger = logging.getLogger(__name__)


def setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hipat",
        description="HiPAT — Pipeline execution (CLI)",
    )
    parser.add_argument(
        "project",
        type=str,
        help="Path to the HiPAT project directory (containing project.json)",
    )
    parser.add_argument(
        "config",
        type=str,
        nargs="?",
        default=None,
        help=(
            "Path to config.xml (tapih tool/dependency configuration). "
            "Optional if a config.xml already exists in the tapih directory."
        ),
    )
    parser.add_argument(
        "--testcases", "-t",
        nargs="*",
        default=None,
        help="Test case names to run (default: all test cases in project)",
    )
    parser.add_argument(
        "--skip", "-s",
        nargs="*",
        default=[],
        metavar="STEP",
        help=(
            "Pipeline steps to skip. Options: "
            "PPinsRun, XpfNavDiffRun, GenDiRun, Xpf2pyRun, ParamGen, UdtExporterRun. "
            "Example: --skip GenDiRun ParamGen"
        ),
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose/debug logging",
    )
    return parser


def resolve_dependencies(project_path: str, test_cases: list[str]) -> list[str]:
    """Resolve required scenarios from selected test cases."""
    tc_dir = os.path.join(project_path, "testcases")
    required_scenarios = set()
    for tc_name in test_cases:
        tc_path = os.path.join(tc_dir, f"{tc_name}.tc.json")
        if not os.path.exists(tc_path):
            _logger.warning(f"Test case file not found: {tc_path}")
            continue
        with open(tc_path, "r", encoding="utf-8") as f:
            tc_data = json.load(f)
        for scen in tc_data.get("listInputScen", []):
            required_scenarios.add(scen)
    return list(required_scenarios)


def setup_environment(project_path: str, config_xml: str | None, hipat_home: str):
    """Set up the tapih execution environment: copy config.xml and create results dir."""
    tapih_path = os.path.join(hipat_home, "tapih")
    dest_config = os.path.join(tapih_path, "config.xml")

    if config_xml is None:
        # No config provided: fall back to the existing one in the tapih directory
        if not os.path.isfile(dest_config):
            _logger.error(
                f"No config.xml provided and none found at: {dest_config}"
            )
            sys.exit(1)
        _logger.info(f"Using existing config.xml: {dest_config}")
    else:
        src_resolved = os.path.normpath(os.path.abspath(config_xml))
        dst_resolved = os.path.normpath(os.path.abspath(dest_config))
        if src_resolved != dst_resolved:
            shutil.copy2(config_xml, dest_config)
            _logger.info(f"Copied config.xml -> {dest_config}")
        else:
            _logger.info(f"config.xml already in place: {dest_config}")

    results_dir = os.path.join(project_path, "results")
    os.makedirs(results_dir, exist_ok=True)
    _logger.info(f"Results directory: {results_dir}")

    return results_dir


def run_pipeline(project_path: str, config_xml: str | None, test_cases: list[str] | None, skips: list[str], hipat_home: str):
    """Execute the tapih pipeline headlessly (mirrors trigger_pipeline_run)."""
    import linker.tapih_interface as tp
    from controllers.main_controller import Controller

    results_dir = setup_environment(project_path, config_xml, hipat_home)

    ctrl = Controller(home=hipat_home)
    ctrl.current_project_path = project_path
    ctrl.load_project_payload_headless(project_path)
    ctrl.tapih = tp.TapihInterface(ctrl)

    if test_cases is None:
        tc_dir = os.path.join(project_path, "testcases")
        if os.path.isdir(tc_dir):
            test_cases = [
                f.replace(".tc.json", "")
                for f in os.listdir(tc_dir)
                if f.endswith(".tc.json")
            ]
        else:
            _logger.error("No testcases directory found in project.")
            sys.exit(1)

    if not test_cases:
        _logger.error("No test cases to run.")
        sys.exit(1)

    ctrl.run_tcs = test_cases
    ctrl.run_scens = resolve_dependencies(project_path, test_cases)

    _logger.info(f"Test cases: {ctrl.run_tcs}")
    _logger.info(f"Required scenarios: {ctrl.run_scens}")

    from linker.xml_helper import DEFAULT_SKIPS
    exec_options = {k: False for k in DEFAULT_SKIPS}
    for skip_name in skips:
        key = f"skip{skip_name}" if not skip_name.startswith("skip") else skip_name
        if key in DEFAULT_SKIPS:
            exec_options[key] = True
        else:
            _logger.warning(f"Unknown skip: {skip_name} (valid: {', '.join(k.replace('skip', '') for k in DEFAULT_SKIPS)})")

    ctrl.tapih.config(exec_options)

    _logger.info("Starting tapih execution...")
    proc = ctrl.tapih.run_interactive()

    run_state_path = os.path.join(results_dir, ".hipat_run.json")
    state = {
        "pid": proc.pid,
        "start_time": datetime.now().isoformat(),
        "n_runs": ctrl.get_total_n_runs(),
        "log_filepath": ctrl.tapih.log_filepath,
    }
    with open(run_state_path, "w") as f:
        json.dump(state, f, indent=2)

    _logger.info(f"tapih launched (PID {proc.pid}), waiting for completion...")
    _logger.info(f"Log file: {ctrl.tapih.log_filepath}")

    try:
        returncode = proc.wait()
    except KeyboardInterrupt:
        _logger.info("Interrupted — terminating tapih process...")
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        if os.path.exists(run_state_path):
            os.remove(run_state_path)
        sys.exit(130)

    if os.path.exists(run_state_path):
        os.remove(run_state_path)

    if returncode == 0:
        _logger.info("Pipeline completed successfully.")
    else:
        _logger.error(f"Pipeline failed with exit code {returncode}.")
        if os.path.exists(ctrl.tapih.log_filepath):
            with open(ctrl.tapih.log_filepath, "r") as lf:
                lines = lf.readlines()
                tail = lines[-30:] if len(lines) > 30 else lines
                print("--- Last log output ---")
                print("".join(tail))
        sys.exit(returncode)


def main():
    parser = build_parser()
    args = parser.parse_args()

    setup_logging(verbose=args.verbose)

    project_path = os.path.abspath(args.project)
    config_xml = os.path.abspath(args.config) if args.config else None

    if not os.path.isdir(project_path):
        print(f"Error: Project path does not exist: {project_path}", file=sys.stderr)
        sys.exit(1)
    if not os.path.isfile(os.path.join(project_path, "project.json")):
        print(f"Error: No project.json found in: {project_path}", file=sys.stderr)
        sys.exit(1)
    if config_xml is not None and not os.path.isfile(config_xml):
        print(f"Error: config.xml not found: {config_xml}", file=sys.stderr)
        sys.exit(1)

    hipat_home = os.path.dirname(os.path.abspath(__file__))

    run_pipeline(project_path, config_xml, args.testcases, args.skip, hipat_home)


if __name__ == "__main__":
    main()
