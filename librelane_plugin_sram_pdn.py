"""
LibreLane plugin: extend the tile's Metal4 power stripes over the IHP SRAM
macro (see odb_stripes.py for what the step does and why).

Based on Ken Pettit's librelane_plugin_prism_pdn.py from
https://github.com/kdp1965/ihp-um-janestreet-prism.

LibreLane loads this file automatically, as it imports any librelane_plugin_*
module from the directory it runs in (the repository root). The "meta" block
in src/config.json runs the step right after OpenROAD.GeneratePDN.
"""
import os
from decimal import Decimal

from librelane.config import Variable
from librelane.steps import Step
from librelane.steps.odb import OdbpyStep

HERE = os.path.dirname(os.path.abspath(__file__))


@Step.factory.register()
class ExtendPowerStripes(OdbpyStep):
    id = "Project.ExtendPowerStripes"
    name = "Extend Power Stripes Over the IHP SRAM"

    config_vars = [
        Variable("EXTEND_STRIPES_LAYER", str, "The tile's vertical single-layer PDN layer, which is also the layer of the IHP SRAM's power columns.", default="Metal4"),
        Variable("EXTEND_STRIPES_CLEARANCE", Decimal, "Spacing kept between a drawn stripe and the tile's signal pins on the stripe layer.", units="µm", default=Decimal("0.24")),
        Variable("EXTEND_STRIPES_PIN_FACE_MARGIN", Decimal, "No rail via stack within this distance of a macro edge that carries pins (the stack would block the pins' escape); 0 leaves pdngen's stacks alone.", units="µm", default=Decimal("3")),
        Variable("EXTEND_STRIPES_SRAM_ARRAY_EVERY_OTHER", bool, "In each bit-cell array of an IHP SRAM, add a VPWR/VGND stripe pair on every other available pair position (the grid's pairs stay; the macro's standard-cell band is left as the grid gives it).", default=False),
    ]

    def get_script_path(self):
        return os.path.join(HERE, "odb_stripes.py")

    def get_command(self):
        cmd = super().get_command() + [
            "--layer", self.config["EXTEND_STRIPES_LAYER"],
            "--clearance", str(self.config["EXTEND_STRIPES_CLEARANCE"]),
            "--pin-face-margin", str(self.config["EXTEND_STRIPES_PIN_FACE_MARGIN"]),
        ]
        if self.config["EXTEND_STRIPES_SRAM_ARRAY_EVERY_OTHER"]:
            cmd += ["--sram-array-every-other"]
        return cmd


# Adapted from Ken Pettit's Apache-2.0 PRISM SramClassic approach.
# Scope the change to the validated 512x32 macro, using an immutable PDK.
import dataclasses
import importlib.util
from pathlib import Path as File

from librelane.common import Path
from librelane.flows import Flow
from librelane.flows.classic import Classic
from librelane.logging import info
from librelane.steps import netgen
from librelane.steps.openroad import OpenROADStep, get_psm_error_count

spec = importlib.util.spec_from_file_location("sram_abstract", os.path.join(HERE, "sram_abstract.py"))
sram = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sram)

# LibreLane 3.1.0rc1 imports json_loadp in its Netgen step. Leave Netgen,
# the comparison itself and the raw report unchanged.
netgen.json_loadp = sram.lvs_json


@Flow.factory.register()
class SramClassic(Classic):
    def run(self, initial_state, **kwargs):
        macros = dict(self.config["MACROS"])
        macro = macros[sram.CELL]
        lef, = macro.lef
        gds, = macro.gds
        fixed, spans = sram.corrected(lef, gds)
        dest = File(self.run_dir) / "verified_lef" / (sram.CELL + ".lef")
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(fixed.encode("ascii"))
        info(f"Verified SRAM LEF and GDS hashes. Opened {len(spans)} empty VPWR gaps.")
        macros[sram.CELL] = dataclasses.replace(macro, lef=[Path(str(dest))])
        self.config = self.config.copy(MACROS=macros)
        if getattr(self, "config_resolved_path", None):
            File(self.config_resolved_path).write_text(self.config.dumps())
        return super().run(initial_state, **kwargs)


@Step.factory.register()
class CheckExtendedGrid(OpenROADStep):
    """Recompute the checker input after the custom grid has been built."""
    id = "Project.CheckExtendedGrid"
    name = "Check both completed SRAM grids"
    outputs = []

    def get_script_path(self):
        return os.path.join(HERE, "check_extended_grid.tcl")

    def run(self, state_in, **kwargs):
        views, metrics = super().run(state_in, **kwargs)
        key = "design__power_grid_violation__count"
        counts = {}
        for net in ("VPWR", "VGND"):
            with open(os.path.join(self.step_dir, net + "-grid-errors.rpt")) as rpt:
                counts[net] = get_psm_error_count(rpt)
            metrics[f"{key}__net:{net}"] = counts[net]
        metrics[key] = sum(counts.values())
        info(f"Power grid after extension: {counts}")
        if metrics[key] or any(a.code in {"PSM-0025", "PSM-0043", "PSM-0069"}
                               for a in self.alerts or []):
            raise RuntimeError("SRAM grid failed after stripe insertion")
        return views, metrics


@Step.factory.register()
class ResizeTxBuffer(OdbpyStep):
    id = "Project.ResizeTxBuffer"
    name = "Resize shared TX fanout before legalization"

    def get_script_path(self):
        return os.path.join(HERE, "odb_resize_tx.py")
