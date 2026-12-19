"""Phase 1 only. Resize the shared TX buffer and NOR before detailed placement."""
import click
from reader import click_odb


def resize(block):
    inst = block.findInst("fanout4626")
    if inst is None or inst.getMaster().getName() != "sg13cmos5l_buf_1":
        raise RuntimeError("Missing or changed TX fanout buffer")
    nor = block.findInst("_26241_")
    if nor is None or nor.getMaster().getName() != "sg13cmos5l_nor4_1":
        raise RuntimeError("Missing or changed TX NOR")
    # Reject a regenerated name on an unrelated branch.
    def check_connections():
        for name, pin, net in (("fanout4627", "X", "net4627"),
                               ("fanout4626", "A", "net4627"),
                               ("fanout4626", "X", "net4626"),
                               ("fanout4625", "A", "net4626"),
                               ("_26241_", "A", "_14786_"),
                               ("_26241_", "B", "_14788_"),
                               ("_26241_", "C", "_14792_"),
                               ("_26241_", "D", "_14793_"),
                               ("_26241_", "Y", "_14794_")):
            if block.findInst(name).findITerm(pin).getNet().getName() != net:
                raise RuntimeError(f"Changed TX fanout topology at {name}/{pin}")

    check_connections()
    for cell, target in ((inst, "sg13cmos5l_buf_8"), (nor, "sg13cmos5l_nor4_2")):
        master = next((i.getMaster() for i in block.getInsts()
                       if i.getMaster().getName() == target), None)
        if master is None:
            raise RuntimeError(f"Missing {target}")
        cell.swapMaster(master)
        if cell.getMaster().getName() != target:
            raise RuntimeError(f"Resize failed for {cell.getName()}")
        print(f"Verified {cell.getName()} -> {target}")
    check_connections()


@click.command()
@click_odb
def resize_tx(reader):
    resize(reader.block)


if __name__ == "__main__":
    resize_tx()
