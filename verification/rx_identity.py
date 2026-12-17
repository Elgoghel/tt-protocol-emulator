"""Compare Slice 6B and current lanes including valid forwarding and RX writes."""
from pathlib import Path
import subprocess

BASE = '616d8cd983f02ce4e06297632ec84268788c7809'


def main():
    root = Path(__file__).resolve().parents[1]
    d = root/'build'/'rx_identity'
    d.mkdir(parents=True, exist_ok=True)
    old = subprocess.check_output(['git','show',BASE+':src/tt_lane.v'], cwd=root).decode()
    new = (root/'src/tt_lane.v').read_text()
    # Preserve all public ports. Do not require equality of a private byte
    # when commit_valid is false. Its consumers must still compare equal.
    (d/'old.v').write_text(old)
    (d/'new.v').write_text(new.replace('commit_data','staged_byte'))
    expr = old[old.index('    wire [31:0] rx_shifted'):old.index('    wire tx_bit =')]
    expr += old[old.index('    wire [31:0] frame_mask'):old.index('    reg new_pin_v')]
    (d/'identity.v').write_text("""
module identity(input [31:0] rx_shreg, input [4:0] cfg_frame_bits,
                input cfg_shift_msb_first, sample_bit, output same);
""" + expr + """
    assign same = frame_rx_guarded == frame_rx;
endmodule
""")
    script = """
read_verilog identity.v
prep -top identity
sat -verify -prove same 1
design -reset
read_verilog old.v
rename tt_lane gold
read_verilog new.v
rename tt_lane gate
proc
memory_map
opt_clean
equiv_make gold gate compare
hierarchy -top compare
opt_clean
equiv_simple -seq 2
equiv_induct -seq 3
equiv_status -assert
"""
    (d/'verify.ys').write_text(script)
    subprocess.run(['yosys','-s','verify.ys'],cwd=d,check=True)


if __name__ == '__main__':
    main()
