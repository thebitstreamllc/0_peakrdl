# syntax=docker/dockerfile:1
# Unified non-Vivado development image for the PYNQ-Z1 PeakRDL CSR demo.
# Build from the repository root:
#   docker build -t 0-peakrdl .

FROM verilator/verilator:v5.044

# The upstream image entrypoint wraps the Verilator binary. Clear it so this
# image can run PeakRDL, pytest, cocotb, or an interactive shell.
ENTRYPOINT []

USER root

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        g++ \
        make \
        python3 \
        python3-dev \
        python3-venv \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /uvx /usr/local/bin/

# Keep the Python environment and Verilator build tree off the bind-mounted
# repo so a Windows sw/.venv or a host sim_build cannot collide with the
# container, and so docker run starts without reinstalling packages.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    SIM_BUILD_DIR=/opt/sim_build \
    PATH="/opt/venv/bin:/usr/local/bin:${PATH}"

WORKDIR /work

COPY sw/pyproject.toml sw/uv.lock /work/sw/
COPY sw/csr_demo /work/sw/csr_demo

RUN uv --project sw sync --frozen \
    && verilator --version \
    && python -c "import cocotb; print('cocotb', cocotb.__version__)" \
    && peakrdl --version \
    && pytest --version

# Default action is the self-checking Verilator + cocotb regression.
# Override CMD to run PeakRDL, pytest, or bash.
CMD ["python", "hw/sim/runner.py", "--sim", "verilator"]
