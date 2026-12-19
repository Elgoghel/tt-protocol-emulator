"""Recover a synchronous binary Mealy transducer from observations only."""
import itertools
import json
from pathlib import Path

ROOT = Path("docs/phase6/recovered")


def walk(m, q, word):
    out = ''
    for x in word:
        q, y = m[q][int(x)]
        out += str(y)
    return q, out


def certificate(m):
    access = {0: ''}
    queue = [0]
    for q in queue:
        for x,(nxt,y) in enumerate(m[q]):
            assert 0 <= nxt < len(m) and y in (0,1)
            if nxt not in access:
                queue.append(nxt)
                access[nxt] = access[q]+str(x)
    pairs = []
    for i,j in itertools.combinations(range(len(m)),2):
        queue = [(i,j,'')]
        seen = {(i,j)}
        for a,b,w in queue:
            for x in (0,1):
                (u,y),(v,z) = m[a][x],m[b][x]
                if y != z:
                    pairs.append([i,j,w+str(x)])
                    break
                if (u,v) not in seen:
                    seen.add((u,v))
                    queue.append((u,v,w+str(x)))
            else:
                continue
            break
        else:
            raise AssertionError(f'equivalent states {i} and {j}')
    return dict(access=[access[q] for q in range(len(m))], pairs=pairs)


def verify(obj):
    m = obj['machine']
    assert len(m) == len(obj['access'])
    assert all(walk(m,0,w)[0]==i for i,w in enumerate(obj['access']))
    required = set(itertools.combinations(range(len(m)),2))
    for a,b,w in obj['pairs']:
        required.remove((a,b))
        assert walk(m,a,w)[1] != walk(m,b,w)[1]
    assert not required


def emit(name, obs):
    ROOT.mkdir(exist_ok=True,parents=True)
    m = obs['machine']
    cert = dict(**obs,**certificate(m))
    verify(cert)
    module = 'recovered_'+name.lower()
    path = ROOT/module
    width = max(1,(len(m)-1).bit_length())
    rows = []
    for i,row in enumerate(m):
        for b,(q,y) in enumerate(row):
            rows.append(f"          {width+1}'d{2*i+b}: begin state <= {width}'d{q}; reply <= 1'b{y}; end")
    rtl = f"""// Transfer one command per rising edge. Reply is valid after that edge.
module {module}(input wire clk, rst_n, symbol, output reg reply);
    reg [{width-1}:0] state;
    always @(posedge clk) begin
        if (!rst_n) begin state <= 0; reply <= 0; end
        else case ({{state, symbol}})
{chr(10).join(rows)}
          default: begin state <= 0; reply <= 0; end
        endcase
    end
endmodule
"""
    path.with_suffix('.v').write_bytes(rtl.encode())
    windows = obs['windows']
    assert len(windows)==2*len(m)
    left = max(a for row in windows for a,b in row.values())
    right = min(b for row in windows for a,b in row.values())
    period = obs['period']*1e3/60
    assert 0 < left < right < period*1000
    cert.update(intersection_ps=[left,right], differential_width_ps=right-left)
    path.with_suffix('.json').write_bytes((json.dumps(cert,indent=2)+'\n').encode())
    # Data is launched relative to the preceding edge. STA checks the next edge.
    sdc = f"""# Times in ns. Loopback-referenced first/last passing samples.
# Launch interval intersection across transitions, both polarities and three corners.
# Differential common eye width {right-left:.3f} ps. No one-way pad delay inferred.
# Only the measured symbol input is constrained. No invented receiver or reset delays.
create_clock -name wire_clk -period {period:.9f} [get_ports clk]
set_input_delay -clock [get_clocks wire_clk] -min {left/1000:.6f} [get_ports symbol]
set_input_delay -clock [get_clocks wire_clk] -max {right/1000:.6f} [get_ports symbol]
"""
    path.with_suffix('.sdc').write_bytes(sdc.encode())
    return module,cert
