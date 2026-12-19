"""Routed functional queries coupled to Icarus SDF-measured pad curves."""
import json,sys,re
from pathlib import Path
from sim.fastpins import Chip
from sim.device_fixtures import fixtures
from sim.test_slice6_deep_xray import Setup
from compiler.lstar_learner import Learner
from compiler.ltimed_xray import access,image
from compiler.runtime import packet
from compiler.slice6 import csr
from compiler.protocols.wires import read


def delays():
    curves={}
    for corner in ('fast','typ','slow'):
        s=Path('docs/signoff8/'+corner+'.chain.log').read_text()
        for edge in ('rise','fall'):
            points=[int(t) for i,t in re.findall('^'+edge+r' (\d+) (\d+)',s,re.M)]
            assert len(points)==66
            residual=1800+points[64]-points[63]
            curves[corner+'_'+edge]=[x-points[0]+residual for x in points[:64]]
    return curves


def run(net='build/routed.v'):
    curves=delays()
    results={}
    for peer in fixtures():
        c=Chip(net)
        try:
            a=Setup(c,peer)
            l=Learner(a.mq,a.eq)
            m=l.learn()
            assert a.coverage()==(1<<len(m))-1
            a.learned=m
            a.program(m,False)
            centers={}
            eyes=[]
            for q,prefix in access(m).items():
                for b in (0,1):
                    word=prefix+str(b)
                    hits={k:[] for k in curves}
                    for tap in range(64):
                        c.send(packet(0)+csr(1,33,32+q)+csr(1,32,tap*4))
                        assert a.trial(word) is None
                        actual=read(c,1,28)
                        assert actual==tap*4
                        for key,curve in curves.items():
                            if peer.accepts(word,curve[actual//4]):
                                hits[key].append(tap)
                    assert all(0<v[0] and v[-1]<63 and len(v)==v[-1]-v[0]+1 for v in hits.values())
                    # The SRAM field selects every second physical tap.
                    def margin(x):
                        return min(min(v[x]-v[hits[k][0]],v[hits[k][-1]]-v[x]) for k,v in curves.items())
                    best=max(range(0,64,2),key=margin)
                    assert margin(best)>0
                    centers[q,b]=best//2
                    eyes.append([q,b,best,margin(best),{k:[v[0],v[-1]] for k,v in hits.items()}])
            a.program(m,True,centers)
            c.send(csr(3,16,64)+csr(3,34,1))
            fail=a.trial('01101'*12,fault=True,save=True)
            assert len(fail.prefix(m))==60
            c.send(packet(0)+csr(3,34,0))
            a.program(m,False,centers)
            seen=set()
            while len(seen)<2000:
                s=format(a.rng.getrandbits(19),'019b')
                if s in a.used or s in seen:continue
                seen.add(s)
                assert a.trial(s) is None
                q=0
                for j,x in enumerate(s):
                    tap=centers[q,int(x)]*2
                    for v in curves.values():
                        assert peer.accepts(s[:j+1],v[tap])
                    q=m[q][int(x)][0]
                assert read(c,1,28)==tap*4
            row=dict(period=a.t,mq=l.queries,eq=l.rounds,trials=a.trials,states=len(m),entries=len(image(m)),
                     witnesses=l.history,machine=m,eyes=eyes,holdout=len(seen),symbols=19*len(seen),
                     min_margin_ps=min(v[3] for v in eyes),trace_witness=fail.witness)
            results[peer.name]=row
            print(peer.name,{k:v for k,v in row.items() if k not in ('eyes','machine')},flush=True)
        finally:
            c.close()
    Path('build/device-results.json').write_text(json.dumps(results,indent=2))


if __name__=='__main__':
    run(*sys.argv[1:])
