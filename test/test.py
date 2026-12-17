"""Cocotb smoke test for the Tiny Tapeout top.

Pushes six bytes through the host TX port and checks that each byte arrives on
the host RX port over the internal UART loopback, with the error flag low.
The exhaustive RTL checks live in test/tb_slice2.v (iverilog/vvp).
"""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge


@cocotb.test()
async def uart_loopback(dut):
    """Six-byte UART loopback through ui_in/uo_out and the uio handshake."""
    cocotb.start_soon(Clock(dut.clk, 16.666, units="ns").start())

    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 1  # bus pull-up
    dut.rst_n.value = 0
    for _ in range(5):
        await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    for _ in range(5):
        await RisingEdge(dut.clk)

    for byte in (0x00, 0xFF, 0xA5, 0x5A, 0x01, 0x80):
        wait = 0
        while ((dut.uio_out.value.integer >> 5) & 1) == 0:
            await RisingEdge(dut.clk)
            wait += 1
            assert wait < 5000, "timeout waiting for TX ready"

        dut.ui_in.value = byte
        dut.uio_in.value = 0x81  # TX push + bus pull-up
        await RisingEdge(dut.clk)
        dut.uio_in.value = 0x01

        wait = 0
        while ((dut.uio_out.value.integer >> 4) & 1) == 0:
            await RisingEdge(dut.clk)
            wait += 1
            assert wait < 5000, "timeout waiting for RX valid"

        assert dut.uo_out.value.integer == byte, (
            f"expected {byte:02x}, got {dut.uo_out.value.integer:02x}"
        )
        assert ((dut.uio_out.value.integer >> 3) & 1) == 0, "error flag set"

        dut.uio_in.value = 0x41  # RX pop + bus pull-up
        await RisingEdge(dut.clk)
        dut.uio_in.value = 0x01
