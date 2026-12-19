"""Check all four SRAM interiors against nominal 200 nm Metal3 routes."""
import re
import sys
from zipfile import ZipFile

from verification.check_sram_m4 import overlap, read_def, segments


def audit(archive):
    with ZipFile(archive) as z:
        de = read_def(z)
        assert 'UNITS DISTANCE MICRONS 1000' in de
        rects = {}
        for name, x, y in re.findall(
            r'- (sram[0-3]) RM_IHP\S+ .*FIXED \( (\d+) (\d+) \) (?:FS|N) ', de
        ):
            x, y = int(x), int(y)
            rects[name] = (x+500, y+500, x+416140, y+190840)
        assert len(rects) == 4
        crossings = [(name, net, box) for net, box in segments(de, 'Metal3')
                     for name, rect in rects.items() if overlap(box, rect)]
        drc = z.read('runs/wokwi/48-openroad-detailedrouting/tt_um_transducer_top.drc').decode()
        shorts = re.findall(r'srcs: inst:(sram\d) net:(\S+)\s+bbox = \(.*? on Layer Metal3', drc)
        print('Metal3 interior crossings', len(crossings), crossings[:8])
        print('Metal3 macro short markers', len(shorts), shorts[:8])
        if crossings or shorts:
            raise SystemExit('Route fails Metal3 SRAM preflight')


if __name__ == '__main__':
    audit(sys.argv[1])
