"""Post-route equivalence. Expose every SRAM pin symmetrically on both sides."""
from pathlib import Path
import subprocess
import sys
from sim.bench import RTL, ROOT

TOP='tt_um_transducer_top'
MACRO='RM_IHPSG13_1P_512x32_c2_bm_bist'


def script(sources):
    def design(name, files):
        return f"""
read_verilog -sv src/sram_bb.v {files}
hierarchy -check -top {TOP}
proc
flatten
select -assert-count 4 t:{MACRO}
expose -evert t:{MACRO}
select -assert-none t:{MACRO}
# Each lane keeps its own copy of the pad synchronizer. Merge equal copies on
# both sides, or only the netlist without RTL attributes would merge them.
setattr -unset keep c:*
opt_clean
opt -full
memory_map
opt -full
techmap
opt -full
splitnets
check -assert
rename {TOP} {name}
dffunmap
write_json build/{name}.json
design -reset
"""
    return design('gold','build/function.v '+' '.join(sources))+design('gate','build/routed.v')


def compare(root):
    import json
    designs={}
    for name in ('gold','gate'):
        module=json.loads((root/f'build/{name}.json').read_bytes())['modules'][name]
        cells=module['cells']
        regs={}
        for cell in list(cells):
            obj=cells[cell]
            if 'DFF' not in obj['type']:
                continue
            assert obj['type'] in ('$_DFF_P_', '$_DFF_N_')
            ports=obj['connections']
            assert ports['C']==module['ports']['clk']['bits']
            q,=ports['Q']
            assert q not in regs
            regs[q]=(obj['type'],ports['D'][0])
            del cells[cell]
        assert regs and len(module['ports'])==76
        names={k:v['bits'][0] for k,v in module['netnames'].items()
               if not v['hide_name'] and len(v['bits'])==1 and v['bits'][0] in regs}
        designs[name]=(module,regs,names)
    gold,gate=[designs[k] for k in ('gold','gate')]
    pairs={(gold[2][k],gate[2][k]) for k in gold[2].keys() & gate[2].keys()}
    for i,(module,regs,names) in enumerate((gold,gate)):
        assert len(pairs)==len(regs) and {pair[i] for pair in pairs}==regs.keys(), (len(pairs),len(regs))
        assert all(gold[1][x][0]==gate[1][y][0] for x,y in pairs)
        for port,direction,bits in [
             ('state_q','input',[pair[i] for pair in sorted(pairs)]),
             ('state_d','output',[regs[pair[i]][1] for pair in sorted(pairs)])]:
            assert port not in module['netnames']
            module['ports'][port]=dict(direction=direction,bits=bits)
            module['netnames'][port]=dict(hide_name=0,bits=bits,attributes={})
    print('Bijection including clock edge, DFFs',len(pairs),flush=True)
    (root/'build/cuts.json').write_text(json.dumps({'modules':{k:v[0] for k,v in designs.items()}}))
    (root/'build/negedge.json').write_text(json.dumps([i for i,(x,y) in enumerate(sorted(pairs)) if gold[1][x][0]=='$_DFF_N_']))
    return reset_base(root) or invariant(root)


def reset_base(root):
    import json
    g=json.loads((root/'build/cuts.json').read_bytes())['modules']['gold']
    qs=g['ports']['state_q']['bits']
    size=len(qs)
    neg=json.loads((root/'build/negedge.json').read_text())
    # V2 has no falling-edge launch register. V3 has exactly one.
    assert len(neg)==int(any("subcycle" in k for k in g["netnames"] if "sc_ref_line" in k) or
                         any("subcycle.sc_" in k for k in g["netnames"]))
    j=neg[0] if neg else None
    args=[f'input [{size-1}:0] q0']
    body=[]
    # Two synchronous reset rising edges separated by the replica launch falling edge.
    # Inputs and SRAM contents shared across designs but free on every edge.
    for step in range(3):
        pins=[]
        for idx,(key,port) in enumerate(g['ports'].items()):
            if port['direction']!='input' or key=='state_q':continue
            if key=='rst_n':wire="1'b0"
            elif key=='clk':wire="1'b0" if step==1 else "1'b1"
            else:
                wire=f'i{step}_{idx}'
                args.append(f"input [{len(port['bits'])-1}:0] {wire}")
            pins.append(f'.\\{key} ({wire})')
        for side in ['gold','gate']:
            prev=side+str(step) if step else 'q0'
            wire=side+'d'+str(step)
            nxt=side+str(step+1)
            body.append(f'wire [{size-1}:0] {wire}, {nxt};')
            body.append(f"{side} {side}_stage{step} ({', '.join(pins)},.state_q({prev}),.state_d({wire}));")
            a,b=(prev,wire) if step==1 else (wire,prev)
            if j is None:
                body.append(f"assign {nxt}={a};")
                continue
            pieces=([f'{a}[{size-1}:{j+1}]'] if j+1<size else [])+[f'{b}[{j}]']+([f'{a}[{j-1}:0]'] if j else [])
            body.append(f"assign {nxt}={{"+','.join(pieces)+'};')
    (root/'build/base.v').write_text('module base('+','.join(args)+',output bad);\n'+'\n'.join(body)+'\nassign bad=gold3!=gate3;\nendmodule\n')
    cmd="""read_json build/cuts.json
read_verilog build/base.v
hierarchy -check -top base
flatten
opt -full
check -assert
sat -verify -prove bad 0
"""
    (root/'build/base.ys').write_text(cmd)
    return subprocess.call(['yosys','-ql','build/base.log','build/base.ys'],cwd=root)


def invariant(root):
    import json
    g=json.loads((root/'build/cuts.json').read_bytes())['modules']['gold']
    qs=g['ports']['state_q']['bits']
    names=g['netnames']
    def width(port):return str(len(port['bits'])-1)
    inputs=[(k,p) for k,p in g['ports'].items() if p['direction']=='input']
    args=[f'input [{width(p)}:0] i{j}' for j,(k,p) in enumerate(inputs)]
    ports=[f'.\\in_{k} (i{j})' for j,(k,p) in enumerate(inputs)]
    rst='i'+str([k for k,_ in inputs].index('rst_n'))
    q='i'+str([k for k,_ in inputs].index('state_q'))
    def valid(bus):
        return ' && '.join('('+' || '.join(f"{bus}[{qs.index(names[f'cfg[{lane}][{i}]']['bits'][0])}]" for i in range(8,13))+')' for lane in range(4))
    m=f"""module proof({', '.join(args)}, output bad);
wire [{len(qs)-1}:0] nd;
wire trigger;
miter pair({', '.join(ports)},.gold_state_d(nd),.trigger(trigger));
wire pre={valid(q)};
wire post={valid('nd')};
assign bad=(!{rst} && !post) || (pre && (trigger || !post));
endmodule
"""
    (root/'build/proof.v').write_text(m)
    cmd="""read_json build/cuts.json
miter -equiv -make_outputs -flatten gold gate miter
read_verilog build/proof.v
hierarchy -check -top proof
flatten
opt -full
check -assert
sat -verify -prove bad 0 -show-ports -dump_json build/invbad2.json
"""
    (root/'build/proof.ys').write_text(cmd)
    return subprocess.call(['yosys','-ql','build/proof.log','build/proof.ys'],cwd=root)


def run(root=ROOT,sources=RTL):
    path=root/'build/post_pnr.ys'
    path.write_text(script(sources))
    subprocess.run(['yosys','-ql','build/post_pnr.log','build/post_pnr.ys'],cwd=root,check=True)
    return compare(root)


if __name__=='__main__':
    sys.exit(run())
