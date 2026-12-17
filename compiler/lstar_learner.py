"""Active binary Mealy L*. The only device interfaces are MQ and EQ callbacks."""
from dataclasses import dataclass
from model.transducer_sim import pack_word, E_TIMER_LAST_BIT, M_TIMER, M_AUX

BITS = '01'
PERIOD = 8
FIRST = 12
BOOT = 31


@dataclass(frozen=True)
class Counterexample:
    stimulus: str
    witness: int

    def prefix(self, machine):
        cycle = self.witness >> 16
        if cycle < FIRST or (cycle-FIRST) % PERIOD:
            raise ValueError("witness is outside a response boundary")
        i = (cycle-FIRST)//PERIOD
        if i >= len(self.stimulus):
            raise ValueError("witness past transaction")
        q = 0
        for bit in self.stimulus[:i]:
            q, _ = machine[q][int(bit)]
        expected = machine[q][int(self.stimulus[i])][1]
        packed = (cycle << 16 | q << 11 | E_TIMER_LAST_BIT << 8 |
                  expected << 7 | (1-expected) << 6)
        if self.witness != packed:
            raise ValueError(f"inconsistent hardware witness {self.witness:08x} vs {packed:08x}")
        return self.stimulus[:i+1]


def hypothesis_image(machine):
    """Two level-specific actions per state plus one wildcard startup rule."""
    if not 1 <= len(machine) <= BOOT:
        raise ValueError("need state 31 for startup alignment")
    image = [0]*512
    for b in range(2):
        image[BOOT*16+b*8+E_TIMER_LAST_BIT] = pack_word(
            0, timer_reload=FIRST-2, event_mask=M_TIMER)
    for state,row in enumerate(machine):
        for bit,(nxt,out) in enumerate(row):
            image[state*16+bit*8+E_TIMER_LAST_BIT] = pack_word(
                nxt,pin_cmd=1+out,timer_reload=PERIOD,event_mask=M_TIMER)
    return image


def stimulus_image():
    """One FIFO byte per binary symbol, using the low bit."""
    image = [0]*512
    for level in (0,8):
        image[level+4] = pack_word(1,datapath_op=4,event_mask=M_TIMER)
        image[16+level+E_TIMER_LAST_BIT] = pack_word(0,pin_cmd=3,event_mask=M_AUX)
    return image


class Learner:
    def __init__(self, membership, equivalence):
        self.mq = membership
        self.eq = equivalence
        self.cache = {'': ''}
        self.s = ['']
        self.e = list(BITS)
        self.queries = 0
        self.rounds = 0
        self.history = []

    def ask(self, word):
        if word not in self.cache:
            output = self.mq(word)
            self.queries += 1
            if len(output)!=len(word) or set(output)-set(BITS):
                raise ValueError("invalid output from membership device")
            for n in range(1,len(word)+1):
                if self.cache.setdefault(word[:n],output[:n]) != output[:n]:
                    raise ValueError("non-deterministic reset or response")
        return self.cache[word]

    def row(self, prefix):
        return tuple(self.ask(prefix+suffix)[len(prefix):] for suffix in self.e)

    def close(self):
        while True:
            reps = {}
            for p in self.s:
                reps.setdefault(self.row(p),p)
            missing = next((p+a for p in self.s for a in BITS
                            if self.row(p+a) not in reps),None)
            if missing is not None:
                self.s.append(missing)
                continue

            # Equal rows must remain equal after every input. Add the
            # separating suffix, including its distinguishing first letter.
            extra = None
            for p in self.s:
                q = reps[self.row(p)]
                for a in BITS:
                    left,right = self.row(p+a),self.row(q+a)
                    if left != right:
                        i = next(i for i in range(len(left)) if left[i]!=right[i])
                        extra = a+self.e[i]
                        break
                if extra:
                    break
            if extra:
                self.e.append(extra)
                continue

            ids = {row:i for i,row in enumerate(reps)}
            return tuple(tuple((ids[self.row(p+a)],int(self.ask(p+a)[-1]))
                               for a in BITS) for p in reps.values())

    def learn(self):
        while self.rounds < BOOT:
            model = self.close()
            self.rounds += 1
            failure = self.eq(model)
            if failure is None:
                return model
            prefix = failure.prefix(model)
            # Re-execute the precise failing prefix from reset through RTL.
            if int(self.ask(prefix)[-1]) != ((failure.witness >> 6) & 1):
                raise ValueError("membership replay disagrees with witness")
            self.history.append((len(model),prefix,failure.witness))
            old = len(self.s)
            for i in range(1,len(prefix)+1):
                if prefix[:i] not in self.s:
                    self.s.append(prefix[:i])
            if len(self.s)==old:
                raise RuntimeError("counterexample did not refine the table")
        raise RuntimeError("exhausted hardware state budget")
