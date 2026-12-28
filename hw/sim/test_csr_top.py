"""Self-checking cocotb tests for ``csr_top``.

The register map comes from ``rdl/csr.rdl``. The wrapper in ``csr_wrap.sv``
synchronizes ``i_button`` through a 3-flop shift register and increments
``STATUS.COUNT`` when ``button_q[2:1] == 2'b01`` (a rising edge on the
delayed samples). ``o_led[3:0]`` is driven from ``CONTROL.LED``. Reset
clears both the CSR block and the wrapper counter / synchronizer.
"""

from __future__ import annotations

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge

from axil_master import AxiLiteMaster

ADDR_TIMESTAMP = 0x00
ADDR_STATUS = 0x04
ADDR_CONTROL = 0x08
ADDR_HOLE = 0x0C
ADDR_SCRATCH = 0x10
ADDR_PAST_MAP = 0x14

TIMESTAMP_RESET = 0x12272026
CLK_PERIOD_NS = 10


def _int(signal) -> int:
    return int(signal.value)


async def _start_clock(dut) -> None:
    Clock(dut.clk, CLK_PERIOD_NS, "ns").start()
    await RisingEdge(dut.clk)


async def _reset(dut, axil: AxiLiteMaster) -> None:
    """Apply the active-high synchronous reset and settle the button synchronizer."""
    axil.idle()
    dut.i_button.value = 0
    dut.rst.value = 1
    await ClockCycles(dut.clk, 5)
    dut.rst.value = 0
    # Three flops in csr_wrap plus a couple of extra cycles so the
    # synchronizer sees a stable low button after reset.
    await ClockCycles(dut.clk, 8)


async def _setup(dut) -> AxiLiteMaster:
    await _start_clock(dut)
    axil = AxiLiteMaster(dut, dut.clk)
    await _reset(dut, axil)
    return axil


async def _pulse_button(dut, high_cycles: int = 4, low_cycles: int = 6) -> None:
    """Drive one clean rising edge on ``i_button`` and wait for the synchronizer."""
    await FallingEdge(dut.clk)
    dut.i_button.value = 1
    await ClockCycles(dut.clk, high_cycles)
    await FallingEdge(dut.clk)
    dut.i_button.value = 0
    await ClockCycles(dut.clk, low_cycles)


@cocotb.test()
async def test_reset_defaults(dut):
    """After reset, registers hold their RDL defaults and LEDs are off."""
    axil = await _setup(dut)

    assert _int(dut.o_led) == 0, f"o_led reset value is {_int(dut.o_led):#x}, expected 0"
    assert await axil.read(ADDR_TIMESTAMP) == TIMESTAMP_RESET
    assert await axil.read(ADDR_STATUS) == 0
    assert await axil.read(ADDR_CONTROL) == 0
    assert await axil.read(ADDR_SCRATCH) == 0


@cocotb.test()
async def test_timestamp_read_only(dut):
    """TIMESTAMP is a constant 0x12272026; software writes must not change it."""
    axil = await _setup(dut)

    assert await axil.read(ADDR_TIMESTAMP) == TIMESTAMP_RESET
    await axil.write(ADDR_TIMESTAMP, 0xA5A5A5A5)
    assert await axil.read(ADDR_TIMESTAMP) == TIMESTAMP_RESET
    await axil.write(ADDR_TIMESTAMP, 0x00000000, strb=0xF)
    assert await axil.read(ADDR_TIMESTAMP) == TIMESTAMP_RESET
    await axil.write(ADDR_TIMESTAMP, 0xFFFFFFFF, strb=0x1)
    assert await axil.read(ADDR_TIMESTAMP) == TIMESTAMP_RESET


@cocotb.test()
async def test_status_counts_rising_edges(dut):
    """STATUS.COUNT increments once per i_button rising edge after synchronization."""
    axil = await _setup(dut)
    assert await axil.read(ADDR_STATUS) == 0

    for expected in range(1, 6):
        await _pulse_button(dut)
        count = await axil.read(ADDR_STATUS)
        assert count == expected, f"COUNT={count} after {expected} rising edges, expected {expected}"


@cocotb.test()
async def test_status_hold_high_does_not_double_count(dut):
    """Holding i_button high after a rising edge must not keep incrementing COUNT."""
    axil = await _setup(dut)

    await FallingEdge(dut.clk)
    dut.i_button.value = 1
    await ClockCycles(dut.clk, 20)
    count_while_held = await axil.read(ADDR_STATUS)
    assert count_while_held == 1, f"COUNT={count_while_held} while button held high, expected 1"

    await ClockCycles(dut.clk, 20)
    count_still_held = await axil.read(ADDR_STATUS)
    assert count_still_held == 1, f"COUNT={count_still_held} after extended hold, expected 1"

    await FallingEdge(dut.clk)
    dut.i_button.value = 0
    await ClockCycles(dut.clk, 8)
    assert await axil.read(ADDR_STATUS) == 1

    await _pulse_button(dut)
    assert await axil.read(ADDR_STATUS) == 2


@cocotb.test()
async def test_status_read_only(dut):
    """Software writes to STATUS must not change COUNT."""
    axil = await _setup(dut)
    await _pulse_button(dut)
    await _pulse_button(dut)
    assert await axil.read(ADDR_STATUS) == 2

    await axil.write(ADDR_STATUS, 0xFFFFFFFF)
    assert await axil.read(ADDR_STATUS) == 2
    await axil.write(ADDR_STATUS, 0x0)
    assert await axil.read(ADDR_STATUS) == 2


@cocotb.test()
async def test_control_led_patterns(dut):
    """CONTROL.LED writes drive o_led[3:0] and read back the stored 4-bit value."""
    axil = await _setup(dut)
    patterns = [0x0, 0x1, 0x2, 0x4, 0x8, 0x5, 0xA, 0xF]

    for pattern in patterns:
        await axil.write(ADDR_CONTROL, pattern)
        await RisingEdge(dut.clk)
        led = _int(dut.o_led)
        readback = await axil.read(ADDR_CONTROL)
        assert led == pattern, f"o_led={led:#x} after writing {pattern:#x}"
        assert readback == pattern, f"CONTROL readback {readback:#x}, expected {pattern:#x}"

    # Unused upper bits are ignored; only LED[3:0] is stored.
    await axil.write(ADDR_CONTROL, 0xFFFFFFF3)
    await RisingEdge(dut.clk)
    assert _int(dut.o_led) == 0x3
    assert await axil.read(ADDR_CONTROL) == 0x3

    # WSTRB without byte 0 leaves the 4-bit field unchanged.
    await axil.write(ADDR_CONTROL, 0x0000000C, strb=0xE)
    await RisingEdge(dut.clk)
    assert _int(dut.o_led) == 0x3
    assert await axil.read(ADDR_CONTROL) == 0x3

    # Partial strobe on byte 0 updates only the implemented LED bits.
    await axil.write(ADDR_CONTROL, 0x000000A9, strb=0x1)
    await RisingEdge(dut.clk)
    assert _int(dut.o_led) == 0x9
    assert await axil.read(ADDR_CONTROL) == 0x9


@cocotb.test()
async def test_scratch_read_write_and_wstrb(dut):
    """SCRATCH.WORD supports full-word writes and PeakRDL-regblock byte strobes."""
    axil = await _setup(dut)

    patterns = [0x00000000, 0xFFFFFFFF, 0xA5A5A5A5, 0x5A5A5A5A, 0x01234567, 0x89ABCDEF]
    for pattern in patterns:
        await axil.write(ADDR_SCRATCH, pattern)
        readback = await axil.read(ADDR_SCRATCH)
        assert readback == pattern, f"SCRATCH={readback:#010x}, expected {pattern:#010x}"

    await axil.write(ADDR_SCRATCH, 0xAABBCCDD)
    assert await axil.read(ADDR_SCRATCH) == 0xAABBCCDD

    await axil.write(ADDR_SCRATCH, 0x11223344, strb=0b0001)
    assert await axil.read(ADDR_SCRATCH) == 0xAABBCC44

    await axil.write(ADDR_SCRATCH, 0x11223344, strb=0b0010)
    assert await axil.read(ADDR_SCRATCH) == 0xAABB3344

    await axil.write(ADDR_SCRATCH, 0x11223344, strb=0b0100)
    assert await axil.read(ADDR_SCRATCH) == 0xAA223344

    await axil.write(ADDR_SCRATCH, 0x11223344, strb=0b1000)
    assert await axil.read(ADDR_SCRATCH) == 0x11223344

    await axil.write(ADDR_SCRATCH, 0xFFFFFFFF, strb=0b0000)
    assert await axil.read(ADDR_SCRATCH) == 0x11223344

    await axil.write(ADDR_SCRATCH, 0x55AA55AA, strb=0b0101)
    assert await axil.read(ADDR_SCRATCH) == 0x11AA33AA


@cocotb.test()
async def test_register_isolation(dut):
    """Writing one register must not disturb the others."""
    axil = await _setup(dut)

    await axil.write(ADDR_SCRATCH, 0xCAFEBABE)
    await axil.write(ADDR_CONTROL, 0xA)
    await _pulse_button(dut)
    await _pulse_button(dut)

    assert await axil.read(ADDR_TIMESTAMP) == TIMESTAMP_RESET
    assert await axil.read(ADDR_STATUS) == 2
    assert await axil.read(ADDR_CONTROL) == 0xA
    assert await axil.read(ADDR_SCRATCH) == 0xCAFEBABE
    assert _int(dut.o_led) == 0xA

    await axil.write(ADDR_TIMESTAMP, 0x11111111)
    await axil.write(ADDR_STATUS, 0x22222222)
    assert await axil.read(ADDR_TIMESTAMP) == TIMESTAMP_RESET
    assert await axil.read(ADDR_STATUS) == 2
    assert await axil.read(ADDR_CONTROL) == 0xA
    assert await axil.read(ADDR_SCRATCH) == 0xCAFEBABE

    await axil.write(ADDR_SCRATCH, 0x0)
    assert await axil.read(ADDR_CONTROL) == 0xA
    assert await axil.read(ADDR_STATUS) == 2
    assert _int(dut.o_led) == 0xA


@cocotb.test()
async def test_back_to_back_transactions(dut):
    """The slave accepts consecutive PS writes and reads without an idle gap requirement."""
    axil = await _setup(dut)

    await axil.write(ADDR_SCRATCH, 0x11111111)
    await axil.write(ADDR_SCRATCH, 0x22222222)
    await axil.write(ADDR_CONTROL, 0x5)
    await axil.write(ADDR_CONTROL, 0xC)
    assert await axil.read(ADDR_SCRATCH) == 0x22222222
    assert await axil.read(ADDR_CONTROL) == 0xC
    assert await axil.read(ADDR_TIMESTAMP) == TIMESTAMP_RESET
    assert await axil.read(ADDR_STATUS) == 0
    assert await axil.read(ADDR_SCRATCH) == 0x22222222
    assert _int(dut.o_led) == 0xC


@cocotb.test()
async def test_mid_run_reset(dut):
    """A mid-run reset clears COUNT, LED, SCRATCH, and o_led; TIMESTAMP stays constant."""
    axil = await _setup(dut)

    await _pulse_button(dut)
    await _pulse_button(dut)
    await axil.write(ADDR_CONTROL, 0xA)
    await axil.write(ADDR_SCRATCH, 0xCAFEBABE)
    assert await axil.read(ADDR_STATUS) == 2
    assert await axil.read(ADDR_CONTROL) == 0xA
    assert await axil.read(ADDR_SCRATCH) == 0xCAFEBABE
    assert _int(dut.o_led) == 0xA

    await _reset(dut, axil)

    assert await axil.read(ADDR_STATUS) == 0
    assert await axil.read(ADDR_CONTROL) == 0
    assert await axil.read(ADDR_SCRATCH) == 0
    assert _int(dut.o_led) == 0
    assert await axil.read(ADDR_TIMESTAMP) == TIMESTAMP_RESET


@cocotb.test()
async def test_unmapped_offsets(dut):
    """Unmapped offsets complete with OKAY and read back 0 without disturbing mapped registers.

    PeakRDL-regblock was generated without ``--err-if-bad-addr``, so holes such as
    0x0C and addresses past the map such as 0x14 return OKAY / 0 rather than SLVERR.
    """
    axil = await _setup(dut)

    await axil.write(ADDR_SCRATCH, 0xA5A55A5A)
    await axil.write(ADDR_CONTROL, 0x5)

    assert await axil.read(ADDR_HOLE) == 0
    await axil.write(ADDR_HOLE, 0xFFFFFFFF)
    assert await axil.read(ADDR_HOLE) == 0

    assert await axil.read(ADDR_PAST_MAP) == 0
    await axil.write(ADDR_PAST_MAP, 0x12345678)
    assert await axil.read(ADDR_PAST_MAP) == 0

    assert await axil.read(ADDR_SCRATCH) == 0xA5A55A5A
    assert await axil.read(ADDR_CONTROL) == 0x5
    assert await axil.read(ADDR_STATUS) == 0
    assert await axil.read(ADDR_TIMESTAMP) == TIMESTAMP_RESET
    assert _int(dut.o_led) == 0x5
