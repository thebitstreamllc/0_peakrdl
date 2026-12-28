# PeakRDL AXI-Lite CSR demo for PYNQ-Z1

This repository is **Part 1** of *The Bitstream* PeakRDL AXI-Lite CSR series on the Digilent **PYNQ-Z1** (`xc7z020clg400-1`). A single SystemRDL file, [`rdl/csr.rdl`](rdl/csr.rdl), is the source of truth for the control/status register (CSR) block. PeakRDL generates the AXI4-Lite RTL from that file; a small hand-written wrapper then connects the CSRs to a PYNQ-Z1 button and four LEDs.

Python/PYNQ verification on the board is the software path for this part. A companion **Vitis bare-metal C** walkthrough is planned for **Part 2**.

- Website: [thebitstream.me](https://thebitstream.me)
- YouTube: [@thebitstream-me](https://www.youtube.com/channel/UCg24IUL5LiCnN6dJ6SBrzbA)

## Current status

This tree is a **work in progress**. The SystemRDL source, generated CSR RTL, board pin constraints, laptop Python environment, and the `hw/sim/` cocotb testbench are in the repo today.

**Coming soon (not yet added):**

- Vivado Tcl scripts
- Bitstreams (`.bit`)
- Hardware handoff files (`.hwh`)
- PYNQ overlays
- Jupyter notebooks and board verification scripts
- Host unit tests under `sw/tests/`

Until those land, you can inspect the register map, regenerate PeakRDL outputs, run the self-checking RTL simulation on a laptop, and follow the planned board and Vivado flows below. You cannot yet load a bitstream or run this demo on a PYNQ-Z1 from files in this repository.

## What the design does

[`rdl/csr.rdl`](rdl/csr.rdl) describes a 32-bit AXI4-Lite register block named `csr`:

| Offset | Register    | Field            | Software access | Hardware access | Reset / behavior |
| ------ | ----------- | ---------------- | --------------- | --------------- | ---------------- |
| `0x00` | `TIMESTAMP` | `TIMESTAMP[31:0]` | read-only      | read-only       | Constant `0x12272026` (27 Dec 2026) |
| `0x04` | `STATUS`    | `COUNT[31:0]`    | read-only       | writable        | Button rising-edge count from the wrapper |
| `0x08` | `CONTROL`   | `LED[3:0]`       | write (`sw = wr`) | read-only     | Drives PYNQ-Z1 LED0–LED3; generated RTL also reads back the stored value |
| `0x10` | `SCRATCH`   | `WORD[31:0]`     | read/write      | read-only       | Software scratch word |

PeakRDL-regblock generated [`hw/rtl/CSR/csr.sv`](hw/rtl/CSR/csr.sv) and [`hw/rtl/CSR/csr_pkg.sv`](hw/rtl/CSR/csr_pkg.sv) from that map, using a flattened AXI4-Lite slave (`s_axil_*` ports, 5-bit address).

Hand-written RTL around the generated block:

- [`hw/rtl/CSR/csr_wrap.sv`](hw/rtl/CSR/csr_wrap.sv) instantiates `csr`, synchronizes `i_button` through a 3-flop `ASYNC_REG` chain, counts rising edges into `STATUS.COUNT`, and drives `o_led[3:0]` from `CONTROL.LED`. Synchronous `rst` clears both the counter and the synchronizer.
- [`hw/rtl/CSR/csr_top.v`](hw/rtl/CSR/csr_top.v) is the Verilog top that exposes the AXI4-Lite, button, and LED ports.

[`hw/constraints/pins.xdc`](hw/constraints/pins.xdc) maps `o_led[0:3]` to PYNQ-Z1 LED0–LED3 (`R14`, `P14`, `N16`, `M14`) and `i_button[0]` to BTN0 (`D19`).

There is no `peakrdl.toml` and no regeneration script in the tree. Use the PeakRDL CLI commands in [Laptop development setup](#laptop-development-setup-windows-11--linux).

## Repository layout

Current files on this branch:

```text
.
├── LICENSE
├── README.md
├── .gitattributes          # LF text; *.bit / *.bin treated as binary
├── .dockerignore           # keeps host venvs and sim artifacts out of the image
├── .gitignore              # ignores .venv/, caches, and simulation artifacts
├── rdl/
│   └── csr.rdl             # SystemRDL source of truth
├── hw/
│   ├── constraints/
│   │   └── pins.xdc        # PYNQ-Z1 LED and button pins
│   ├── rtl/
│   │   └── CSR/
│   │       ├── csr.sv      # PeakRDL-regblock generated CSR
│   │       ├── csr_pkg.sv  # PeakRDL-regblock generated package
│   │       ├── csr_wrap.sv # button counter + LED wiring
│   │       └── csr_top.v   # design top
│   └── sim/
│       ├── axil_master.py  # reusable AXI4-Lite cocotb master
│       ├── Dockerfile      # Verilator + cocotb image for Windows/macOS/Linux
│       ├── test_csr_top.py # self-checking register tests
│       └── runner.py       # cocotb 2.x Python runner
└── sw/
    ├── pyproject.toml      # bitstream-csr-demo; PeakRDL, pytest, cocotb in the dev group
    ├── uv.lock             # committed lockfile for cross-platform reproducibility
    └── csr_demo/
        └── __init__.py     # Hatchling package stub declared in pyproject.toml
```

`sw/pyproject.toml` points pytest at `tests`. The `sw/tests/` directory is **not in the repository yet**. Generated Python register-access code, HTML docs, and C headers are also **not committed**; you can produce them locally with PeakRDL after installing the `sw/` environment.

Upcoming locations, **Coming soon (not yet added):**

```text
hw/scripts/                 # Vivado 2025.2 Project-mode Tcl
                            #   create_project.tcl, bd_system.tcl, build.tcl
hw/build/                   # Vivado project output (planned to stay gitignored)
overlay/                    # PYNQ overlay: .bit + .hwh
```

`.gitignore` ignores Python virtualenvs and caches (`.venv/`, `__pycache__/`, `*.py[cod]`, `*.egg-info/`, `.pytest_cache/`) and simulation artifacts (`hw/sim/sim_build/`, `*.vcd`, `*.fst`, `results.xml`). `sw/uv.lock` is committed. `hw/build/` is not listed yet because the Vivado flow has not been added.

## Laptop development setup (Windows 11 & Linux)

Use this flow on a development PC. Python **3.10 or newer** is required (`requires-python = ">=3.10"` in `sw/pyproject.toml`).

The project metadata lives in `sw/`. From the repository root, use `uv --project sw ...`. `.venv/` is gitignored. `sw/uv.lock` is committed so Windows and Linux resolve the same PeakRDL, pytest, and cocotb versions.

### Install uv

**Windows 11 (PowerShell):**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**Linux:**

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Restart the shell if `uv` is not on `PATH` yet. Details: [uv installation](https://docs.astral.sh/uv/getting-started/installation/).

### Create the environment

**Windows 11 (PowerShell) and Linux:**

```bash
git clone https://github.com/thebitstreamllc/0_peakrdl.git
cd 0_peakrdl
uv --project sw sync
```

`uv --project sw sync` creates `sw/.venv` and installs the locked **dev** group: `peakrdl`, `peakrdl-regblock`, `peakrdl-python`, `peakrdl-html`, `pytest`, and `cocotb`. Runtime `dependencies` in `pyproject.toml` are empty on purpose: the PYNQ-Z1 already ships PYNQ, and this laptop environment is for PeakRDL generation, host tests, and RTL simulation.

Activate the venv if you want a long-lived shell:

**Windows 11 (PowerShell):**

```powershell
.\.venv\Scripts\Activate.ps1
```

**Linux:**

```bash
source .venv/bin/activate
```

Or prefix commands with `uv run` and skip activation.

### Optional: `.venv` + pip

If you prefer the standard library venv instead of uv:

**Linux:**

```bash
cd 0_peakrdl/sw
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install "peakrdl>=1.5,<2" "peakrdl-regblock>=1.3,<2" "peakrdl-python>=4.0,<5" "peakrdl-html>=2.12,<3" "pytest>=8,<9" "cocotb>=2.1,<3"
```

**Windows 11 (PowerShell):**

```powershell
cd 0_peakrdl\sw
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install "peakrdl>=1.5,<2" "peakrdl-regblock>=1.3,<2" "peakrdl-python>=4.0,<5" "peakrdl-html>=2.12,<3" "pytest>=8,<9" "cocotb>=2.1,<3"
```

The pip path does not consume `uv.lock`. Prefer `uv sync` when you want the committed versions (`peakrdl` 1.5.0, `peakrdl-regblock` 1.3.1, `peakrdl-python` 4.0.1, `peakrdl-html` 2.12.2, `pytest` 8.4.2, `cocotb` 2.1.0).

### Regenerate PeakRDL outputs

From the repository root:

Regenerate the committed CSR RTL. `--cpuif axi4-lite-flat` matches the discrete `s_axil_*` ports in `hw/rtl/CSR/csr.sv`. This overwrites only the generated files `csr.sv` and `csr_pkg.sv`; leave `csr_wrap.sv` and `csr_top.v` in place.

```bash
cd 0_peakrdl
uv --project sw run peakrdl regblock rdl/csr.rdl -o hw/rtl/CSR --cpuif axi4-lite-flat
```

Optional outputs that are **not committed today**:

```bash
# Python register access layer (creates ./csr/ under sw/)
uv --project sw run peakrdl python rdl/csr.rdl -o sw

# HTML register documentation
uv --project sw run peakrdl html rdl/csr.rdl -o docs/csr_html

# C header, useful later for the Part 2 Vitis walkthrough
uv --project sw run peakrdl c-header rdl/csr.rdl -o docs/csr.h
```

There is no `peakrdl.toml` in the repo; pass options on the command line as shown.

### Host tests and simulation

`pytest` is a declared dev dependency, and `sw/pyproject.toml` sets `testpaths = ["tests"]`. The `sw/tests/` directory is **not in the repository yet**. From the repository root, `uv --project sw run pytest` currently collects **0 tests**.

RTL simulation lives under `hw/sim/` and runs outside Vivado. `hw/sim/axil_master.py` is a reusable cocotb AXI4-Lite master for the flattened `s_axil_*` ports on `csr_top`. `hw/sim/test_csr_top.py` checks reset defaults, every register in `rdl/csr.rdl`, button rising-edge counting, LED outputs, `WSTRB` byte strobes, register isolation, back-to-back PS transactions, mid-run reset, and unmapped offsets.

**Verilator 5.036 or newer** is required for this RTL: PeakRDL-regblock emits SystemVerilog unpacked structs that Icarus Verilog 12 does not compile. The runner still accepts `--sim icarus` if a future Icarus release can build the design. cocotb 2.1 also needs Verilator >= 5.036.

#### Docker (recommended on Windows, macOS, and Linux)

Use Docker when you want one command and no local Verilator install. The image is based on the official [`verilator/verilator:v5.044`](https://hub.docker.com/r/verilator/verilator) tag (Verilator 5.044) and preinstalls the locked `sw/` Python environment into `/opt/venv`, outside the bind-mounted repo. That keeps a Windows `sw/.venv` from colliding with the container.

Install [Docker Desktop](https://docs.docker.com/desktop/) (Windows/macOS) or Docker Engine (Linux). From the repository root:

**Windows 11 (PowerShell):**

```powershell
cd 0_peakrdl
docker build -f hw/sim/Dockerfile -t 0-peakrdl-sim .
docker run --rm -v "${PWD}:/work" 0-peakrdl-sim
```

**Linux / macOS:**

```bash
cd 0_peakrdl
docker build -f hw/sim/Dockerfile -t 0-peakrdl-sim .
docker run --rm -v "$(pwd):/work" 0-peakrdl-sim
```

The default `docker run` executes the full Verilator + cocotb suite. Append runner flags after the image name:

**Windows 11 (PowerShell):**

```powershell
docker run --rm -v "${PWD}:/work" 0-peakrdl-sim --rebuild
docker run --rm -v "${PWD}:/work" 0-peakrdl-sim --waves
docker run --rm -v "${PWD}:/work" 0-peakrdl-sim --testcase test_scratch_read_write_and_wstrb
```

**Linux / macOS:**

```bash
docker run --rm -v "$(pwd):/work" 0-peakrdl-sim --rebuild
docker run --rm -v "$(pwd):/work" 0-peakrdl-sim --waves
docker run --rm -v "$(pwd):/work" 0-peakrdl-sim --testcase test_scratch_read_write_and_wstrb
```

Inside the container, Verilator build products go to `/opt/sim_build` so a host `hw/sim/sim_build/` from a native run is not reused. Waveforms and `hw/sim/results.xml` are written into the mounted repo and stay gitignored.

#### Native Linux / WSL2

If Verilator 5.036+ is already installed, you can run the same suite without Docker. Ubuntu 24.04's `apt` package is 5.020, so build Verilator from source on that release, use WSL2 with a newer Verilator, or use the Docker flow above.

From the repository root:

```bash
cd 0_peakrdl
uv --project sw sync
uv --project sw run python hw/sim/runner.py --sim verilator
```

The runner reuses `hw/sim/sim_build/` by default. Pass `--rebuild` after RTL changes:

```bash
uv --project sw run python hw/sim/runner.py --sim verilator --rebuild
```

Optional flags:

```bash
uv --project sw run python hw/sim/runner.py --sim verilator --waves
uv --project sw run python hw/sim/runner.py --sim verilator --testcase test_scratch_read_write_and_wstrb
```

`SIM=verilator` and `WAVES=1` are also honored. Verilator builds use `--x-initial unique` and `--x-assign unique` so unreset flops show up as test failures. Native build products go to `hw/sim/sim_build/`; the xUnit report is `hw/sim/results.xml`. Both paths are gitignored.

## Running on a PYNQ-Z1 board (once the overlay is added)

**Coming soon (not yet added):** this repository does not yet contain a `.bit`, `.hwh`, overlay package, Jupyter notebook, or board CLI script. The steps below are the agreed board workflow for when those files land.

Clone directly into PYNQ’s Jupyter notebooks directory so the project shows up in JupyterLab at [http://pynq:9090](http://pynq:9090):

```bash
cd /home/xilinx/jupyter_notebooks
git clone https://github.com/thebitstreamllc/0_peakrdl.git 0_peakrdl
```

That creates `/home/xilinx/jupyter_notebooks/0_peakrdl`.

On the PYNQ-Z1, use the board image’s preinstalled environment at `/usr/local/share/pynq-venv`. Do **not** create a new virtualenv on the board, and do **not** run `pip install pynq`. `sw/pyproject.toml` leaves runtime dependencies empty for the same reason.

When CLI verification scripts are added, run them with the board interpreter:

```bash
sudo -E /usr/local/share/pynq-venv/bin/python3 /home/xilinx/jupyter_notebooks/0_peakrdl/<script>.py
```

Replace `<script>.py` with the script path once those files exist. Until then, there is no board script to launch.

## Rebuilding in Vivado 2025.2 (upcoming)

**Coming soon (not yet added):** Vivado Tcl scripts, Digilent PYNQ-Z1 board files, the block design, bitstream, and hardware handoff.

The planned rebuild uses **Vivado 2025.2 Project mode** so Windows and Linux users can run the same batch commands:

- `hw/scripts/create_project.tcl`
- `hw/scripts/bd_system.tcl`
- `hw/scripts/build.tcl`

plus Digilent PYNQ-Z1 board files. After those scripts are in the tree, a typical rebuild will look like:

```bash
vivado -mode batch -source hw/scripts/create_project.tcl
vivado -mode batch -source hw/scripts/bd_system.tcl
vivado -mode batch -source hw/scripts/build.tcl
```

`hw/build/` is the planned Vivado output directory and is intended to stay gitignored. The overlay artifacts (`.bit` + `.hwh`) are planned to live under `overlay/`.

Today the hardware sources you can open in Vivado by hand are the RTL under `hw/rtl/CSR/` and the pin file `hw/constraints/pins.xdc`. A complete project, block design, and bitstream are not in the repository yet.

## License

This project is released under the [MIT License](LICENSE). Copyright (c) 2026 Joey Reed / The Bitstream LLC.
