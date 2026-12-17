"""Prove a candidate setup-path simplification against the checked-in equations.

This diagnostic deliberately leaves the submitted implementation unchanged.
"""
from pathlib import Path
import subprocess


def main():
    root = Path(__file__).resolve().parents[1]
    rtl = (root/'src/tt_lane.v').read_text()
    shifted = rtl[rtl.index('    wire [31:0] rx_shifted'):rtl.index('    wire tx_bit =')]
    frame = rtl[rtl.index('    wire [31:0] frame_mask'):rtl.index('    reg new_pin_v')]
    directory = root/'build'/'rx_identity'
    directory.mkdir(parents=True, exist_ok=True)
    (directory/'identity.v').write_text("""
module identity(input [31:0] rx_shreg, input [4:0] cfg_frame_bits,
                input cfg_shift_msb_first, sample_bit, output same);
""" + shifted + frame + """
    assign same = frame_rx_guarded == frame_rx;
endmodule
""")
    subprocess.run(['yosys','-p',
                    'read_verilog identity.v; prep -top identity; sat -verify -prove same 1'],
                   cwd=directory,check=True)


if __name__ == '__main__':
    main()
