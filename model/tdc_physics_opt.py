"""Seeded sub-cycle timing budget. Run with Python and NumPy, no PDK required."""
from dataclasses import dataclass
from math import erfc, hypot, sqrt, log1p, expm1
from pathlib import Path
import numpy as np

T = 16666.7                 # ps
CORNERS = {"FF": 85., "TT": 140., "SS": 240.}
SIGMA = .02
THERM = .15
ALPHA = .015 / 10          # per mV
REF = 20.
N, K, SEED = 10_000, 100, 0xC00551
RIPPLES = (5, 10)
ROOT = Path(__file__).resolve().parents[1]


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


def pairs(r):
    return [(i, r//i) for i in range(1, r+1) if r % i == 0]


def nominal(r, nc, tau):
    nf, q = r//nc, T/r
    sd = SIGMA*hypot(tau, tau + q)
    prob = .5*erfc(q/(sqrt(2)*sd))
    return nf*(tau+q), prob, -expm1(nf*log1p(-prob))


@dataclass
class Chip:
    r: int
    nc: int
    tau: float
    coarse: np.ndarray
    fine: np.ndarray
    raw: np.ndarray
    slow_time: np.ndarray

    @property
    def q(self):
        return T/self.r

    @property
    def nf(self):
        return self.r//self.nc

    def limits(self):
        # One shared fine line. In each coarse sector the last width is
        # the residual to the next coarse boundary, including the wrap.
        starts = self.coarse[:, :-1, None] + self.fine[:, None, :-1]
        edges = starts.reshape(len(starts),self.r)
        edges = np.column_stack((edges, np.full(len(starts),T)))
        widths = np.diff(edges,axis=1)
        dnl = np.max(np.abs(widths/self.q - 1))
        inl = np.max(np.abs(edges/self.q - np.arange(self.r+1)))
        bad = np.any(widths<=0,axis=1)
        # Sensitivity only. Match the fine span to each individual sector.
        # This needs additional physical control absent from the shared line.
        adjusted = (np.diff(self.coarse)[:,:,None] *
                    np.diff(self.fine)[:,None,:] / (T/self.nc))
        adj_bad = np.any(adjusted<=0,axis=(1,2))
        assert np.allclose(widths.sum(1),T)
        return float(dnl),float(inl),int(bad.sum()),int(adj_bad.sum())


def chips(r,nc,corner,rng,n=N):
    nf, q, tau = r//nc,T/r,CORNERS[corner]
    assert nc*nf==r
    # Coarse stages are assumed tunable. DLL removes aggregate gain.
    cw = 1 + rng.normal(0,SIGMA,(n,nc))
    cw *= T/cw.sum(axis=1,keepdims=True)
    slow = (tau+q)*(1+rng.normal(0,SIGMA,(n,nf)))
    fast = tau*(1+rng.normal(0,SIGMA,(n,nf)))
    raw = slow-fast
    # One global fine span trim, no per-tap correction.
    fw = raw + q - raw.mean(axis=1,keepdims=True)
    def edges(w):
        return np.column_stack((np.zeros(n),np.cumsum(w,axis=1)))
    return Chip(r,nc,tau,edges(cw),edges(fw),raw,slow.sum(axis=1))


def lookup(edges,values):
    # Vectorized parallel binary searches, independent across dies.
    # At a reversal the first crossing wins, so unreachable codes are skipped.
    count = edges.shape[1]-1
    if count==1:
        return np.zeros_like(values,dtype=np.int32)
    thresholds = np.maximum.accumulate(edges[:,1:-1],axis=1)
    offsets = np.arange(len(edges),dtype=float)[:,None]*(4*T)
    flat = (thresholds+offsets).ravel()
    assert np.all(flat[1:] >= flat[:-1])
    return np.searchsorted(flat,values+offsets,side="right") - (
        np.arange(len(edges))[:,None]*(count-1))


def tdc_error(d,phase,noise,ripple):
    # The coarse counter unwraps the clock period. Common supply error
    # stretches the delay scale for one conversion. Invert it to find the
    # input's bin, saturating at the last bin of the chosen coarse sector.
    zclk, zrail = noise
    observed = phase[:,None] + zclk
    turns, within = np.divmod(observed,T)
    sensed = within/(1 + ALPHA*ripple*zrail)
    c = lookup(d.coarse,sensed)
    local = sensed - d.coarse[np.arange(len(c))[:,None],c]
    f = lookup(d.fine,local)
    return turns*T + (c*d.nf + f + .5)*d.q - phase[:,None]


def draw_noise(d,phase,rng):
    # First-order thermal variance uses nominal path length. A shared
    # reference jitter is applied once per measurement.
    k = np.floor((phase%T)/d.q).astype(int)
    hops = k//d.nf + 2*(k%d.nf)
    scale = np.sqrt(REF**2+THERM**2*hops)
    shape = (len(k),K)
    return rng.normal(size=shape)*scale[:,None],rng.normal(size=shape)


def metrics(e):
    # Pooled within-die precision versus total cross-die error.
    return rms(e[:,0]),rms(e.mean(axis=1)),float(np.sqrt(e.var(axis=1,ddof=1).mean()/K))


def evaluate(d,rng,ripple,phase,noise):
    e = tdc_error(d,phase,noise,ripple)
    # DTC rounds to a tap, using the next clock edge for the last half bin.
    code = np.rint(phase/d.q).astype(int)
    row = np.arange(len(code))
    idealized = d.coarse[row,code//d.nf]+d.fine[row,code%d.nf]
    launch = idealized[:,None]*(1+ALPHA*ripple*noise[1])+noise[0]-phase[:,None]
    fine_time = d.slow_time * (1+ALPHA*ripple*noise[1][:,0])
    fine_time += rng.normal(0,THERM*sqrt(d.nf),len(code))
    return (*metrics(e),*metrics(launch),float(np.percentile(fine_time,99.9)),
            int((fine_time>=T).sum()))


def deskew(d,rng,ripple,skew):
    # Known path baseline. Use fresh observations for validation. Estimate
    # the aggregate path offset, with a register storing fractional codes.
    phase = T/2+skew
    cal = tdc_error(d,phase,draw_noise(d,phase,rng),ripple)
    val = tdc_error(d,phase,draw_noise(d,phase,rng),ripple)
    estimate = skew + cal.mean(1)
    correction = np.rint(estimate*256/d.q)*d.q/256
    fixed = skew[:,None]+val-correction[:,None]
    direct = skew + val[:,0] - np.rint(estimate/d.q)*d.q
    return (rms(skew),rms(skew-correction),rms(val[:,0]),rms(fixed[:,0]),
            rms(fixed.mean(axis=1)),rms(direct))


def simulation():
    rows,loops=[],[]
    skew = np.random.default_rng(SEED).normal(0,1800,N)
    for r in (512,256):
        for nc,nf in pairs(r):
            for corner,tau in CORNERS.items():
                rng=np.random.default_rng([SEED,r,nc,int(tau)])
                d=chips(r,nc,corner,rng)
                t,p,any_p=nominal(r,nc,tau)
                limits=d.limits()
                phase=rng.uniform(0,T,N)
                noise=draw_noise(d,phase,rng)
                scores={v:evaluate(d,rng,v,phase,noise) for v in RIPPLES}
                nraw=int((d.raw<=0).sum())
                rows.append(dict(r=r,nc=nc,nf=nf,s=nc+2*nf,corner=corner,t=t,p=p,
                                 pa=any_p,raw=nraw,limits=limits,scores=scores))
                if (r,nc) in [(512,32),(256,16),(256,32)]:
                    for v in (0,5,10):
                        loops.append((r,nc,nf,corner,v,*deskew(d,rng,v,skew)))
    return rows,loops


def flags(x):
    f=[]
    if x['t']>=T: f.append('TIME')
    if T/x['nc'] < CORNERS['SS']: f.append('PITCH')
    if x['limits'][2]: f.append('REV')
    if x['raw']: f.append('PAIR')
    if x['scores'][10][-1] and x['t']<T: f.append('TAIL')
    return ','.join(f) or 'screen pass'


def summary(rows):
    lines=['R    Nc   Nf    S   SS ns    P(pair)    REV%  DNLpk  INLpk   RMS5  RMS10  avg100  prec100  Flags']
    for x in rows:
        if x['corner']!='SS':
            continue
        dnl,inl,bad,adj=x['limits']
        a,b=x['scores'].values()
        lines.append(f"{x['r']:3} {x['nc']:4} {x['nf']:4} {x['s']:4} {x['t']/1000:7.3f} "
                     f"{x['p']:10.2e} {100*bad/N:7.2f} {dnl:6.2f} {inl:6.2f} "
                     f"{a[0]:6.1f} {b[0]:6.1f} {b[1]:7.1f} {b[2]:8.2f}  {flags(x)}")
    return '\n'.join(lines)


def screen(rows,r):
    """Minimum area proxy with SS timing, sufficient coarse pitch and no sampled reversals."""
    group=[x for x in rows if x['r']==r and x['corner']=='SS']
    choices=[x for x in group if flags(x)=='screen pass']
    if not choices:
        return f"R={r} has no candidate clearing every SS screen."
    best=min(choices,key=lambda x:(x['s'], x['scores'][10][1]))
    return f"R={r} selects {best['nc']}×{best['nf']} with S={best['s']} under the SS screen."


def report(rows,loops):
    def at(r,n):
        return next(x for x in rows if x['corner']=='SS' and (x['r'],x['nc'])==(r,n))
    a,b=at(512,32),at(512,64)
    l=[x for x in loops if x[0]==512 and x[3]=='SS']
    rev=a['limits'][2]
    se=100*sqrt((rev/N)*(1-rev/N)/N)
    out=[f"""# Sub-cycle timing budget | SG13CMOS5L

**Design decision** — Keep 32×16 as the minimum-stage 512-code experiment. Budget a correction for each coarse sector before relying on monotonicity. Use 32×8 at 256 codes as the lower-risk baseline. All figures are numerical predictions under supplied assumptions. No device models, extracted interconnect or measured silicon were used.

{screen(rows,512)} {screen(rows,256)} The screen rejects a nominal or sampled SS timeout at 10 mV, a sub-buffer coarse pitch, any raw pair failure in the sample, or a nonpositive signed bin. It minimizes S and breaks ties on 100-edge TDC error. Zero failures in 10,000 trials gives an approximate one-sided 95% upper bound of 0.030% for that modeled event.

## Decision numbers

- **Latency** — 32×16 takes {a['t']/1000:.3f} ns at SS, leaving {(T-a['t'])/1000:.3f} ns before other overhead. Its sampled 99.9th percentile at 10 mV is {a['scores'][10][6]/1000:.3f} ns. The slow leg has 16 physical buffers. The two legs run in parallel.
- **Monotonicity** — At SS, one untrimmed pair has {a['p']*1e6:.2f} ppm probability of a nonpositive differential. Across the complete globally trimmed code map, {rev:,}/{N:,} trials ({100*rev/N:.2f}%, approximate sampling uncertainty ±{1.96*se:.2f} percentage points at 95%) have a nonpositive bin. A short coarse interval can be exhausted before its last fine code. The two probabilities answer different questions.
- **Trade-off** — 64×8 costs 80 stages versus 64 and has {b['limits'][2]}/{N:,} SS reversals. Its coarse pitch of {T/64:.2f} ps leaves only {T/64-240:.2f} ps above a 240 ps SS buffer. With ideal sector-specific fine span scaling, the same 32×16 trials show {a['limits'][3]} reversal(s). Such scaling requires additional circuitry or a different encoding. A timestamp lookup alone cannot restore an inaccessible code.
- **Precision** — 32×16 at SS and 10 mV gives {a['scores'][10][0]:.2f} ps single-shot TDC error, {a['scores'][10][1]:.2f} ps error after averaging 100 measurements and {a['scores'][10][2]:.2f} ps repeatability of the mean. The corresponding DTC figures are {a['scores'][10][3]:.2f}, {a['scores'][10][4]:.2f} and {a['scores'][10][5]:.2f} ps. The nominal {T/512:.3f} ps step describes resolution.
- **Loopback** — On the same SS path, {l[-1][5]:.1f} ps RMS static skew becomes {l[-1][8]:.2f} ps single-shot residual at 10 mV. At 5 mV it is {l[1][8]:.2f} ps and with no ripple it is {l[0][8]:.2f} ps. The offset estimate absorbs local converter bias. Retest across phase, temperature and load before transferring that correction to another edge.

## Slow-corner comparison

RMS5 and RMS10 are single-shot TDC errors in ps at 5 and 10 mV. The last two metrics are 100-edge total error and repeatability at 10 mV, in ps. DNL and INL are maximum absolute signed-map deviations in LSB across every code and trial. REV% is the percentage of dies with any nonpositive width. PAIR means a raw nonpositive differential occurred. TIME means nominal fine latency exceeds the clock budget. TAIL means a sampled timeout despite a nominal pass. PITCH means a coarse stage faster than the assumed SS buffer would be required without interpolation.

```text
{summary(rows)}
```

## Model and interpretation

Run `python model/tdc_physics_opt.py` with NumPy (this run used {np.__version__}). Seed {SEED}, {N:,} independent mismatch draws per topology and corner. Each draw keeps the same uniformly chosen phase and static transfer map for {K} edges. Both ripple sweeps use the same phase and shot-noise draws for the timing errors. Timing units are ps unless stated.

| Input | Assumption |
| --- | --- |
| Technology and supply | IHP SG13CMOS5L, 130 nm, 1.2 V nominal |
| Reference | 60 MHz, T = {T:,.1f} ps, RP2350 reference jitter {REF:g} ps RMS once per edge |
| Buffer delay | FF 85, TT 140, SS 240 |
| Mismatch | Independent Gaussian 2% relative per buffer, fixed for each die |
| Thermal jitter | 0.15 ps RMS per traversed stage, independent |
| Supply | 1.5% fractional delay change per 10 mV, shared across the path for one edge, independent between edges |
| Resolution | T/R = {T/512:.5f} ps at 512, {T/256:.5f} ps at 256 |

All factor pairs satisfy Nc × Nf = R. S = Nc + 2Nf counts delay elements only. The continuous minimum is Nc = √(2R). For 256, 16×16 and 32×8 tie at 48 stages. The pure Vernier case counts one reference stage as specified.

**Latency and raw probability.** The supplied buffer delay τ is the fast Vernier leg. The slow leg is τ + q for q = T/R. The fine bound Nf(τ + q) is more conservative than Nfτ. A one-buffer fast leg is an assumption. The raw differential has standard deviation 0.02√(τ² + (τ + q)²). P(pair) = Φ(−q/σ), P(any) = 1 − (1 − P(pair))^Nf. These are static, pre-trim Gaussian tails. The thermal and common supply terms enter dynamic measurements separately. A common positive scale preserves the sign. The timing samples use slow-leg mismatch, supply variation and √Nf accumulated thermal jitter. Comparator, launch, reset, encoder, routing and coarse latency are excluded.

**Static transfer.** An ideal DLL rescales the coarse delays to sum to T. Each coarse stage has 2% effective mismatch before scaling. The fine line is reused and receives a single additive mean trim to span T/Nc. Code (i,j) starts at coarse prefix i plus fine prefix j. Include endpoints 0 and T. DNL = signed width/q − 1. INL = actual edge/q − ideal code. Reversals remain visible. For TDC decoding a coarse-first first-crossing rule skips unreachable codes and saturates at sector end. DTC uses the requested edge even when ordering fails. Reversal statistics measure signed physical spacing, not negative histogram counts. The ideal sector trim column instead rescales the fine line to each coarse interval. Peak means worst observed, with no claim of a finite Gaussian worst case.

**Dynamic errors.** Each edge applies untracked common ripple to the entire elapsed delay. At 10 mV, the first-order RMS scale error for uniform phase alone is {ALPHA*10*T/sqrt(3):.1f} ps. A measured DLL transfer function and ripple spectrum could change this substantially. Thermal variance uses the nominal path length i + 2j. The TDC quantizes noisy phase into the actual bins and reports nominal centers with period unwrapping. DTC rounds to the nearest nominal edge and perturbs that tap. The first shot, the 100-shot average and the pooled within-die standard deviation divided by ten are reported separately. Quantization and mismatch are never blindly divided by ten. Correlated inter-edge noise would reduce averaging gains.

**References.** The [CMOS TDC review](https://ietresearch.onlinelibrary.wiley.com/doi/10.1049/joe.2014.0044) describes Vernier delay differences. [Analog Devices](https://www.analog.com/en/resources/technical-articles/inldnl-measurements-for-high-speed-analog-to-digital-converters-adcs.html) describes endpoint linearity. Numerical process and jitter inputs came from the design brief and still need characterization.

## Loopback validation

Draw a zero-mean Gaussian static offset with 1,800 ps RMS around a known T/2 path. Average 100 calibration edges, round the inferred correction to q/256, then validate against 100 fresh edges on that same path. The last column uses integer-LSB correction instead. All columns after ripple are RMS ps. Offset error is the error in estimating physical skew. Bare is the converter error with exact geometric skew removed. A measured correction also absorbs local transfer bias. An ideal launch is assumed, so this excludes extra DTC launch jitter. One round trip cannot separate outbound and inbound contributions.

| R | Nc×Nf | Corner | mV | Input | Offset error | Bare | Corrected 1 | Corrected 100 | Integer 1 |
|---:|:---|:---|---:|---:|---:|---:|---:|---:|---:|"""]
    for r,nc,nf,corner,v,*vals in loops:
        out.append(f"| {r} | {nc}×{nf} | {corner} | {v} | " + " | ".join(f"{z:.2f}" for z in vals)+" |")
    out.append("""
## Static and timing sweep

Pair and any are analytical probabilities. Raw counts nonpositive untrimmed pairs out of 10,000 × Nf. REV and Trim count affected dies out of 10,000 with global and ideal sector-specific fine span respectively. Each timing column is in ns. Late counts conversions meeting or exceeding one clock.

| R | Nc×Nf | Corner | S | Fine | Pair | Any | Raw | REV | Trim | DNL | INL | P99.9 5mV | Late | P99.9 10mV | Late |
|---:|:---|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|""")
    for x in rows:
        d,i,f,h=x['limits']
        prefix=f"| {x['r']} | {x['nc']}×{x['nf']} | {x['corner']} |"
        out.append(f"{prefix} {x['s']} | {x['t']/1000:.3f} | {x['p']:.3e} | {x['pa']:.3e} | {x['raw']} | {f} | {h} | {d:.3f} | {i:.3f} |"+
                   ''.join(f" {a[6]/1000:.3f} | {a[7]} |" for a in x['scores'].values()))
    out.append("""
## Dynamic sweep

All errors are RMS ps. Mean is the total error of the average. Precision measures the repeatability of that average across noise realizations.

| R | Nc×Nf | Corner | mV | TDC 1 | TDC mean | TDC precision | DTC 1 | DTC mean | DTC precision |
|---:|:---|:---|---:|---:|---:|---:|---:|---:|---:|""")
    for x in rows:
        for v,values in x['scores'].items():
            out.append(f"| {x['r']} | {x['nc']}×{x['nf']} | {x['corner']} | {v} | "+
                       ' | '.join(f'{y:.2f}' for y in values[:6])+' |')
    return '\n'.join(out)+'\n'


if __name__=='__main__':
    rows,loops=simulation()
    print(summary(rows))
    for r in (512,256):
        print(screen(rows,r))
    print("32x16 SS deskew: ripple mV, input, residual single, residual 100 (ps RMS)")
    for r,nc,nf,corner,v,*values in loops:
        if r==512 and corner=='SS':
            print(f"{v:2d} {values[0]:8.2f} {values[3]:7.2f} {values[4]:7.2f}")
    dest=ROOT/'docs'/'PHYSICS_BUDGET.md'
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(report(rows,loops).encode('utf-8'))
    print('Saved',dest)
