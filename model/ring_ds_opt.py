"""Free-running cell ring and 12-bit first-order error feedback. Units are ps."""
from pathlib import Path
import numpy as np
if __package__:
    from . import tdc_physics_opt as p
else:
    import tdc_physics_opt as p

INV = "inv_1"
CHAINS = {"11inv": [INV]*11, "7inv+buf": [INV]*7+["buf_1"],
          "7inv+dly": [INV]*7+["dlygate4sd1_1"]}
SEED = 457129
M = 4096


def ring(corner, chain, rng, n, sigma=p.SIGMA):
    """Two traversals of an odd inversion loop. Same mismatch on both edges."""
    if chain.count(INV) % 2 != 1:
        raise ValueError("ring must invert")
    gains = 1 + rng.normal(0, sigma, (n,len(chain)))
    polarity = True
    widths = []
    for i, c in enumerate(chain*2):
        polarity ^= c == INV
        widths.append(p.arc(corner, c, "rise" if polarity else "fall") * gains[:,i%len(chain)])
    return np.column_stack([np.zeros(n), np.cumsum(np.stack(widths,axis=1),axis=1)])


def dem(taps, nominal, phi, steps, shots):
    """Pelgrom-only interval error from the same physical tap vs spinning starts."""
    per = taps[:, -1:]
    count = taps.shape[1]-1
    # Normalize period per die. Remove deterministic rise/fall asymmetry
    # by comparing the same tap indices to their nominal interval.
    err = taps[:,:-1] - nominal[:,:-1]*per/nominal[:,-1:]
    phases = (phi[:,None]*per + p.T*np.arange(shots)) % per
    idx = p.lookup(taps, phases)
    offset = np.arange(len(per))[:,None]
    e = err[offset,(idx+steps[:,None])%count] - err[offset,idx]
    return p.rms(e[:,0]), p.rms(e.mean(axis=1))


def adjacent(taps, t):
    """Ideal wrap counter plus two adjacent calibrated transitions."""
    wraps, local = np.divmod(t,taps[:,-1:])
    i = p.lookup(taps,local)
    a = np.arange(len(taps))[:,None]
    lo = taps[a,i]
    w = taps[a,i+1]-lo
    return wraps*taps[:,-1:]+lo, w


def decode(taps,t):
    lo,w = adjacent(taps,t)
    return lo + w*.5


def shape(frac):
    """Integer carry of a half-scale initialized modulo-4096 accumulator."""
    inc = np.rint(frac*M).astype(np.int64)
    if np.any((inc<0)|(inc>M)):
        raise ValueError("invalid phase fraction")
    carry = (np.cumsum(inc,axis=1)+M//2)//M
    return np.diff(carry,axis=1,prepend=0)


def launch(taps,t,ds):
    lo,w = adjacent(taps,t)
    choose = shape((t-lo)/w) if ds else (t-lo >= w*.5)
    return lo + w*choose


def stats(e):
    """Edge RMS, mean error RMS, interval RMS, and DC to 0.05 cycles/edge RMS."""
    n = e.shape[1]
    f = np.fft.rfft(e,axis=1)[:,:n//20+1]/n
    band = np.mean(abs(f[:,0])**2 + 2*(abs(f[:,1:])**2).sum(axis=1))
    return p.rms(e),p.rms(e.mean(axis=1)),p.rms(np.diff(e,axis=1)),float(np.sqrt(band))


def fixed_offset(n, shots):
    """Constant fractional command on a separate uniform grid."""
    frac = np.broadcast_to(np.random.default_rng(SEED).random((n,1)),(n,shots))
    plain = ((frac >= .5)-frac)*p.Q
    shaped = (shape(frac)-frac)*p.Q
    return [("nearest",*stats(plain)), ("DS",*stats(shaped))]


def run(n=10_000, shots=100):
    rings, tdc, dtc = [], [], []
    for ci,k in enumerate(p.LIB):
        rng = np.random.default_rng([SEED,ci])
        for name,chain in CHAINS.items():
            ideal = ring(k,chain,rng,1,0.)
            table = ring(k,chain,rng,n)
            per = table[:,-1]
            widths = np.diff(ideal[0])
            frozen, spinning = dem(table,ideal,rng.random(n),
                                   rng.integers(1,len(widths),size=n),shots)
            rings.append((k,name,len(widths),ideal[0,-1]/1000,
                          *np.percentile(per/1000,[1,99]),widths.min(),widths.max(),
                          frozen,spinning))
            if name == "11inv":
                taps = table
        period = taps[:,-1:]
        step = period/(taps.shape[1]-1)
        phase = rng.uniform(0,p.T,n)
        phi0 = rng.random((n,1))*period
        # Equal input phases, reference jitter and ripple for all receivers.
        ref = rng.normal(0,p.REF,(n,shots))
        rail = rng.normal(size=(n,shots))
        paths = [p.path_model(k,"rise",c,rng,n) for c in (1,4)]
        thermal = [p.thermal_noise(path,phase,rng,shots) for path in paths]
        osc = rng.normal(size=(n,shots))*p.THERM
        # Sample an absolute-deadline ramp with a fractional UI.
        deadlines = rng.uniform(0,p.T,(n,1)) + np.arange(shots)*((256+.37)*p.Q)
        ideal_grid = np.tile([0.,p.Q],(n,1))
        for mv in p.RIPPLES:
            ripple = rail*p.ALPHA*mv
            def receive(tag,e):
                tdc.append((k,mv,tag,p.rms(e),p.rms(e.mean(axis=1)),
                            float(np.sqrt(np.mean(e.var(axis=1,ddof=1))/shots))))
            for j,tag,scale in [(0,"32x8",1),(1,"quad",1),(1,"matched",.15)]:
                e,_ = p.path_errors(paths[j],phase,ref,thermal[j],ripple*scale)
                receive(tag,e)
            # Ring phase in calibrated ps. Supply is constant over a reference
            # interval. Aggregate independent propagation noise over the stages.
            x = phase[:,None]
            scale = 1+ripple
            noise = osc * np.sqrt(x/step)
            tail = rng.normal(size=(n,shots))*p.THERM*np.sqrt((p.T-x)/step)
            ticks = (p.T + noise + tail)/scale
            start = phi0 + np.cumsum(ticks,axis=1) - ticks
            stop = start + (x+ref+noise)/scale
            observed = decode(taps,stop)-decode(taps,start)
            receive("ring-counter",observed-x)
            measured = decode(taps,start+ticks)-decode(taps,start)
            prev = np.column_stack([np.ones(n),p.T/measured[:,:-1]])
            receive("ring-lag",observed*prev-x)
            receive("ring-two-refs",observed*(p.T/measured)-x)
            # Lower bound for a hypothetical ideal last-wrap phase reference.
            local = (phi0+x+ref)%period
            receive("ring-wrap-oracle",decode(taps,(local+osc*np.sqrt(local/step))/scale)-local+ref)
            # TX uses calibrated zero-ripple deadlines and an ideal common origin.
            # In the noisy case, re-anchor at each 60 MHz boundary and propagate
            # only that interval's delay error. No perfect per-tap 65 ps ring.
            target = deadlines+phi0
            for ds in (False, True):
                label = "DS" if ds else "nearest"
                def emit(mode,e):
                    dtc.append((k,mv,mode+"-"+label,*stats(e)))
                emit("65ps",launch(ideal_grid,deadlines,ds)-deadlines)
                physical = launch(taps,target,ds)
                emit("native",physical-target)
                elapsed = (deadlines%p.T)+(physical-target)
                emit("noisy",physical-target + ref + ripple*elapsed +
                     osc*np.sqrt(np.abs(elapsed)/step))
    return rings,tdc,dtc


def report(data,n=10_000,shots=100):
    rings,tdc,dtc = data
    def table(head,rows):
        return ["| "+" | ".join(head)+" |","|"+"---|"*len(head)]+[
            "| "+" | ".join(f"{v:.4f}" if isinstance(v,float) else str(v) for v in row)+" |"
            for row in rows]
    supply = []
    for corner,name,count,period,*_ in rings:
        if name != "11inv":
            continue
        for mv in p.RIPPLES:
            # First-order, uniformly distributed signal phase. Fully correlated
            # fractional frequency error integrates over the complete interval.
            gain = p.ALPHA*mv/np.sqrt(3)
            supply.append((corner,mv,gain*p.T,gain*p.T/4,gain*p.T/4*.15,
                           gain*period*1000))
    lines = ["# Free-running ring and transmit error feedback", "",
        f"{n:,} dies per corner, {shots} shots per die, seed {SEED}. "
        "One clock is 16666.7 ps. Error units are ps RMS. All simulations use the pinned "
        f"[IHP-Open-PDK](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/{p.REV}/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib) "
        "96.6 ps slew and 23.4 fF load samples. These are single-cell propagation arcs. "
        "Real ring slew, coupling, loading, power, startup and phase noise need extracted simulation.",
        "", "## Candidate periods and mismatch", "",
        "Each circuit has odd inversion parity. Rising and falling wavefronts give two transitions "
        "per stage over a full period. Added cells are buf_1 and dlygate4sd1_1. "
        "The phase decoder must distinguish edge direction. Period p01 and p99 include 2% "
        "independent Gaussian stage mismatch shared by rise and fall. Tap range uses nominal arcs.",
        "", "The last two columns isolate mismatch-induced interval error. Each die measures "
        "the same integer tap distance from either a repeated start tap or the taps visited by a "
        "free-running ring at 60 MHz. Period gain and nominal polarity asymmetry are removed. "
        "Commensurate sampling can repeat the same phase forever. Continuous rotation alone "
        "cannot guarantee balanced element usage.", "",
        *table(["PVT","Chain","Phases","Period ns","p01 ns","p99 ns","Min tap","Max tap","Frozen","Spinning mean"],rings),
        "", "## Receive timing", "",
        "The baseline and quadrature cases reuse the previous rising-edge model with ideal trim. "
        "Matched retains 15% of the supply disturbance. The 11-inverter ring uses a calibrated "
        "per-die phase table, ideal wrap counter and two time samples. Each die holds one "
        "target interval uniform across one clock. All receive modes share the same 20 ps RMS "
        "reference jitter and Gaussian rail sequence with 1.5% delay shift per 10 mV. "
        "Independent thermal jitter is 0.15 ps per stage. The rail is constant over one clock "
        "and independent across clocks. Edge ordering near a reference boundary uses the same local scale. "
        "No counter slip, bubble or metastability penalty is included.",
        "", "ring-counter uses nominal calibrated duration for all wraps. ring-lag estimates speed "
        "from the previous pair of sampled clock edges. ring-two-refs uses both edges bracketing "
        "the event, so its estimate arrives after the next reference. It assumes exact clock spacing "
        "apart from the modeled input jitter. ring-wrap-oracle assumes an independent perfect time "
        "anchor at the latest ring wrap. A digital wrap count alone cannot provide that anchor. "
        "The precision column is pooled within-die standard deviation divided by sqrt(shots). "
        "The mean column includes bias.", "",
        *table(["PVT","mV","Mode","Single","Mean","Precision"],tdc),
        "", "The precision column assumes independent shots and can be misleading for "
        "correlated sequences, especially ring-lag. Use the measured mean RMS to compare bursts.",
        "", "### Supply-only sensitivity", "",
        "First-order RMS is span × fractional sensitivity / sqrt(3) for uniform phase, "
        "excluding quantization, thermal and reference error. A common frequency shift across "
        "all wraps integrates for the whole signal interval. The final column needs an independent "
        "wrap time anchor. Its low error cannot be credited to a free counter.", "",
        *table(["PVT","mV","Full clock or ring counter","Quad","Matched","Ideal last wrap"],supply),
        "", "## Transmit timing", "",
        "Commanded absolute edges are separated by 256.37 nominal 65.1043 ps ticks, starting at "
        "a random offset. Nearest uses the closer physical transition. DS accumulates the local "
        "fraction with a 12-bit integer residue initialized at half scale. For equal steps the "
        "carry error is the first difference of bounded residue, up to fractional rounding. "
        "Unequal physical steps weight this error differently. A constant fractional request "
        "can produce periodic tones. Interval RMS measures edge-to-edge period error. "
        "The low band includes DC and FFT bins up to 0.05 cycles/edge over the 100 samples.",
        "", "65ps is an ideal separate uniform tap grid. Native uses the 11-inverter ring's actual "
        "calibrated nonuniform edges. Both isolate quantization. Noisy adds jitter, thermal noise "
        "and a supply delay proportional to time since the nominal reference boundary, with "
        "ideal per-clock re-anchoring and sufficient scheduling lead. This is a sensitivity model, "
        "not a demonstrated feedback loop. Noisy transmit deadlines may use different instantaneous "
        "reference phases from the receiver. No protocol error rate is inferred from RMS alone.", "",
        *table(["PVT","mV","Mode","Edge","Mean","Interval","Low band"],dtc),
        "", "### Repeated fractional offset", "",
        "The same random fractional offset repeats for each die on an ideal uniform 65.1043 ps "
        "grid with no rail or clock noise. Nearest creates a fixed bias. Error feedback trades "
        "that bias for alternating interval errors. The bound for the mean is half a tap divided "
        "by the shot count plus half a 12-bit fractional step. It applies only to uniform taps.", "",
        *table(["Mode","Edge","Mean","Interval","Low band"],fixed_offset(n,shots))]
    return "\n".join(lines)+"\n"


if __name__ == "__main__":
    result = run()
    dest = Path(__file__).resolve().parents[1]/"docs"/"history"/"RING_DS_BUDGET.md"
    dest.write_bytes(report(result).encode("utf8"))
    for group in result:
        for row in group:
            if row[0]=="SS" and (isinstance(row[1],str) or row[1]==10):
                print(" ".join(f"{v:.4f}" if isinstance(v,float) else str(v) for v in row))
    print("rows", *map(len,result), dest.name)
