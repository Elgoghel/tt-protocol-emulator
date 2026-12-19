"""Phase 1 only. Resize the shared TX buffer before detailed placement."""
import click
from reader import click_odb


def resize(block):
    inst = block.findInst("fanout4626")
    if inst is None or inst.getMaster().getName() != "sg13cmos5l_buf_1":
        raise RuntimeError("Missing or changed TX fanout buffer")
    # Reject a regenerated name on an unrelated branch.
    def check_connections():
        for name, pin, net in (("fanout4627", "X", "net4627"),
                               ("fanout4626", "A", "net4627"),
                               ("fanout4626", "X", "net4626"),
                               ("fanout4625", "A", "net4626")):
            if block.findInst(name).findITerm(pin).getNet().getName() != net:
                raise RuntimeError(f"Changed TX fanout topology at {name}/{pin}")

    check_connections()
    target = "sg13cmos5l_buf_8"
    master = next((i.getMaster() for i in block.getInsts()
                   if i.getMaster().getName() == target), None)
    if master is None:
        raise RuntimeError(f"Missing {target}")
    inst.swapMaster(master)
    if inst.getMaster().getName() != target:
        raise RuntimeError("TX buffer resize failed")
    check_connections()
    print(f"Verified {inst.getName()} -> {target} between fanout4627 and fanout4625")


@click.command()
@click_odb
def resize_tx(reader):
    resize(reader.block)


if __name__ == "__main__":
    resize_tx()
