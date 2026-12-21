"""Physical-flow guardrails. Run sram_abstract.py separately on the pinned PDK."""
import json
from pathlib import Path

import pytest

from sim.retired import blob
import ast
from decimal import Decimal
import re

# Old algorithm only on the original synthetic string below, never any PDK file.
CELL = "RM_IHPSG13_1P_512x32_c2_bm_bist"
fixture, = [node for node in ast.parse(blob("sram_abstract.py")).body
            if isinstance(node, ast.FunctionDef) and node.name=="bridge_gaps"]
exec(compile(ast.Module([fixture],type_ignores=[]),"historical synthetic test","exec"))
plugin = Path(__file__).resolve().parents[1]/"librelane_plugin_sram_pdn.py"
parser, = [node for node in ast.parse(plugin.read_text()).body
           if isinstance(node,ast.FunctionDef) and node.name=="lvs_json"]
exec(compile(ast.Module([parser],type_ignores=[]),str(plugin),"exec"))

ROOT = Path(__file__).resolve().parents[1]


def test_pdn_and_signoff():
    cfg = json.loads((ROOT/"src/config.json").read_text())
    assert set(cfg["PDN_MACRO_CONNECTIONS"]) == {
        f"sram{i} VPWR VGND {pin} VSS!" for i in range(4) for pin in ("VDD!", "VDDARRAY!")}
    for flag in ("RUN_KLAYOUT_DRC", "RUN_MAGIC_DRC", "RUN_LVS", "RUN_IRDROP_REPORT",
                 "ERROR_ON_PDN_VIOLATIONS", "ERROR_ON_ILLEGAL_OVERLAPS",
                 "ERROR_ON_LVS_ERROR", "ERROR_ON_KLAYOUT_DRC", "RUN_ANTENNA_REPAIR",
                 "RUN_POST_GRT_DESIGN_REPAIR"):
        assert cfg[flag], flag
    # Preserve diagnostics for the SRAM LEF artifacts documented in SIGNOFF_NOTES.
    assert cfg["ERROR_ON_MAGIC_DRC"] is False
    assert not cfg["MAGIC_DRC_USE_GDS"]
    assert cfg["MAX_FANOUT_CONSTRAINT"] == 6
    assert cfg["SIGNOFF_SDC_FILE"] == "dir::signoff.sdc"
    sdc = (ROOT/"src/signoff.sdc").read_text()
    assert "set ::env(MAX_FANOUT_CONSTRAINT) 8" in sdc
    assert "source $::env(FALLBACK_SDC)" in sdc
    archived = json.loads(blob("src/config.json"))
    assert archived["meta"]["flow"] == "SramClassic"
    assert cfg["meta"]["flow"] == "Classic"
    assert not (ROOT/"sram_abstract.py").exists()
    assert "corrected(" not in plugin.read_text()
    # After stripe insertion, before global placement leaves cells off row.
    steps = cfg["meta"]["substituting_steps"]
    assert archived["meta"]["substituting_steps"]["+OpenROAD.GeneratePDN"] == "Project.ExtendPowerStripes"
    assert steps["OpenROAD.GeneratePDN"] == "Project.TilePDN"
    assert steps["+Project.TilePDN"] == "Project.ExtendPowerStripes"
    assert steps["+Project.ExtendPowerStripes"] == "Project.CheckConnectedGrid"
    assert steps["+Odb.RemovePDNObstructions"] == "Project.CheckExtendedGrid"
    inst = cfg["MACROS"][CELL]["instances"]
    assert [inst[f"sram{i}"]["orientation"] for i in range(4)] == ["FS","FS","N","N"]
    assert (round(1000*inst["sram1"]["location"][0]) -
            round(1000*inst["sram0"]["location"][0])) % 11240 == 0


def test_obstruction_scope():
    sample = """  PIN VDD!
    PORT
      LAYER Metal4 ;
        RECT 4.26 0 7.07 38.825 ;
    END
  END VDD!
  PIN VDDARRAY!
    PORT
      LAYER Metal4 ;
        RECT 4.26 45.465 7.07 191.34 ;
    END
  END VDDARRAY!
  OBS
    LAYER Metal3 ;
      RECT 0 39.085 9.62 45.205 ;
    LAYER Metal4 SPACING 0.21 ;
      RECT 0 39.085 9.62 45.205 ;
      RECT 0 51 9.62 60 ;
  END
"""
    fixed, spans = bridge_gaps(sample)
    assert spans == [(4260, 7070)]
    assert fixed == sample.replace("      RECT 0 39.085 9.62 45.205 ;\n      RECT 0 51",
                                    "      RECT 0 39.085 4.26 45.205 ;\n"
                                    "      RECT 7.07 39.085 9.62 45.205 ;\n      RECT 0 51")
    assert bridge_gaps(fixed) == (fixed, [])
    for modified in (sample.replace("VDDARRAY!", "DATA"), sample.replace("7.07 191.34","7.08 191.34")):
        assert bridge_gaps(modified) == (modified, [])


def test_lvs_parser_preserves_errors(tmp_path):
    log = tmp_path/"lvs.netgen.json"
    for pin in ("VDD!", "VDDARRAY!", "VSS!"):
        data = [{"badnets": [["\\"+pin, "other"]], "properties": [1]}]
        valid = json.dumps(data)
        for raw in (valid, valid.replace("\\\\", "\\")):
            log.write_text(raw)
            assert lvs_json(log) == data
    log.write_text(r'["\Unknown"]')
    with pytest.raises(json.JSONDecodeError):
        lvs_json(log)
