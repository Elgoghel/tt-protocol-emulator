"""Seeded timing comparison. Default uses the pinned Slice 5 Liberty extract.
The former design sweep is available explicitly with --historical only.
"""
from dataclasses import dataclass
from math import erfc, hypot, sqrt, log1p, expm1
from pathlib import Path
import numpy as np

T = 16666.7                 # ps
if __package__:
    from .ihp_liberty import load as load_liberty, REV
else:
    from ihp_liberty import load as load_liberty, REV

LIB = load_liberty()
LOAD = "23.4fF"
MISMATCH = .15
Q = T/256

def arc(corner, name, edge, load=LOAD):
    return LIB[corner]["cells_ps"][name][load]["cell_"+edge]

CORNERS = {k: max(arc(k,"buf_1",e) for e in ("rise","fall")) for k in LIB}
HISTORICAL = {"FF": 85., "TT": 140., "SS": 240.}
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


def chips(r,nc,corner,rng,n=N,delays=CORNERS):
    nf, q, tau = r//nc,T/r,delays[corner]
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
            for corner,tau in HISTORICAL.items():
                rng=np.random.default_rng([SEED,r,nc,int(tau)])
                d=chips(r,nc,corner,rng,delays=HISTORICAL)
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
    if T/x['nc'] < HISTORICAL['SS']: f.append('PITCH')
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

**Locked target** — Use 32×8 at 256 codes, 65.1043 ps per code and 48 stages. The 512-code sweep below is retained as historical evidence only. All figures are numerical predictions under supplied assumptions. No device models, extracted interconnect or measured silicon were used.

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


def historical_main():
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

@dataclass
class PathModel:
    """One physical delay line. Identical phase sectors reuse its taps."""
    span: float
    coarse: np.ndarray
    fine: np.ndarray
    raw_delta: np.ndarray
    slow_path: np.ndarray
    raw_coarse: np.ndarray

    @property
    def nc(self):
        return self.coarse.shape[1]-1

    def limits(self):
        starts = (self.coarse[:,:-1,None]+self.fine[:,None,:-1]).reshape(len(self.coarse),-1)
        edges = np.column_stack([starts,np.full(len(starts),self.span)])
        widths = np.diff(edges)
        return (int((widths.min(1)<=0).sum()),np.abs(widths/Q-1).max(),
                np.abs(edges/Q-np.arange(edges.shape[1])).max())


def path_model(k, edge, phases, rng, n=N):
    if phases not in (1,4):
        raise ValueError("Only 32x8 and four-phase 8x8 are supported")
    nc, span = 32//phases, T/phases
    def devices(name, count):
        return arc(k,name,edge)*(1+rng.normal(0,SIGMA,(n,count)))
    # These are actual same-load cell arc samples, prior to any ideal trim.
    fast=devices("buf_1",8)
    slow=devices("dlygate4sd1_1",8)
    cw=devices("dlygate4sd3_1",nc)
    delta=slow-fast
    # An ideal common coarse gain and common additive fine delay trim.
    # Keep local random mismatch, including an occasional bad sector boundary.
    corrected_slow=slow+(Q-delta.mean(1,keepdims=True))
    def edges(w):
        return np.column_stack([np.zeros(n),w.cumsum(axis=1)])
    return PathModel(span,edges(cw*(span/cw.sum(1,keepdims=True))),
                     edges(corrected_slow-fast),delta,slow.sum(1),cw)


def path_errors(path, phase, jref, thermal, supply):
    """Input jitter in ps and fractional scale noise, both held per shot."""
    sector=path.span
    noisy=phase[:,None]+jref+thermal
    turns,local=np.divmod(noisy,sector)
    sensed=local/(1+supply)
    bins=lookup(path.coarse,sensed)
    index=np.arange(len(phase))
    residual=sensed-path.coarse[index[:,None],bins]
    taps=lookup(path.fine,residual)
    tdc=turns*sector+(bins*8+taps+.5)*Q-phase[:,None]
    # DTC: launch from the nearest phase boundary plus the local tap.
    epochs,code=np.divmod(np.rint(phase/Q).astype(int),path.nc*8)
    actual=path.coarse[index,code//8]+path.fine[index,code%8]
    dtc=(epochs*sector-phase)[:,None]+actual[:,None]*(1+supply)+jref+thermal
    return tdc,dtc


def thermal_noise(path,phase,rng,shots):
    code=np.floor((phase%path.span)/Q).astype(int)
    count=code//8+2*(code%8)
    return THERM*np.sqrt(count)[:,None]*rng.normal(size=(len(code),shots))


def compare_pdk(n=N,shots=K):
    static, measurements=[],[]
    for k in LIB:
        for edge in ("rise","fall"):
            for phases in (1,4):
                rng=np.random.default_rng([SEED,5,list(LIB).index(k),int(edge=="fall"),phases])
                path=path_model(k,edge,phases,rng,n)
                bad,dnl,inl=path.limits()
                raw_seam=path.raw_coarse.min(1)-path.raw_delta[:,:7].sum(1)
                static.append((k,edge,phases,path.nc+16,
                               int(((raw_seam<=0)|(path.raw_delta.min(1)<=0)).sum()),
                               bad,dnl,inl,np.percentile(path.slow_path,99.9)))
                # Shared stimulus, reference jitter and ripple for paired comparisons.
                noise=np.random.default_rng([SEED,55,list(LIB).index(k),int(edge=="fall")])
                a,b=noise.uniform(0,T,(2,n))
                ref=noise.normal(0,REF,(n,shots))
                rail=noise.normal(size=(n,shots))
                ta=thermal_noise(path,a,rng,shots)
                second=path_model(k,edge,phases,rng,n)
                tb=thermal_noise(second,b,rng,shots)
                for mv in RIPPLES:
                    scale=ALPHA*mv*rail
                    raw=path_errors(path,a,ref,ta,scale)
                    def add(label,errors):
                        measurements.append((k,edge,mv,label,*metrics(errors[0]),*metrics(errors[1])))
                    add("base" if phases==1 else "quad",raw)
                    if phases==4:
                        # A matched reference path sees the same elapsed delay.
                        # Independent unknown pin phases do not enjoy this benefit.
                        add("matched",path_errors(path,a,ref,ta,MISMATCH*scale))
                        other=path_errors(second,b,ref,tb,(1-MISMATCH)*scale)
                        add("pin-diff",tuple(u-v for u,v in zip(raw,other)))
                        # Isolate phase-generator error sensitivity from rail error.
                        phase_noise=rng.normal(0,20,(n,shots))
                        add("matched+20ps",path_errors(path,a,ref+phase_noise,ta,MISMATCH*scale))
    return static,measurements


def pdk_report(static,meas):
    report_lines=["# Slice 5 timing comparison",
        "",
        "The 32×8 baseline remains locked. Four-phase 8×8 is a feasibility study. "
        "Both have 256 steps of 65.1043 ps. No quadrature generator, trim bank or delay macro has been laid out.",
        "",
        "## Direct Liberty samples",
        "",
        f"IHP-Open-PDK commit [{REV}](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/{REV}/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib). "
        "The input slew is 96.6 ps (20–80%). These are exact output rise / fall propagation delays in ps "
        "at two tabulated loads. Liberty describes characterized standard-cell arcs. Pin loading, wiring and "
        "slew propagation in a real chain can change them.",
        "",
        "| Cell (sg13cmos5l_) | Load fF | FF 1.32 V −40 °C | TT 1.20 V 25 °C | SS 1.08 V 125 °C |",
        "|---|---:|---:|---:|---:|"]
    for cell in LIB["TT"]["cells_ps"]:
        for load in LIB["TT"]["cells_ps"][cell]:
            values=[" / ".join(str(arc(k,cell,e,load)) for e in ("rise","fall")) for k in LIB]
            report_lines.append(f"| {cell} | {load[:-2]} | "+" | ".join(values)+" |")
    report_lines+=["","## Cell selection and trim demand","",
        "At 23.4 fF the candidate fine pair uses dlygate4sd1_1 minus buf_1. The coarse cell is dlygate4sd3_1. "
        "The coarse target is 520.8344 ps in both designs. The table shows the required additive correction per tap. "
        "A negative correction requires a quicker path or a slower complementary leg. A fixed pair cannot guarantee "
        "the required spacing across all corners. The raw eight-cell latency excludes reset, arbitration and encoding.",
        "","| Corner | Edge | Raw coarse ps | Coarse correction ps | Raw fine ps | Fine correction ps | Raw slow leg ns |",
        "|---|---|---:|---:|---:|---:|---:|"]
    for k in LIB:
        for e in ("rise","fall"):
            coarse=arc(k,"dlygate4sd3_1",e)
            slow=arc(k,"dlygate4sd1_1",e)
            delta=slow-arc(k,"buf_1",e)
            report_lines.append(f"| {k} | {e} | {coarse:.4f} | {8*Q-coarse:+.4f} | {delta:.4f} | {Q-delta:+.4f} | {8*slow/1000:.4f} |")
    report_lines+=["","## Static Monte Carlo","",
        "10,000 independent paths per row, 2% Gaussian mismatch per element. Raw failures count nonpositive fine "
        "increments or insufficient room for the eighth code inside any untrimmed coarse bin. They omit global "
        "span errors. Trimmed results assume an ideal common coarse gain and additive mean fine trim. Peak absolute "
        "DNL and INL use endpoint spacing in LSB. No individual tap trimming is assumed.",
        "","| Corner | Edge | Phases | Stages | Raw failures | After trim | DNL pk | INL pk | Raw p99.9 fine ns |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for k,e,p,s,r,b,d,i,t in static:
        report_lines.append(f"| {k} | {e} | {p} | {s} | {r} | {b} | {d:.3f} | {i:.3f} | {t/1000:.4f} |")
    report_lines+=["","## Dynamic Monte Carlo","",
        "Each path has 100 shots at a fixed random phase. Single is first-shot RMS. Mean is total RMS error "
        "after 100 shots. Precision is pooled within-path standard deviation divided by ten. All are ps. "
        f"Seed {SEED}. Thermal jitter is 0.15 ps per traversed stage. The clock contributes 20 ps RMS. "
        "Delay scales by 1.5% per 10 mV of shared Gaussian ripple. These noise and mismatch inputs are assumptions.",
        "",
        "- **base** uses 32 coarse stages and eight fine pairs, spanning 16.667 ns.",
        "- **quad** reuses eight coarse stages and eight fine pairs over four ideal 4.167 ns sectors. "
        "Its 24-stage count excludes clock generation, phase selection, reference circuitry and calibration.",
        "- **matched** applies 15% residual supply sensitivity to the local delay. This assumes equal signal and reference exposure.",
        "- **pin-diff** subtracts timestamps on two independent quadrature paths with unrelated phases, common reference jitter, "
        "common supply noise and rail gains of 1 and 0.85. Different elapsed times prevent full cancellation. "
        "This requires two observations and extra path resources.",
        "- **matched+20ps** adds independent 20 ps RMS phase-generator error to test sensitivity. "
        "This is a scenario, not an IHP specification.",
        "",
        "A shared clock alone does not provide four accurate sub-cycle phases. Reuse requires a phase source, suitable "
        "steering and recovery time. A measured PVT trim range, parasitic extraction and post-layout simulation are "
        "needed before changing the target. A cell count cannot establish usable die area.",
        "",
        "| Corner | Edge | mV | Mode | TDC single | Mean | Precision | DTC single | Mean | Precision |",
        "|---|---|---:|---|---:|---:|---:|---:|---:|---:|"]
    for k,e,mv,label,*scores in meas:
        report_lines.append(f"| {k} | {e} | {mv} | {label} | "+" | ".join(f"{z:.2f}" for z in scores)+" |")
    return "\n".join(report_lines)+"\n"


if __name__=="__main__":
    import sys
    if "--historical" in sys.argv:
        historical_main()
    else:
        static,meas=compare_pdk()
        dest=ROOT/"docs"/"history"/"SLICE5_PHYSICS.md"
        dest.write_bytes(pdk_report(static,meas).encode())
        print("SG13CMOS5L",REV,"buf_1 max rise/fall ps",CORNERS)
        print("corner edge mV mode TDC_single TDC_mean TDC_precision DTC_single DTC_mean DTC_precision (ps)")
        for k,e,mv,label,*scores in meas:
            if k=="SS":
                print(k,e,mv,label,*(f"{v:.2f}" for v in scores))
        print(f"{len(static)} static rows, {len(meas)} dynamic rows -> {dest.name}")
