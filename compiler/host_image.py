"""Create stopped-state packets for host/rp2040.py, independent of OS GPIO APIs."""
from compiler.protocols.edge_clock import controller_bus
from compiler.protocols.stride import i2c_target, spi_target, uart_pair
from compiler.runtime import write_word


def image(name):
    if name=="target":
        packets=i2c_target(0x5b)
    elif name.startswith("spi"):
        packets=spi_target(int(name[3:]))
    elif name in ("read","write"):
        packets=controller_bus(400000,name=="read",direct=True)
    elif name=="uart":
        packets=uart_pair(115200)
    else:
        raise ValueError(name)
    if packets[0]==(1,0):
        packets=packets[1:]
    # Clear stale unspecified addresses on all four banks first.
    clear=[pair for key in range(512) for pair in write_word(15,key,0)]
    return b"".join(bytes(pair) for pair in clear+packets)


if __name__=="__main__":
    import sys
    from pathlib import Path
    Path(sys.argv[2]).write_bytes(image(sys.argv[1]))
