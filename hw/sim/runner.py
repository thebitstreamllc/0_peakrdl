#!/usr/bin/env python3
"""Cross-platform cocotb runner for the ``csr_top`` self-checking testbench.

Runs outside Vivado with Verilator (>= 5.036) or Icarus Verilog.

Docker (from the repository root):

    docker build -t 0-peakrdl .
    docker run --rm -v "${PWD}:/work" 0-peakrdl
    docker run --rm -v "${PWD}:/work" 0-peakrdl python hw/sim/runner.py --sim verilator --waves

Native fallback:

    uv --project sw sync
    uv --project sw run python hw/sim/runner.py --sim verilator
    uv --project sw run python hw/sim/runner.py --sim verilator --rebuild
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from cocotb_tools.runner import get_runner

SIM_DIR = Path(__file__).resolve().parent
REPO_ROOT = SIM_DIR.parents[1]
RTL_DIR = REPO_ROOT / "hw" / "rtl" / "CSR"
# Docker sets SIM_BUILD_DIR=/opt/sim_build so a bind-mounted host tree cannot
# reuse a stale native Verilator build with absolute host paths.
BUILD_DIR = Path(os.environ.get("SIM_BUILD_DIR", SIM_DIR / "sim_build"))
RESULTS_XML = SIM_DIR / "results.xml"

SOURCES = [
    RTL_DIR / "csr_pkg.sv",
    RTL_DIR / "csr.sv",
    RTL_DIR / "csr_wrap.sv",
    RTL_DIR / "csr_top.v",
]


def _choose_sim(requested: str | None) -> str:
    if requested:
        return requested
    env_sim = os.environ.get("SIM", "").strip().lower()
    if env_sim:
        return env_sim
    if shutil.which("verilator"):
        return "verilator"
    if shutil.which("iverilog"):
        return "icarus"
    raise SystemExit(
        "No simulator found on PATH. Install Verilator (>= 5.036) or Icarus Verilog."
    )


def _waves_enabled(flag: bool) -> bool:
    if flag:
        return True
    waves_env = os.environ.get("WAVES", "0").strip().lower()
    return waves_env not in ("", "0", "false", "no")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sim",
        choices=("verilator", "icarus"),
        default=None,
        help="Simulator to use (default: SIM env, else Verilator, else Icarus)",
    )
    parser.add_argument(
        "--waves",
        action="store_true",
        help="Dump waveforms (or set WAVES=1)",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Force a rebuild of the simulator model (default: reuse sim_build)",
    )
    parser.add_argument(
        "--testcase",
        default=None,
        help="Optional cocotb testcase name to run",
    )
    args = parser.parse_args(argv)

    sim = _choose_sim(args.sim)
    waves = _waves_enabled(args.waves)

    missing = [path for path in SOURCES if not path.is_file()]
    if missing:
        raise SystemExit("Missing RTL sources:\n" + "\n".join(str(path) for path in missing))

    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    runner = get_runner(sim)
    build_kwargs = {
        "sources": SOURCES,
        "hdl_toplevel": "csr_top",
        "build_dir": BUILD_DIR,
        "always": args.rebuild,
        "timescale": ("1ns", "1ps"),
        "waves": waves,
    }
    if sim == "icarus":
        # csr_top instantiates the SystemVerilog wrapper and PeakRDL package.
        # Icarus Verilog 12 cannot compile the unpacked structs in csr_pkg.sv /
        # csr.sv; keep the flag so a newer Icarus can still be selected.
        build_kwargs["build_args"] = ["-g2012"]
    elif sim == "verilator":
        verilator = shutil.which("verilator")
        if verilator is None:
            raise SystemExit("verilator executable not found on PATH.")
        # PeakRDL-regblock writes different field_combo members from separate
        # always_comb blocks. Verilator 5 reports that as MULTIDRIVEN.
        # --x-initial/--x-assign unique make unreset flops show up as mismatches.
        build_kwargs["build_args"] = [
            "-Wno-MULTIDRIVEN",
            "--x-initial",
            "unique",
            "--x-assign",
            "unique",
        ]

    runner.build(**build_kwargs)
    runner.test(
        test_module="test_csr_top",
        hdl_toplevel="csr_top",
        build_dir=BUILD_DIR,
        test_dir=SIM_DIR,
        waves=waves,
        timescale=("1ns", "1ps"),
        results_xml=str(RESULTS_XML),
        testcase=args.testcase,
    )
    return _exit_code_from_results(RESULTS_XML)


def _exit_code_from_results(results_xml: Path) -> int:
    if not results_xml.is_file():
        print(f"Missing cocotb results file: {results_xml}", file=sys.stderr)
        return 1

    root = ET.parse(results_xml).getroot()
    failures = 0
    errors = 0
    tests = 0
    for suite in root.iter("testsuite"):
        failures += int(suite.attrib.get("failures", 0))
        errors += int(suite.attrib.get("errors", 0))
        tests += int(suite.attrib.get("tests", 0))

    if tests == 0:
        print(f"No tests recorded in {results_xml}", file=sys.stderr)
        return 1
    if failures or errors:
        print(
            f"cocotb regression failed: tests={tests} failures={failures} errors={errors}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
