"""Simulate one or more protocols on frozen RTL and compare the upstream decode with the payload."""
import sys
import time
import bench
import protocols


def expected(c):
    out = {k: [] for k in c.show.split('=')[1].split(':')}
    for x in c.want:
        k, v = x.split(': ', 1)
        out[k].append(v)
    return out


def run(name, exe='rtl'):
    c = getattr(protocols, name)()
    t = time.time()
    rows, status = bench.simulate(c.setup, c.feed, c.cycles, c.pull, c.peer, bench.BUILD/exe/'Vchip')
    raw = bench.BUILD/f'{name}.bin'
    bench.sample(rows, c.cycles, c.every, raw)
    cmd, lines, fields = bench.decode(raw, c.every, c.spec, c.show, c.srzip)
    match = fields == expected(c) and status == dict(errors=0, unsent=0)
    return dict(case=c, rows=rows, status=status, command=cmd, lines=lines, fields=fields, match=match, seconds=time.time() - t)


if __name__ == '__main__':
    for name in sys.argv[1:]:
        r = run(name)
        c = r['case']
        print(name, 'MATCH' if r['match'] else 'MISMATCH', r['status'], len(r['rows']), 'edges',
              {i: w for i, (_, w) in c.lanes.items()}, f"{r['seconds']:.1f}s")
        if not r['match']:
            print(r['command'], *r['lines'][:30], sep='\n')
            for k, v in expected(c).items():
                print(k, v == r['fields'][k], r['fields'][k][:8], 'want', v[:8], len(r['fields'][k]), len(v))
