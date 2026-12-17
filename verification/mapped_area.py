"""Pre-layout liberty area. Excludes physical-only cells, CTS and routing."""
from pathlib import Path
import subprocess
import sys
import shutil
from .synthesis import TOP,MACRO
from .check_4sram_floorplan import DIE,W,H
import re


def estimate(lib):
    p=Path('build/area.lib')
    shutil.copyfile(lib,p)
    script=(f'read_json build/core.json; hierarchy -top {TOP}; '
            f'dfflibmap -liberty {p}; abc -liberty {p}; clean; stat -liberty {p}')
    subprocess.run(['yosys','-ql','build/area.log','-p',script],check=True)
    s=Path('build/area.log').read_text(errors='replace').split('=== '+TOP+' ===')[-1]
    assert MACRO in s and '$_' not in s, s
    area=float(re.search(r'Chip area .*?:\s+([0-9.]+)',s).group(1))
    total=area+4*W*H/1e6
    print(f'TT Liberty mapped logic={area:.4f} um^2 with macros={total:.4f} um^2 die={total*1e8/DIE[0]/DIE[1]:.4f}%')


if __name__=='__main__':
    estimate(sys.argv[1])
