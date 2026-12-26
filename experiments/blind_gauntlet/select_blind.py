"""Rank the locked pool with one drand round. Pure function of three committed files."""
import hashlib
import json
import sys
from pathlib import Path
import drand

HERE = Path(__file__).resolve().parent
COUNT = 12


def digest(name):
    return hashlib.sha256((HERE/name).read_bytes()).hexdigest()


def plan(number):
    return dict(chain_hash=drand.CHAIN, round=number, published_utc=drand.utc(drand.published(number)), draws=COUNT,
                sha256={x: digest(x) for x in ('pool_manifest.json', 'build_pool.py', 'select_blind.py', 'drand.py', 'RULES.md')})


def rank(randomness, names):
    return sorted((hashlib.sha256(f'{randomness}:{n}'.encode()).hexdigest(), n) for n in names)


def draw():
    p = json.loads((HERE/'draw_plan.json').read_bytes())
    for name, want in p['sha256'].items():
        assert digest(name) == want, name + ' changed after the lock'
    beacon = json.loads((HERE/'drand_beacon.json').read_bytes())['response']
    assert beacon['round'] == p['round']
    pool = json.loads((HERE/'pool_manifest.json').read_bytes())
    order = [dict(rank=i + 1, decoder=n, key=k, drawn=i < p['draws'])
             for i, (k, n) in enumerate(rank(beacon['randomness'], pool['eligible']))]
    return dict(round=p['round'], randomness=beacon['randomness'], pool_sha256=p['sha256']['pool_manifest.json'],
                drawn=[x['decoder'] for x in order if x['drawn']], ranking=order)


def write(name, value):
    (HERE/name).write_text(json.dumps(value, indent=1) + '\n')


if __name__ == '__main__':
    if sys.argv[1:2] == ['--plan']:
        assert not (HERE/'drand_beacon.json').exists()
        write('draw_plan.json', plan(int(sys.argv[2])))
        sys.exit()
    result = draw()
    if '--check' in sys.argv:
        assert json.loads((HERE/'blind_draw.json').read_bytes()) == result
    else:
        write('blind_draw.json', result)
    print('\n'.join(f"{x['rank']:2} {'DRAWN' if x['drawn'] else '     '} {x['key'][:16]} {x['decoder']}" for x in result['ranking']))
