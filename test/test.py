"""Pin-only smoke test for both Tiny Tapeout RTL and gate-level jobs."""
from pathlib import Path
import sys
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from compiler.runtime import packet, configure, write_word
from compiler.table_asm import build_uart_tx_table, build_uart_rx_table


@cocotb.test()
async def uart_loopback(dut):
    dut.ena.value = 1
    dut.rst_n.value = 0
    dut.ui_in.value = 0
    dut.uio_in.value = 1
    cocotb.start_soon(Clock(dut.clk, 16.666, unit="ns").start())
    for _ in range(6):
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1

    async def tick(ui=0, ctl=0):
        dut.ui_in.value = ui
        line = int(dut.uio_out.value[0]) if int(dut.uio_oe.value[0]) else 1
        dut.uio_in.value = ctl | line
        await FallingEdge(dut.clk)
        return int(dut.uo_out.value)

    async def send(pairs):
        for cmd, b in pairs:
            await tick(b,128 | cmd<<6)

    # Only reachable addresses are needed here. The larger single-run
    # fixture overwrites both 512-word memories at each protocol change.
    await tick()
    for lane,table,mask in [(1,build_uart_tx_table(16),4),(2,build_uart_rx_table(16),2)]:
        for a,word in enumerate(table.words):
            if word:
                await send(write_word(lane,a,word))
        await send(configure(lane,mask=mask,drive=lane==1))
    await send(packet(1))
    for byte in (0x00,0xff,0xa5,0x5a,0x01,0x80):
        await send(packet(4,1,bytes([byte])))
        for _ in range(200):
            status=await tick()
            assert status & 0x70 == 0
            if status & 8:
                break
        else:
            raise AssertionError("UART timeout")
        assert await tick(0x52,192) == byte
        assert await tick(0x60,192) == 0x83
