"""Reusable cocotb AXI4-Lite master for flattened ``s_axil_*`` ports.

This driver emulates Processing System (PS) register transactions against the
PeakRDL-regblock slave in ``csr_top``. It handles independent AW/W handshakes,
the B response, AR/R reads, WSTRB byte strobes, and checks that BRESP/RRESP
are OKAY (2'b00). Address masks are derived from the DUT port widths so the
same master can be reused on larger register maps.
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

    @staticmethod
    def _port_width(signal) -> int:
        width = len(signal)
        if width <= 0:
            raise ValueError("AXI address port width must be positive")
        return width

    def _checked_addr(self, addr: int, signal, channel: str) -> int:
        width = self._port_width(signal)
        mask = (1 << width) - 1
        if addr < 0 or addr > mask:
            raise ValueError(
                f"AXI {channel} address 0x{addr:X} does not fit in {width}-bit "
                f"{signal._name if hasattr(signal, '_name') else channel}"
            )
        return addr & mask

    async def write(self, addr: int, data: int, strb: int = 0xF) -> None:
        """Issue one AXI4-Lite write and require BRESP == OKAY."""
        dut = self.dut
        awaddr = self._checked_addr(addr, dut.s_axil_awaddr, "write")

        await FallingEdge(self.clk)
        dut.s_axil_awaddr.value = awaddr
        dut.s_axil_awprot.value = 0
        dut.s_axil_awvalid.value = 1
        dut.s_axil_wdata.value = data & 0xFFFFFFFF
        dut.s_axil_wstrb.value = strb & 0xF
        dut.s_axil_wvalid.value = 1
        dut.s_axil_bready.value = 1

        aw_done = False
        w_done = False
        bresp = None
        for _ in range(self.timeout_cycles):
            await RisingEdge(self.clk)
            if (not aw_done) and int(dut.s_axil_awvalid.value) and int(dut.s_axil_awready.value):
                aw_done = True
            if (not w_done) and int(dut.s_axil_wvalid.value) and int(dut.s_axil_wready.value):
                w_done = True
            # Capture BVALID even when it asserts on the same cycle as AW/W completion.
            if aw_done and w_done and int(dut.s_axil_bvalid.value) and int(dut.s_axil_bready.value):
                bresp = int(dut.s_axil_bresp.value)

            await FallingEdge(self.clk)
            if aw_done:
                dut.s_axil_awvalid.value = 0
            if w_done:
                dut.s_axil_wvalid.value = 0
            if bresp is not None:
                dut.s_axil_bready.value = 0
                break
        else:
            if not (aw_done and w_done):
                raise TimeoutError(f"AXI write address/data handshake timed out at 0x{addr:02X}")
            raise TimeoutError(f"AXI write response timed out at 0x{addr:02X}")

        dut.s_axil_awvalid.value = 0
        dut.s_axil_wvalid.value = 0
        dut.s_axil_bready.value = 0

        if bresp != AXI_OKAY:
            raise AssertionError(
                f"AXI write to 0x{addr:02X} returned BRESP={bresp:#04b}, expected OKAY"
            )

    async def read(self, addr: int) -> int:
        """Issue one AXI4-Lite read, require RRESP == OKAY, and return RDATA."""
        dut = self.dut
        araddr = self._checked_addr(addr, dut.s_axil_araddr, "read")

        await FallingEdge(self.clk)
        dut.s_axil_araddr.value = araddr
        dut.s_axil_arprot.value = 0
        dut.s_axil_arvalid.value = 1
        dut.s_axil_rready.value = 1

        ar_done = False
        rdata = None
        rresp = None
        for _ in range(self.timeout_cycles):
            await RisingEdge(self.clk)
            if (not ar_done) and int(dut.s_axil_arvalid.value) and int(dut.s_axil_arready.value):
                ar_done = True
            # Capture RVALID even when it asserts on the same cycle as ARREADY.
            if ar_done and int(dut.s_axil_rvalid.value) and int(dut.s_axil_rready.value):
                rdata = int(dut.s_axil_rdata.value)
                rresp = int(dut.s_axil_rresp.value)

            await FallingEdge(self.clk)
            if ar_done:
                dut.s_axil_arvalid.value = 0
            if rresp is not None:
                dut.s_axil_rready.value = 0
                break
        else:
            if not ar_done:
                raise TimeoutError(f"AXI read address handshake timed out at 0x{addr:02X}")
            raise TimeoutError(f"AXI read data timed out at 0x{addr:02X}")

        dut.s_axil_arvalid.value = 0
        dut.s_axil_rready.value = 0

        if rresp != AXI_OKAY:
            raise AssertionError(
                f"AXI read from 0x{addr:02X} returned RRESP={rresp:#04b}, expected OKAY"
            )
        return rdata
