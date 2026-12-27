"""Reusable cocotb AXI4-Lite master for flattened ``s_axil_*`` ports.

This driver emulates Processing System (PS) register transactions against the
PeakRDL-regblock slave in ``csr_top``. It handles independent AW/W handshakes,
the B response, AR/R reads, WSTRB byte strobes, and checks that BRESP/RRESP
are OKAY (2'b00).
"""

from __future__ import annotations

from cocotb.triggers import FallingEdge, RisingEdge


AXI_OKAY = 0b00


class AxiLiteMaster:
    """AXI4-Lite master bound to a cocotb DUT with flattened ``s_axil_*`` ports."""

    def __init__(self, dut, clk, timeout_cycles: int = 100) -> None:
        self.dut = dut
        self.clk = clk
        self.timeout_cycles = timeout_cycles

    def idle(self) -> None:
        """Drive the master side of the bus to a known idle state."""
        self.dut.s_axil_awvalid.value = 0
        self.dut.s_axil_awaddr.value = 0
        self.dut.s_axil_awprot.value = 0
        self.dut.s_axil_wvalid.value = 0
        self.dut.s_axil_wdata.value = 0
        self.dut.s_axil_wstrb.value = 0
        self.dut.s_axil_bready.value = 0
        self.dut.s_axil_arvalid.value = 0
        self.dut.s_axil_araddr.value = 0
        self.dut.s_axil_arprot.value = 0
        self.dut.s_axil_rready.value = 0

    async def write(self, addr: int, data: int, strb: int = 0xF) -> None:
        """Issue one AXI4-Lite write and require BRESP == OKAY."""
        dut = self.dut
        await FallingEdge(self.clk)
        dut.s_axil_awaddr.value = addr & 0x1F
        dut.s_axil_awprot.value = 0
        dut.s_axil_awvalid.value = 1
        dut.s_axil_wdata.value = data & 0xFFFFFFFF
        dut.s_axil_wstrb.value = strb & 0xF
        dut.s_axil_wvalid.value = 1
        dut.s_axil_bready.value = 1

        aw_done = False
        w_done = False
        for _ in range(self.timeout_cycles):
            await RisingEdge(self.clk)
            if (not aw_done) and int(dut.s_axil_awvalid.value) and int(dut.s_axil_awready.value):
                aw_done = True
            if (not w_done) and int(dut.s_axil_wvalid.value) and int(dut.s_axil_wready.value):
                w_done = True
            await FallingEdge(self.clk)
            if aw_done:
                dut.s_axil_awvalid.value = 0
            if w_done:
                dut.s_axil_wvalid.value = 0
            if aw_done and w_done:
                break
        else:
            raise TimeoutError(f"AXI write address/data handshake timed out at 0x{addr:02X}")

        bresp = None
        for _ in range(self.timeout_cycles):
            await RisingEdge(self.clk)
            if int(dut.s_axil_bvalid.value) and int(dut.s_axil_bready.value):
                bresp = int(dut.s_axil_bresp.value)
                break
        else:
            raise TimeoutError(f"AXI write response timed out at 0x{addr:02X}")

        await FallingEdge(self.clk)
        dut.s_axil_bready.value = 0
        dut.s_axil_awvalid.value = 0
        dut.s_axil_wvalid.value = 0

        if bresp != AXI_OKAY:
            raise AssertionError(
                f"AXI write to 0x{addr:02X} returned BRESP={bresp:#04b}, expected OKAY"
            )

    async def read(self, addr: int) -> int:
        """Issue one AXI4-Lite read, require RRESP == OKAY, and return RDATA."""
        dut = self.dut
        await FallingEdge(self.clk)
        dut.s_axil_araddr.value = addr & 0x1F
        dut.s_axil_arprot.value = 0
        dut.s_axil_arvalid.value = 1
        dut.s_axil_rready.value = 1

        ar_done = False
        for _ in range(self.timeout_cycles):
            await RisingEdge(self.clk)
            if int(dut.s_axil_arvalid.value) and int(dut.s_axil_arready.value):
                ar_done = True
                break
        else:
            raise TimeoutError(f"AXI read address handshake timed out at 0x{addr:02X}")

        await FallingEdge(self.clk)
        dut.s_axil_arvalid.value = 0

        rdata = None
        rresp = None
        for _ in range(self.timeout_cycles):
            await RisingEdge(self.clk)
            if int(dut.s_axil_rvalid.value) and int(dut.s_axil_rready.value):
                rdata = int(dut.s_axil_rdata.value)
                rresp = int(dut.s_axil_rresp.value)
                break
        else:
            raise TimeoutError(f"AXI read data timed out at 0x{addr:02X}")

        await FallingEdge(self.clk)
        dut.s_axil_rready.value = 0

        if rresp != AXI_OKAY:
            raise AssertionError(
                f"AXI read from 0x{addr:02X} returned RRESP={rresp:#04b}, expected OKAY"
            )
        return rdata
