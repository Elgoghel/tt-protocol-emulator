"""Stock-macro physical shell only. Exercise every bank through external pins."""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

@cocotb.test()
async def stock_sram(dut):
    dut.ena.value = 1
    dut.rst_n.value = 0
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    cocotb.start_soon(Clock(dut.clk, 16.666, unit="ns").start())

    async def tick(ctrl, data=0):
        dut.ui_in.value = data
        dut.uio_in.value = ctrl
        await FallingEdge(dut.clk)

    for _ in range(6):
        await tick(0)
    dut.rst_n.value = 1
    expected = {}
    for bank in range(4):
        for address in range(512):
            value = ((bank*512+address+1)*0x9e3779b1) & 0xffffffff
            expected[bank,address] = value
            await tick(32 | ((address>>8)<<4) | bank, address & 255)
            for b in value.to_bytes(4,"big"):
                await tick(bank,b)
            await tick(64 | bank)
    for (bank,address), value in reversed(list(expected.items())):
        await tick(32 | ((address>>8)<<4) | bank, address & 255)
        await tick(128 | bank)
        for _ in range(4):
            await tick(224 | bank)
        for ix,byte in enumerate(value.to_bytes(4,"little")):
            await tick(224 | (ix<<2) | bank)
            assert int(dut.uo_out.value) == byte, (bank,address,ix,byte)
    dut._log.info("4 x 512 independent words, 8192 bytes verified")
