"""MicroPython on RP2040. Supply the selected board's GPIO mapping, LSB first.
Do not attach this driver while another clock generator owns CLK.
"""
class Host:
    def __init__(self, clk, rst_n, ui, valid, command, wait_us):
        if len(ui)!=8:
            raise ValueError("eight host data pins required")
        self.clk, self.rst_n, self.ui=clk,rst_n,ui
        self.valid, self.command, self.wait=valid,command,wait_us
        self.clk.value(0)
        self.valid.value(0)

    def step(self, qualifier=None, byte=0):
        # Update while low, clock exactly once, then park invalid.
        if not 0 <= byte <= 255 or qualifier not in (None,0,1):
            raise ValueError("invalid bus cycle")
        for i,pin in enumerate(self.ui):
            pin.value((byte>>i)&1)
        self.command.value(int(qualifier==1))
        self.valid.value(int(qualifier is not None))
        self.wait(2)
        self.clk.value(1)
        self.wait(2)
        self.clk.value(0)
        self.wait(2)
        self.valid.value(0)

    def load(self, stream):
        # Use an open binary file of (command flag, byte) records.
        self.rst_n.value(0)
        for _ in range(6):
            self.step()
        self.rst_n.value(1)
        self.step(1,0)  # STOP
        pending = 0
        csr_index = False
        while True:
            record=stream.read(2)
            if not record:
                if pending:
                    raise ValueError("truncated packet")
                break
            if len(record)!=2 or record[0]>1:
                raise ValueError("bad host record")
            cmd,value=record
            if cmd:
                if pending:
                    raise ValueError("interrupted packet")
                csr_index = 0xd8 <= value <= 0xdb
                pending = 2 if csr_index else {2:3,3:6,7:6,12:1}.get(value>>4,0)
                if not pending:
                    raise ValueError("only configuration packets allowed")
            else:
                if not pending:
                    raise ValueError("orphan data")
                if csr_index and pending==2 and not 52<=value<=59:
                    raise ValueError("unsupported descriptor register")
                pending-=1
            self.step(cmd,value)
        self.step()  # commit the last registered write
        self.step(1,16)  # GO, next clock starts cycle zero
        for pin in self.ui:
            pin.value(0)
        self.command.value(0)

def rp2040(clk, rst_n, ui, valid, command):
    from machine import Pin
    from time import sleep_us
    if len(set([clk,rst_n,valid,command]+list(ui)))!=12:
        raise ValueError("use distinct GPIO numbers")
    def out(i):
        return Pin(i,Pin.OUT,value=0)
    return Host(out(clk),out(rst_n),[out(i) for i in ui],out(valid),out(command),sleep_us)
