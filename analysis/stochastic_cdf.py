"""Blind paired probit experiment on extracted waveforms, in picoseconds.

The receiver samples two threshold events on the same pad, polarity and tap.
A known fixture interval separates the two probe epochs for the wide eye.
The fitter receives counts, N, epoch separation and injected noise scale only.
"""
from pathlib import Path
import json, csv
import numpy as np
from scipy.special import ndtr, ndtri

OUT = Path("docs/phase6")
SEED = 144159
TRIALS = 256
RESIDUALS = [(18,72),(128,194),(168,243)]


def estimate(a,b,n,sigma,epoch):
    # Inverse binomial delta-method variances for the probit contrast.
    def probit(count):
        p=(count+0.5)/(n+1)
        z=ndtri(p)
        return z, 2*np.pi*np.exp(z*z)*p*(1-p)/n
    x,vx=probit(a)
    y,vy=probit(b)
    # Keep every tap, downweighting tails with low information.
    w=1/(vx+vy)
    # Fully saturated pairs carry no local position information.
    w[((a==0)&(b==0))|((a==n)&(b==n))]=0
    assert np.all(w.sum(axis=1)>0)
    return epoch+sigma*np.sum(w*(x-y),axis=1)/w.sum(axis=1)


def run():
    rng=np.random.default_rng(SEED)
    d=Path("docs/signoff8")
    curves={}
    budget=[]
    for c,(rise,fall) in zip(["fast","typ","slow"],RESIDUALS):
        rows=(d/(c+".chain.log")).read_text().splitlines()
        for edge,r in zip(["rise","fall"],[rise,fall]):
            t=np.array([int(l.split()[2]) for l in rows if l.startswith(edge+" ")])
            assert len(t)==66 and 1800+t[64]-t[63]==r
            axis=t[:64]-t[0]
            assert np.all(np.diff(axis)>0)
            curves[c,edge]=axis
            budget.append(dict(corner=c,edge=edge,raw=r,polarity=(fall-rise)*(.5 if edge=="fall" else -.5),
                               common=(rise+fall)/2,half_mean=float(axis[-1]/126),
                               half_max=float(np.diff(axis).max()/2)))
    assert sum(len(x)-1 for x in curves.values())==378
    data=[]
    results=[]
    for i,c in enumerate(["fast","typ","slow"]):
        # 128 of each polarity. All targets are drawn after estimator definition.
        t=np.stack([curves[c,["rise","fall"][j%2]] for j in range(TRIALS)])
        offset=np.array([RESIDUALS[i][j%2] for j in range(TRIALS)])
        sigma=rng.uniform(35,60,TRIALS)
        origin=rng.uniform(500,1400,TRIALS)
        # Eye endpoints are measured on two probes. Falling CDF is complemented.
        # 1000 ps is fixed experiment geometry, never chosen per hidden width.
        for task,delta,epoch in [
            ("eye",rng.uniform(940,1060,TRIALS),1000),
            ("skew",rng.uniform(-1,1,TRIALS)*[35,55,90][i],0),
            ("drift",rng.uniform(-2,2,TRIALS)*rng.uniform(5,30,TRIALS),0)]:
            def probe(threshold,shift):
                return ndtr((t+(offset+shift-threshold)[:,None])/sigma[:,None])
            p=probe(origin,0)
            q=probe(origin+delta,epoch)
            for n in (64,256,1024):
                a=rng.binomial(n,p)
                b=rng.binomial(n,q)
                est=estimate(a,b,n,sigma,epoch)
                err=est-delta
                result=dict(corner=c,task=task,shots_per_edge_tap=n,trials=len(err),
                            mae=float(np.mean(abs(err))),rmse=float(np.sqrt(np.mean(err**2))),
                            p95=float(np.percentile(abs(err),95)),bias=float(np.mean(err)))
                results.append(result)
                print(c,task,n,*[round(result[k],3) for k in ("mae","rmse","p95","bias")])
                data.extend([c,task,n,j,["rise","fall"][j%2],sigma[j],origin[j],delta[j],est[j],err[j]]
                            for j in range(TRIALS))
    with (OUT/"trials.csv").open("w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["corner","task","n","trial","edge","sigma","origin","true_delta","estimated_delta","error"])
        w.writerows(data)
    (OUT/"cdf.json").write_bytes((json.dumps(dict(seed=SEED,budget=budget,results=results),indent=2)+"\n").encode())


if __name__=="__main__":
    run()
