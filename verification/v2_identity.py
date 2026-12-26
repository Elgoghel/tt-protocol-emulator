"""Prove the timing-closed V2 chip equal, cycle for cycle, to the V2 RTL it replaces.

Induction over the whole flattened chip. Registers with the same name start
equal. New registers start at the expression they stand for. For every such
state, input and SRAM word, all pins, all SRAM ports and all next states agree.
A second proof shows that reset reaches such a state.
"""
from pathlib import Path
import json
import re
import subprocess
import sys

BASE='ec9f06bde8f14e2737472daed5ad9f5068237c51'
TOP='tt_um_transducer_top'
MACRO='RM_IHPSG13_1P_512x32_c2_bm_bist'
FILES=['src/sram_bb.v','src/rtl/tt_um_transducer_top.v','src/tt_lane.v','src/tt_live.v',
       'src/tt_codec.v','src/tt_period_estimator.v']
ROOT=Path(__file__).resolve().parents[1]


def elaborate(d,name,files):
    (d/f'{name}.ys').write_text(f"""
read_verilog -sv {' '.join(files)}
hierarchy -check -top {TOP}
proc
flatten
select -assert-count 4 t:{MACRO}
expose -evert t:{MACRO}
opt_clean
memory_map
opt -full
techmap
opt -full
dffunmap
opt_clean
splitnets
check -assert
rename {TOP} {name}
write_json {name}.json
""")
    subprocess.run(['yosys','-ql',f'{name}.log',f'{name}.ys'],cwd=d,check=True)


def cut(d,name):
    """Turn every register into a state input and a next-state output."""
    m=json.loads((d/f'{name}.json').read_bytes())['modules'][name]
    regs={}
    for cell in [k for k,c in m['cells'].items() if 'DFF' in c['type']]:
        c=m['cells'].pop(cell)
        assert c['type']=='$_DFF_P_' and c['connections']['C']==m['ports']['clk']['bits'],c['type']
        regs[c['connections']['Q'][0]]=c['connections']['D'][0]
    aliases={}
    for k,v in m['netnames'].items():
        if len(v['bits'])==1 and v['bits'][0] in regs and not v['hide_name']:
            aliases.setdefault(v['bits'][0],[]).append(k)
    order=sorted(regs,key=lambda q:min(aliases[q]))
    for port,direction,bits in [('state_q','input',order),('state_d','output',[regs[q] for q in order])]:
        m['ports'][port]=dict(direction=direction,bits=bits)
        m['netnames'][port]=dict(hide_name=0,bits=bits,attributes={})
    return m,[aliases[q] for q in order]


def main(base=BASE):
    d=ROOT/'build/v2_identity'
    d.mkdir(parents=True,exist_ok=True)
    old=[]
    for f in FILES:
        p=d/('old_'+Path(f).name)
        p.write_bytes(subprocess.check_output(['git','show',f'{base}:{f}'],cwd=ROOT))
        old.append(p.name)
    elaborate(d,'gold',old)
    elaborate(d,'gate',['../../'+f for f in FILES])
    gold,gn=cut(d,'gold')
    gate,hn=cut(d,'gate')
    where={n:i for i,names in enumerate(gn) for n in names}
    N,M=len(gn),len(hn)

    def bits(prefix,bus):
        found=[i for n,i in where.items() if re.fullmatch(re.escape(prefix)+r'(\[\d+\])?',n)]
        assert found,prefix
        return [f'{bus}[{i}]' for i in found]

    def meaning(names,bus):
        """The old-chip expression that a new-chip register must hold."""
        for n in names:
            if n in where: return f'{bus}[{where[n]}]'
        for n in names:
            m=re.fullmatch(r'lanes\[\d\]\.(sync_q|last_q)\[(\d)\]',n)
            if m: return f"{bus}[{where[('pad_sync' if m[1]=='sync_q' else 'pad_last')+f'[{m[2]}]']}]"
        on='(('+'|'.join(bits('live_cfg',bus))+') && !'+bits('trace_mode[0]',bus)[0]+')'
        if 'live_on' in names: return on
        if 'live_run' in names: return f"({bits('run',bus)[0]} && {on})"
        raise AssertionError(('unmapped register',names))

    # An idle staging byte has no reader. Compare it only when it is valid.
    staged={}
    for j,names in enumerate(hn):
        for n in names:
            m=re.fullmatch(r'(lanes\[\d\]\.core\.)commit_data\[\d\]',n)
            if m: staged[j]=m[1]+'commit_valid'
    added=re.compile(r'live_on|live_run|lanes\[\d\]\.(sync_q|last_q)\[\d\]')
    fresh=[j for j,names in enumerate(hn) if any(added.fullmatch(n) for n in names)]
    print(f'{N} old registers, {M} new registers, {len(fresh)} new or replicated, '
          f'{len(staged)} compared only while valid',flush=True)

    ins=[k for k,p in gold['ports'].items() if p['direction']=='input' and k!='state_q']
    outs=[k for k,p in gold['ports'].items() if p['direction']=='output' and k!='state_d']
    strip=lambda ports:{k:(p['direction'],len(p['bits'])) for k,p in ports.items() if not k.startswith('state_')}
    assert strip(gold['ports'])==strip(gate['ports']),'ports differ'
    width=lambda k:len(gold['ports'][k]['bits'])

    def stage(tag,s,h,reset=None):
        """One clock of both chips with the same pins and SRAM data."""
        decl,conn=[],[]
        for j,k in enumerate(ins):
            if k=='rst_n' and reset is not None: conn.append(f'.\\{k} (1\'b{reset})'); continue
            decl.append(f'input [{width(k)-1}:0] i{tag}_{j}'); conn.append(f'.\\{k} (i{tag}_{j})')
        body=[f'wire [{N-1}:0] gd{tag}; wire [{M-1}:0] hd{tag};']
        same=[]
        for side,q,nxt in (('gold',s,f'gd{tag}'),('gate',h,f'hd{tag}')):
            o=[]
            for j,k in enumerate(outs):
                body.append(f'wire [{width(k)-1}:0] {side}{tag}_{j};'); o.append(f'.\\{k} ({side}{tag}_{j})')
            body.append(f"{side} {side}_{tag} ({', '.join(conn+o)}, .state_q({q}), .state_d({nxt}));")
        same=[f'gold{tag}_{j}==gate{tag}_{j}' for j in range(len(outs))]
        return decl,body,same

    def related(s,h):
        r=[]
        for j,names in enumerate(hn):
            e=f'{h}[{j}]=={meaning(names,s)}'
            r.append(f"(!{s}[{where[staged[j]]}] || {e})" if j in staged else f'({e})')
        return r

    decl,body,same=stage('0','s','h')
    pre=[f'assign h[{j}]={meaning(names,"s")}'+(f'^(loose[{j}] && !s[{where[staged[j]]}])' if j in staged else '')+';'
         for j,names in enumerate(hn)]
    step=f"module step(input [{N-1}:0] s, input [{M-1}:0] loose, {', '.join(decl)}, output bad);\nwire [{M-1}:0] h;\n"
    step+='\n'.join(pre+body)+'\nassign bad = !(&{'+',\n'.join(same+related('gd0','hd0'))+'});\nendmodule\n'
    # Reset: shared storage starts equal, every new register starts arbitrary.
    rdecl,rbody=[],[f'wire [{M-1}:0] h0;']
    rbody+=[f'assign h0[{j}]='+(f'loose[{j}];' if j in fresh or j in staged else f'{meaning(names,"s")};') for j,names in enumerate(hn)]
    q,h=('s','h0')
    for t in range(4):
        a,b,_=stage(str(t),q,h,0); rdecl+=a; rbody+=b; q,h=f'gd{t}',f'hd{t}'
    base_v=f"module base(input [{N-1}:0] s, input [{M-1}:0] loose, {', '.join(rdecl)}, output bad);\n"
    base_v+='\n'.join(rbody)+'\nassign bad = !(&{'+',\n'.join(related(q,h))+'});\nendmodule\n'
    (d/'cuts.json').write_text(json.dumps({'modules':{'gold':gold,'gate':gate}}))
    jobs=[]
    for name,text in (('step',step),('base',base_v)):
        (d/f'{name}.v').write_text(text)
        (d/f'{name}.ys').write_text(f"""read_json cuts.json
read_verilog {name}.v
hierarchy -check -top {name}
flatten
opt -full
check -assert
sat -verify -prove bad 0 -show-public -dump_json {name}_cex.json
""")
        jobs.append((name,subprocess.Popen(['yosys','-ql',f'{name}.log',f'{name}.ys'],cwd=d)))
    codes={name:p.wait() for name,p in jobs}
    for name,label in (('step','Every clock'),('base','Reset')):
        print(f"{label}: {'proved' if codes[name]==0 else 'FAILED'} (yosys exit {codes[name]})")
    return max(codes.values())


if __name__=='__main__':
    sys.exit(main(*sys.argv[1:]))
