"""
LibreLane plugin: extend the tile's Metal4 power stripes over the IHP SRAM
macro (see odb_stripes.py for what the step does and why).

Based on Ken Pettit's librelane_plugin_prism_pdn.py from
https://github.com/kdp1965/ihp-um-janestreet-prism.

LibreLane loads this file automatically, as it imports any librelane_plugin_*
module from the directory it runs in (the repository root). The "meta" block
in src/config.json runs the step right after Project.TilePDN.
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


# Preserve the Netgen report and repair only invalid JSON supply escapes.
import json
from pathlib import Path
from librelane.logging import info
from librelane.steps import netgen
from librelane.steps.openroad import OpenROADStep, GeneratePDN, get_psm_error_count
from hashlib import sha256

def lvs_json(path):
    """Accept Netgen's invalid single slash on IHP supply names only.

    Retain the actual backslash, all properties, mismatches and the raw report.
    """
    import re
    raw = Path(str(path)).read_text(encoding="utf-8")
    try:
        return json.loads(raw, parse_float=Decimal)
    except json.JSONDecodeError:
        fixed = re.sub(r'(?<!\\)\\(?=V(?:DDARRAY|DD|SS)!)', r'\\\\', raw)
        return json.loads(fixed, parse_float=Decimal)


netgen.json_loadp = lvs_json


@Step.factory.register()
class TilePDN(GeneratePDN):
    """First part of PDN construction. Read-only audit of actual macro inputs."""
    id = "Project.TilePDN"

    def get_script_path(self):
        return os.path.join(HERE, "tile_pdn.tcl")

    def run(self, state_in, **kwargs):
        macro = self.config["MACROS"]["RM_IHPSG13_1P_512x32_c2_bm_bist"]
        for kind, paths, expected in [
            ("LEF", macro.lef, "6e483caff960deaeb97e69a205bbb811b94b4aba15d27d48658e9d5248733cfd"),
            ("GDS", macro.gds, "c0da50c3e63190f49776e0f5127ae241500605f2f6c9cf6000b625a0772560d1"),
        ]:
            path, = paths
            digest = sha256(Path(str(path)).read_bytes()).hexdigest()
            print(f"Stock {kind} SHA256 {digest} {path}", flush=True)
            if digest != expected:
                raise RuntimeError(f"Unexpected stock {kind} hash {digest}")
        return super().run(state_in, **kwargs)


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
class CheckConnectedGrid(CheckExtendedGrid):
    """First connectivity test, before removing PDN obstructions."""
    id = "Project.CheckConnectedGrid"
    name = "Verify connected SRAM and standard cell power rails"
