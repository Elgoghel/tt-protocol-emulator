"""End-to-end learning, then an independent exhaustive audit of the symbol machines."""
import os
import queue
import random
import shutil
import subprocess
import threading
from pathlib import Path

from compiler.lstar_learner import BOOT, Counterexample, Learner, hypothesis_image, stimulus_image
from compiler.runtime import configure, packet, write_word

ROOT = Path(__file__).resolve().parents[1]


def toolchain():
    env = os.environ.copy()
    cad = Path(env.get("OSS_CAD_SUITE", Path.home()/"tools"/"oss-cad-suite"))
    if (cad/"bin").is_dir():
        env["PATH"] = os.pathsep.join((str(cad/"bin"), str(cad/"lib"), env["PATH"]))
    binaries = [shutil.which(x, path=env["PATH"]) for x in ("iverilog","vvp")]
    assert all(binaries), "Install Icarus or set OSS_CAD_SUITE"
    return env, *binaries


class Hardware:
    def __init__(self, directory, netlist=None, fixture='tb_queries', peer='mystery_devices'):
        self.path = directory
        self.path.mkdir(exist_ok=True, parents=True)
        env, iv, vvp = toolchain()
        sources = [netlist] if netlist else [ROOT/"src/rtl/tt_um_transducer_top.v", ROOT/"src/tt_lane.v", ROOT/"src/tt_period_estimator.v",ROOT/"src/tt_codec.v",ROOT/"src/tt_subcycle_chain.v",ROOT/"src/tt_live.v"]
        subprocess.run([iv,"-g2012","-DFUNCTIONAL","-DSIM","-s",fixture,
                        "-o","chip.vvp",*sources,*sorted((ROOT/"test/sram_model").glob("*.v")),
                        ROOT/f"test/{peer}.v",ROOT/f"test/{fixture}.v"],
                       cwd=directory, env=env,check=True,timeout=60)
        self.proc = subprocess.Popen([vvp,"-N","-i","chip.vvp"], cwd=directory,
                                     stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT,text=True,env=env)
        self.answers = queue.Queue()
        def read():
            for line in self.proc.stdout:
                self.answers.put(line.strip())
            self.answers.put("end of simulator output")
        threading.Thread(target=read,daemon=True).start()

    def close(self):
        try:
            if self.proc.poll() is None:
                self.proc.stdin.write("9 0 0 0\n")
                self.proc.stdin.flush()
                self.proc.wait(timeout=10)
        finally:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait()
            self.proc.stdin.close()
            self.proc.stdout.close()

    def send(self, op, device, n, value):
        self.proc.stdin.write(f"{op} {device} {n} {value:x}\n")
        self.proc.stdin.flush()
        line = self.answers.get(timeout=45)
        if not line.startswith("OK "):
            raise RuntimeError(f"simulator rejected {(op,device,n,value)}: {line}")
        return line.split()[1:]

    def load(self, packets):
        stream = packet(0)+packets
        (self.path/"load.hex").write_text(''.join(f"{c*256+b:03x}\n" for c,b in stream),encoding="ascii")
        assert self.send(0,0,len(stream),0)==["loaded"]

    def query(self, op, device, word):
        res, irq = self.send(op,device,len(word),int(word,2))
        return format(int(res,16),f"0{len(word)}b"), int(irq,16)


def image(lane, words):
    assert len(words)==512
    return [pair for i,w in enumerate(words) for pair in write_word(lane,i,w)]


def random_word(rng, low, high):
    n = rng.randint(low, high)
    return format(rng.getrandbits(n),f"0{n}b")


def discover(hw, device):
    rng = random.Random(0x51A4+device)
    used = set()
    eq_trials = []
    hw.load(image(1,stimulus_image())+configure(1,mask=4,idle=0)+configure(2,drive=False))

    def membership(word):
        used.add(word)
        res,irq = hw.query(1,device,word)
        assert not irq
        return res

    def equivalence(machine):
        # The comparator gets the independent synchronous peer output on
        # pad 5. Its level-indexed transitions consume Lane 0 on pad 0.
        hw.load(image(2,hypothesis_image(machine))+
                configure(2,state=BOOT,mask=1,oracle=True,split=True,source=0))
        trials = [random_word(rng,12,32) for _ in range(256)]
        # Uniform short words underexercise long uninterrupted input runs.
        # Include the former holdout failure, then stress both polarities.
        trials.append("0010110010110111111111111111011101111101010")
        for bit in "01":
            for count in range(1,33):
                trials.append(random_word(rng,4,10)+bit*count+random_word(rng,10,14))
        for i,word in enumerate(trials,1):
            used.add(word)
            _,witness = hw.query(2,device,word)
            if witness:
                eq_trials.append(i)
                hw.load(configure(2,drive=False))
                return Counterexample(word,witness)
        eq_trials.append(len(trials))
        return None

    learner = Learner(membership,equivalence)
    model = learner.learn()
    assert learner.history and len(learner.history)==learner.rounds-1
    for states,word,witness in learner.history:
        print(f"peer={device} states={states} cex={word} witness=0x{witness:08x}",flush=True)
    # Swap physical roles. Lane 1 now emits inputs and Lane 0 must drive
    # the answer itself. The fixture checks every response at the pins.
    table = hypothesis_image(model)
    hw.load(image(1,table)+configure(1,state=BOOT,mask=1,source=2)+
            image(2,stimulus_image())+configure(2,mask=4,idle=0,source=2))
    holdout = random.Random(0xF021+device)
    fresh = set()
    symbols = 0
    while len(fresh)<500:
        word = random_word(holdout,57,72)
        if word in fresh or word in used or word in learner.cache:
            continue
        fresh.add(word)
        response,irq = hw.query(3,device,word)
        assert len(response)==len(word) and irq==0
        symbols += len(word)
    entries = sum(bool(w) for w in table)
    assert entries==2*len(model)+2
    print(f"peer={device} MQ={learner.queries} EQ={learner.rounds} EQ_trials={eq_trials} "
          f"states={len(model)} SRAM={entries}/512 holdout=500 symbols={symbols} mismatches=0",flush=True)
    return model


def audit(directory,models):
    """After process shutdown, inspect the peer circuits under all state/input pairs."""
    env,iv,vvp=toolchain()
    subprocess.run([iv,"-g2012","-s","audit_peers","-o","audit.vvp",
                    ROOT/"test/mystery_devices.v",ROOT/"test/audit_peers.v"],
                   cwd=directory,env=env,check=True)
    raw=subprocess.check_output([vvp,"-N","audit.vvp"],cwd=directory,env=env,text=True)
    for device,model in enumerate(models):
        truth={}
        for line in raw.splitlines():
            if line.strip() and line.strip()[0].isdigit() and len(line.split())==6:
                q,x,*outputs=map(int,line.split())
                truth[q,x]=tuple(outputs[2*device:2*device+2])
        assert len(truth)==32
        todo=[(0,0)]
        seen=set()
        while todo:
            q,h=todo.pop()
            if (q,h) in seen:
                continue
            seen.add((q,h))
            for bit in range(2):
                nq,out=truth[q,bit]
                nh,pred=model[h][bit]
                assert out==pred, (device,q,h,bit)
                todo.append((nq,nh))
        assert len({h for _,h in seen})==len(model)
        # Refine equivalence classes until every learned state is distinct.
        classes=[0]*len(model)
        while True:
            signatures=[tuple((y,classes[d]) for d,y in row) for row in model]
            lookup={k:i for i,k in enumerate(dict.fromkeys(signatures))}
            updated=[lookup[s] for s in signatures]
            if updated==classes:
                break
            classes=updated
        assert len(set(classes))==len(model)
        print(f"peer={device} product_pairs={len(seen)} transitions={2*len(seen)} "
              f"equivalent=yes minimal={len(model)}")


def run(directory,netlist=None):
    hw=Hardware(directory,netlist)
    try:
        models=[discover(hw,i) for i in range(2)]
    finally:
        hw.close()
    assert hw.proc.returncode==0
    audit(directory,models)


def test_active_learning(tmp_path):
    run(tmp_path)


if __name__=="__main__":
    import sys
    run(ROOT/"build"/("lstar-gates" if len(sys.argv)>1 else "lstar"),Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None)
