"""Compare physical pad edges to the SDF graph using the same routed build."""
from pathlib import Path
from statistics import mean
import json
import sys


def check(chain_file, build='build'):
    chain = json.loads(Path(chain_file).read_text())
    for group in ('tx', 'ref'):
        _, x, y, length = zip(*chain[group])
        print(group, 'cell origin bounds um', min(x), min(y), max(x), max(y),
              'wire mean/max um', mean(length), max(length))
        if group == 'ref':
            assert mean(length) < 18 and max(length) < 45
    for corner in ('fast', 'typ', 'slow'):
        log = (Path(build)/('timed_'+corner)/'chain.log').read_text()
        assert 'PASS CSR and edge counts' in log and 'WARNING' not in log and 'ERROR' not in log
        lines = [line.split() for line in log.splitlines()]
        def csr(addr):
            return [int(row[2]) for row in lines if row[:2] == ['csr', str(addr)]]
        status = csr(43)
        scale = ((status[0] & 64) << 2) | csr(44)[0]
        offset = csr(45)[0]
        selected = csr(46)
        print(corner, 'status', status, 'taps/clock', scale, 'offset', offset)
        assert status[0] & 31 == 11 and 0 < scale < 416
        assert not status[1] & 32 and status[2] & 32
        assert 0 < offset < 63 and selected == list(range(64))+[63-offset, 0]
        for edge in ('rise','fall'):
            values = [(int(row[1]),int(row[2])) for row in lines if row[:1] == [edge]]
            assert [i for i,_ in values] == list(range(66))
            delay = [v for _,v in values]
            extracted = chain[corner+'_'+edge]['output']
            errors = [a-delay[0]-(b-extracted[0]) for a,b in zip(delay[:64],extracted)]
            steps = [b-a for a,b in zip(delay[:63],delay[1:64])]
            print(corner, edge, 'span ps', sum(steps), 'minimum step ps', min(steps),
                  'max relative graph error ps', max(map(abs,errors)),
                  '1800 ps fixture signed residual ps', 1800+delay[64]-delay[63])
            assert len(extracted)==64 and min(steps)>0 and sum(steps)>2800
            assert delay[64] == delay[63-offset] and not any(errors)


if __name__ == '__main__':
    check(*sys.argv[1:])
