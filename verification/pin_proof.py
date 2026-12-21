"""Prove pin effects on an instrumented build copy, leaving src immutable."""
from pathlib import Path
import subprocess
from hashlib import sha256

CHECK = """
    // Prove the encoded pin command at the retirement boundary, including CAM hits.
    always @(posedge clk) if (past_valid && $past(rst_n && run && retire)) begin
        case ($past(action[25:23]))
            0: assert({pin_z,pin_out} == $past({pin_z,pin_out}));
            1: assert(!pin_z && pin_out == 0);
            2: assert(!pin_z && pin_out == 1);
            3: assert(!pin_z && pin_out == $past(tx_bit));
            4: assert(pin_z);
            5: assert(!pin_z && pin_out == !$past(pin_v && !pin_z));
            6: assert(!pin_z && pin_out == $past(crc[15]));
            7: assert(pin_z == $past(tx_bit) && !pin_out);
        endcase
        if (run && cfg_drive && !cfg_oracle_mode) assert(pin_oe == !pin_z);
        cover(pin_oe && pin_out && $past(action[25:23]) == 2);
    end
"""


def prove():
    d=Path('build/pin-proof')
    d.mkdir(parents=True,exist_ok=True)
    raw=Path('src/tt_lane.v').read_bytes().replace(b'\r\n',b'\n')
    import json
    assert sha256(raw).hexdigest()==json.loads(Path('docs/FROZEN_SILICON_MANIFEST.json').read_bytes())['src_files']['src/tt_lane.v']
    assert raw.count(b'endmodule')==1
    (d/'tt_lane.v').write_bytes(raw.replace(b'endmodule',CHECK.encode()+b'endmodule'))
    s=Path('formal/lane_formal.sby').read_text().replace('../src/tt_lane.v','tt_lane.v')
    (d/'semantic.sby').write_text(s)
    subprocess.run(['sby','-f','semantic.sby','prove','cover'],cwd=d,check=True)


if __name__=='__main__':
    prove()
