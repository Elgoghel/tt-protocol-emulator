"""Reproduce the post-freeze Quicknet challenge. No new routing."""
import hashlib
import json
import random
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from sim.fastpins import Chip
from sim.device_fixtures import Fixture
from sim.test_slice6_deep_xray import Setup
from compiler.lstar_learner import Learner
from decompiler.bench import sweep, cosim

OUT=Path("docs/phase6")
CHAIN="https://api.drand.sh/52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971"


def verify():
    record=json.loads((OUT/'quicknet.json').read_bytes())
    assert hashlib.sha256(bytes.fromhex(record['signature'])).hexdigest()==record['randomness']
    stamp=1692803367+3*(record['round']-1)
    manifest=json.loads(Path('docs/FROZEN_SILICON_MANIFEST.json').read_bytes())
    commit=manifest['commit']
    assert commit=='144c159438749040406d4b266bf9345289d5a434'
    freeze=int(subprocess.check_output(['git','show','-s','--format=%ct',commit]))
    assert stamp>freeze
    seed=hashlib.sha256(bytes.fromhex(manifest['gds_sha256']+record['randomness'])).digest()
    def utc(x):
        return datetime.fromtimestamp(x,timezone.utc).isoformat()
    return dict(url=CHAIN+'/public/'+str(record['round']),freeze=utc(freeze),beacon=utc(stamp),
                elapsed_seconds=stamp-freeze,seed=seed.hex())


class Challenge(Fixture):
    def __init__(self,k,seed):
        rng=random.Random(hashlib.sha256(seed+bytes([k])).digest())
        n=k+5
        # Input zero walks a cycle. A single rare reply on that cycle distinguishes
        # every phase. Input one has independently drawn successors and replies.
        order=list(range(1,n))
        rng.shuffle(order)
        order.insert(0,0)
        states=[None]*n
        for i,q in enumerate(order):
            states[q]=(((order[(i+1)%n]),int(i==n-1)),(rng.randrange(n),rng.randrange(2)))
        self.windows=[(rng.randrange(410,845),rng.randrange(2020,2790)) for _ in range(2*n)]
        super().__init__('blind'+str(k+1),rng.randrange(8,18),states)

    def accepts(self,word,t):
        q=0
        for x in word[:-1]:
            q=self._states[q][int(x)][0]
        lo,hi=self.windows[2*q+int(word[-1])]
        return lo<=t<=hi


def run():
    report=verify()
    print(report,flush=True)
    report['results']=[]
    for k in range(5):
        c=Chip('build/routed.v')
        try:
            peer=Challenge(k,bytes.fromhex(report['seed']))
            a=Setup(c,peer)
            learner=Learner(a.mq,a.eq)
            m=learner.learn()
            assert a.coverage()==(1<<len(m))-1
            grid=sweep(a,m,peer.accepts,[0])
            obs=dict(machine=m,period=a.t,windows=grid,source='Quicknet fixture and six SDF curves')
            row=cosim(a,obs,'held-out-'+str(k)+report['seed'])
            assert row['states']==k+5
            row.update(mq=learner.queries,eq=learner.rounds,witnesses=learner.history,period=a.t)
            report['results'].append(row)
        finally:
            c.close()
    assert sum(r['transactions'] for r in report['results'])==10000
    (OUT/'blind.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())


if __name__=='__main__':
    run()
