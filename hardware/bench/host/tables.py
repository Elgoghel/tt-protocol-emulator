"""Mealy machine to V2 SRAM and back out to Verilog.

A machine is a tuple of rows. row[bit] = (next state, reply). State 0 is reset.

Both programs are edge-clocked compact rules in lane 0, using V2's own pads:
UIO0 reply out, UIO1 MOSI, UIO2 SCLK, UIO3 CS_N, UIO5 observed reply.

Clone, 3 words per state (170 states fit in 512 words):
    S[q]  SCLK rise, MOSI selects one of two words: drive reply, go to E[q']
    E[q]  SCLK fall: go to S[q]
Shadow, at most 5 words per state:
    S[q]    SCLK rise: go to F[q',y]
    F[q,y]  SCLK fall: expect y, start comparing, timer = window
    H[q]    timer: stop comparing, go to S[q]
The device's reply edge comes from another clock domain and lands anywhere in
SCLK high, so it is never compared there. The window opens after SCLK falls and
closes before the next rise, when the reply is required to be still.
"""
from compiler.runtime import compact_config, configure, link, packet
from compiler.table_asm import StrideTable

RISE, FALL, LAST = 2, 3, 5
RELEASE = 4
EDGE, TIMER = 2, 1


def clone_table(m):
    t = StrideTable()
    for q in range(len(m)):
        t.state(("S", q), 1)
    for q in range(len(m)):
        t.state(("E", q), 0)
    for q, row in enumerate(m):
        for bit, (nxt, out) in enumerate(row):
            t.rule(("S", q), ("E", nxt), RISE, bit, pin=1 + out, mask=EDGE)
        t.rule(("E", q), ("S", q), FALL, mask=EDGE)
    return t


def shadow_table(m, window):
    if not 3 <= window < 2048:
        raise ValueError(f"comparison window of {window} clocks: slow the bus down")
    t = StrideTable()
    replies = sorted({edge for row in m for edge in row})
    for q in range(len(m)):
        t.state(("S", q), 1)
    for edge in replies:
        t.state(("F", *edge), 0)
    for q in {q for q, _ in replies}:
        t.state(("H", q), 0)
    for q, row in enumerate(m):
        for bit, edge in enumerate(row):
            t.rule(("S", q), ("F", *edge), RISE, bit, mask=EDGE)
    for q, y in replies:
        t.rule(("F", q, y), ("H", q), FALL, pin=1 + y, reload=window, mask=TIMER)
        t.rule(("H", q), ("S", q), LAST, pin=RELEASE, mask=EDGE)
    return t


def program(table, shadow):
    """Halted image for lane 0. Lanes 1 to 3 released, so UIO4 is the fault pin."""
    return (packet(0) + configure(14, drive=False) +
            configure(1, mask=EDGE, idle=None, oracle=shadow, split=shadow) + link(1) +
            compact_config(0, table, initial=("S", 0), restart=("S", 0), clock=2, sample=1,
                           trigger=3, level=1, hold=True, stream=False))


def walk(m, word, q=0):
    out = ""
    for x in word:
        q, y = m[q][int(x)]
        out += str(y)
    return q, out


def verilog(m, name="learned_device"):
    w = max(1, (len(m) - 1).bit_length())
    rows = "\n".join(f"            {w+1}'d{2*q+b}: {{state,reply}} <= {{{w}'d{n},1'b{y}}};"
                     for q, row in enumerate(m) for b, (n, y) in enumerate(row))
    return f"""// Recovered from bus observations. {len(m)} states.
// CS_N high resets. MOSI is sampled on SCLK rising and MISO answers that edge.
module {name}(input wire sclk, cs_n, mosi, output wire miso);
    reg [{w-1}:0] state;
    reg reply;
    assign miso = cs_n ? 1'bz : reply;
    always @(posedge sclk or posedge cs_n)
        if (cs_n) {{state,reply}} <= 0;
        else case ({{state,mosi}})
{rows}
            default: {{state,reply}} <= 0;
        endcase
endmodule
"""


def testbench(pairs, name="learned_device"):
    """Replay physical transcripts. pairs is [(sent, received), ...]."""
    checks = "\n".join(f"        run({len(a)}, {len(a)}'b{a}, {len(a)}'b{b});" for a, b in pairs)
    return f"""module tb;
    reg sclk = 0, cs_n = 1, mosi = 0;
    wire miso;
    integer i, symbols = 0;
    {name} dut(sclk, cs_n, mosi, miso);
    task run(input integer n, input [63:0] sent, input [63:0] want);
        begin
            #1 cs_n = 0;
            for (i = n-1; i >= 0; i = i-1) begin
                mosi = sent[i]; #1 sclk = 1; #1 sclk = 0;
                if (miso !== want[i]) $fatal(1, "word %b symbol %0d", sent, n-1-i);
                symbols = symbols+1;
            end
            #1 cs_n = 1;
            #1 if (miso !== 1'bz) $fatal(1, "miso driven while deselected");
        end
    endtask
    initial begin
{checks}
        $display("PASS {len(pairs)} words %0d symbols", symbols);
        $finish(0);
    end
endmodule
"""
