# PeakRDL AXI-Lite CSR demo for PYNQ-Z1

This repository is **Part 1** of *The Bitstream* PeakRDL AXI-Lite CSR series on the Digilent **PYNQ-Z1** (`xc7z020clg400-1`). A single SystemRDL file, [`rdl/csr.rdl`](rdl/csr.rdl), is the source of truth for the control/status register (CSR) block. PeakRDL generates the AXI4-Lite RTL from that file; a small hand-written wrapper then connects the CSRs to a PYNQ-Z1 button and four LEDs.

Python/PYNQ verification on the board is the software path for this part. A companion **Vitis bare-metal C** walkthrough is planned for **Part 2**.

- Website: [thebitstream.me](https://thebitstream.me)
- YouTube: [@thebitstream-me](https://www.youtube.com/channel/UCg24IUL5LiCnN6dJ6SBrzbA)

## Current status

This repository includes the SystemRDL source, generated CSR RTL, board pin constraints, laptop Python environment, Vivado 2025.2 project Tcl under [`hw/scripts/`](hw/scripts/), the PYNQ overlay [`overlay/current.xsa`](overlay/current.xsa), and the board notebook [`notebooks/00_peakrdl.ipynb`](notebooks/00_peakrdl.ipynb).

[`overlay/current.xsa`](overlay/current.xsa) is a Vivado 2025.2 hardware platform for the PYNQ-Z1. It packages the bitstream and hardware handoff. It loads directly on PYNQ 3.0+ with `pynq.Overlay`, and the CSR block is reachable with `pynq.MMIO`.

You can load the overlay on a PYNQ-Z1, run the notebook, inspect the register map, regenerate PeakRDL outputs, and recreate the Vivado project in `hw/build/`. Start with [Quickstart](#quickstart).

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

In [`overlay/current.xsa`](overlay/current.xsa), `csr_top_0` is mapped at `0x40000000`–`0x4000007F` on the PS `M_AXI_GP0` port.

There is no `peakrdl.toml` and no regeneration script in the tree. Use the PeakRDL CLI commands in [Quickstart](#quickstart).

## Repository layout

Current files:

```text
.
├── LICENSE
├── README.md
├── .gitattributes          # LF text; *.bit / *.bin treated as binary
├── .gitignore              # ignores .venv/, caches, and Vivado artifacts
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
│   └── scripts/
│       ├── create_project.tcl  # Vivado 2025.2 project recreation
│       └── main_bd.tcl         # PS7 + SmartConnect block design
├── overlay/
│   └── current.xsa         # PYNQ 3.0+ overlay: bitstream + hardware handoff
├── notebooks/
│   └── 00_peakrdl.ipynb    # PYNQ Overlay + MMIO board walkthrough
└── sw/
    ├── pyproject.toml      # bitstream-csr-demo; PeakRDL in the dev group
    └── uv.lock             # committed lockfile for cross-platform reproducibility
```

Generated Python register-access code, HTML docs, and C headers are **not committed**; you can produce them locally with PeakRDL after installing the `sw/` environment.

`hw/build/` is generated Vivado output. It is gitignored and can be recreated with [`hw/scripts/create_project.tcl`](hw/scripts/create_project.tcl).

`.gitignore` ignores Python virtualenvs and caches (`.venv/`, `__pycache__/`, `*.py[cod]`, `*.egg-info/`), Vivado project output (`hw/build/`), and Vivado launch artifacts (`vivado*.log`, `vivado*.jou`, `vivado*.str`, `.Xil/`, and related webtalk files). `sw/uv.lock` is committed.

## Quickstart

Pick the path that matches what you want to do. Windows 11 PowerShell and Linux/macOS commands are listed separately where the shell syntax differs.

### Run on a PYNQ-Z1 board

This repository has [`overlay/current.xsa`](overlay/current.xsa) and [`notebooks/00_peakrdl.ipynb`](notebooks/00_peakrdl.ipynb). Use a PYNQ 3.0 or newer image.

Clone the repository into PYNQ’s Jupyter notebooks directory so the project shows up in JupyterLab at [http://pynq:9090](http://pynq:9090):

```bash
cd /home/xilinx/jupyter_notebooks
git clone https://github.com/thebitstreamllc/0_peakrdl.git 0_peakrdl
```

That creates `/home/xilinx/jupyter_notebooks/0_peakrdl`. Use `/usr/local/share/pynq-venv`. Do **not** create a new virtualenv on the board, and do **not** run `pip install pynq`.

The notebook currently loads the overlay from `/home/xilinx/current.xsa`. Copy the committed overlay into that path before running it:

```bash
cp /home/xilinx/jupyter_notebooks/0_peakrdl/overlay/current.xsa /home/xilinx/current.xsa
```

Then open `0_peakrdl/notebooks/00_peakrdl.ipynb` in JupyterLab and run the cells. The notebook:

1. Imports `Overlay` and `MMIO` from `pynq`
2. Loads `Overlay("/home/xilinx/current.xsa")`
3. Maps the CSR block with `MMIO(0x4000_0000, 1024)`
4. Reads `TIMESTAMP` at `0x00` (expected `12272026`)
5. Reads and writes `SCRATCH` at `0x10`
6. Toggles LED0–LED3 through `CONTROL` at `0x08`
7. Reads the button rising-edge count from `STATUS` at `0x04`

### Generate PeakRDL RTL with native `uv`

Python **3.10 or newer** is required. Install uv from [docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/). The same commands work on Windows 11 PowerShell and Linux/macOS. From the repository root:

```bash
uv --project sw sync
uv --project sw run peakrdl --version
uv --project sw run peakrdl regblock rdl/csr.rdl -o hw/rtl/CSR --cpuif axi4-lite-flat
```

`uv --project sw sync` uses the committed `sw/uv.lock`. `.venv/` is gitignored. `--cpuif axi4-lite-flat` regenerates only `hw/rtl/CSR/csr.sv` and `csr_pkg.sv`; leave `csr_wrap.sv` and `csr_top.v` in place.

Optional outputs that are **not committed today**:

```bash
uv --project sw run peakrdl python rdl/csr.rdl -o sw
uv --project sw run peakrdl html rdl/csr.rdl -o docs/csr_html
uv --project sw run peakrdl c-header rdl/csr.rdl -o docs/csr.h
```

There is no `peakrdl.toml` in the repo; pass options on the command line as shown.

## Running on a PYNQ-Z1 board

[`overlay/current.xsa`](overlay/current.xsa) loads on PYNQ 3.0+ with `Overlay`, and the CSR registers are accessed with `MMIO`. [`notebooks/00_peakrdl.ipynb`](notebooks/00_peakrdl.ipynb) is the board walkthrough for that path.

Clone the repository into PYNQ’s Jupyter notebooks directory so the project shows up in JupyterLab at [http://pynq:9090](http://pynq:9090):

```bash
cd /home/xilinx/jupyter_notebooks
git clone https://github.com/thebitstreamllc/0_peakrdl.git 0_peakrdl
cp /home/xilinx/jupyter_notebooks/0_peakrdl/overlay/current.xsa /home/xilinx/current.xsa
```

That creates `/home/xilinx/jupyter_notebooks/0_peakrdl` and places the overlay where the notebook currently loads it.

On the PYNQ-Z1, use the board image’s preinstalled environment at `/usr/local/share/pynq-venv`. Do **not** create a new virtualenv on the board, and do **not** run `pip install pynq`. `sw/pyproject.toml` leaves runtime dependencies empty for the same reason.

Open `notebooks/00_peakrdl.ipynb` and run the cells in order. There is no separate board CLI script in the repository.

## Rebuilding in Vivado 2025.2

[`hw/scripts/create_project.tcl`](hw/scripts/create_project.tcl) recreates the PYNQ-Z1 project in **Vivado 2025.2 Project mode**. It resolves paths from the script directory, adds [`hw/rtl/`](hw/rtl/) and [`hw/constraints/pins.xdc`](hw/constraints/pins.xdc) with `add_files -norecurse`, then sources [`hw/scripts/main_bd.tcl`](hw/scripts/main_bd.tcl) to build the PS7 + SmartConnect block design.

The default output is `hw/build/peakrdl_pynq_z1/` (`hw/build/peakrdl_pynq_z1/peakrdl_pynq_z1.xpr`). `hw/build/` is gitignored and regenerable. RTL and constraints stay **in place**: regenerating PeakRDL outputs or editing the wrapper, top, or pin file updates the open project directly.

Put Vivado 2025.2 on `PATH` first. On Linux, source `<Vivado>/2025.2/Vivado/settings64.sh`. On Windows, open the Vivado 2025.2 Tcl shell or run `settings64.bat`. Run the commands below from the repository root.

### Batch CLI

Linux Bash, Windows PowerShell, and Windows cmd all accept the same batch invocation:

```bash
vivado -mode batch -source hw/scripts/create_project.tcl
```

Optional overrides go after `-tclargs`. The script accepts `--project_name`, `--build_dir`, and `--board_repo`.

**Linux / macOS (Bash):**

```bash
vivado -mode batch -source hw/scripts/create_project.tcl -tclargs --project_name peakrdl_pynq_z1 --build_dir hw/build --board_repo /path/to/board_files
```

**Windows 11 (PowerShell or cmd):**

```powershell
vivado -mode batch -source hw/scripts/create_project.tcl -tclargs --project_name peakrdl_pynq_z1 --build_dir hw/build --board_repo "C:\path\to\board_files"
```

Vivado writes `vivado.log`, `vivado.jou`, `vivado*.str`, and `.Xil/` in the working directory. `.gitignore` already covers those files, so `git status` stays clean after a repo-root run. To skip the journal and log:

```bash
vivado -mode batch -nojournal -nolog -source hw/scripts/create_project.tcl
```

### GUI

1. Open Vivado 2025.2.
2. In the Tcl Console, `cd` to the repository root and run `source hw/scripts/create_project.tcl`. You can also `source` the script by path from any working directory; it locates `hw/rtl/` and `hw/constraints/` from its own location.
3. After generation, open `hw/build/peakrdl_pynq_z1/peakrdl_pynq_z1.xpr`.

### Digilent PYNQ-Z1 board files

The script looks for board part `www.digilentinc.com:pynq-z1:part0:1.0`. When that board part is installed, the project uses it. When it is absent, the script continues with `-part xc7z020clg400-1` and prints a warning. Pass `--board_repo` to point at a Digilent board-file repository:

```bash
vivado -mode batch -source hw/scripts/create_project.tcl -tclargs --board_repo /path/to/board_files
```

### Bitstream and Export Hardware

`create_project.tcl` stops after the project, block design, and HDL wrapper are in place. Open the generated `.xpr`, run synthesis and implementation, then **Generate Bitstream**. Use **File → Export → Export Hardware**, include the bitstream, and write an `.xsa`. That hardware platform is the same kind of PYNQ 3.0+ overlay as the committed [`overlay/current.xsa`](overlay/current.xsa).

## License

This project is released under the [MIT License](LICENSE). Copyright (c) 2026 Joey Reed / The Bitstream LLC.
