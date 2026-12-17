"""One textual mutation per isolated source tree. A compile error is never a kill."""
import contextlib
import io
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sim.bench import ROOT,RTL
from sim.test_slice5a_zerobubble import vectors as fast
from sim.test_period_estimator import vectors as periods
from sim.test_4lane_concurrent import vectors as four
from sim.test_timed_spacing import spacing_vectors

FILES=dict(zip(('top','lane','period'),RTL))
# Labels, unique source tokens, replacement tokens.
CATALOG={
'lane':[
 ('intrusive OE','cfg_drive && !cfg_oracle_mode','cfg_drive && cfg_oracle_mode'),
 ('rewrite witness','next_check && !divergence_flag','next_check && divergence_flag == divergence_flag'),
 ('ignore witness','if (mismatch) begin','if (!mismatch) begin'),
 ('wrong pin edge','edge_level ? E_PIN_RISE : E_PIN_FALL','edge_level ? E_PIN_FALL : E_PIN_RISE'),
 ('swap queue tail','? edge_tail : pin_in','? pin_in : edge_tail'),
 ('drop busy edge','fresh && (pending != 0 || queued)','fresh && queued'),
 ('late overflow','!pop_edge && edge_count == 2','!pop_edge && edge_count == 3'),
 ('early deadline','cfg_fast ? timer == 0','cfg_fast ? timer == 1'),
 ('short reload',"cfg_fast ? w_reload - 12'd1","cfg_fast ? w_reload - 12'd2"),
 ('prefetch late','timer == 2 && evt','timer == 1 && evt'),
 ('wrong prediction','bit_cnt == 0 ?\n                                    E_TIMER_LAST_BIT','bit_cnt != 0 ?\n                                    E_TIMER_LAST_BIT'),
 ('missing squash','spec[0] && !issue && tag[3] == pin_in','spec[0]'),
 ('bad CAM tag','cam_key[k] == key','cam_key[k][8:4] == key[8:4]'),
 ('skip slot 3','cam_valid[cam_slot] <= cam_valid_in','cam_valid[cam_slot] <= cam_valid_in && cam_slot!=3'),
 ('spec beats CAM','cam_hit ? hot : table_data','cam_hit && !spec[1] ? hot : table_data'),
 ('false SRAM enable','demand || prefetch','issue || prefetch'),
 ('CAM mux','hit[0] ? cam_word[0]','hit[0] ? cam_word[1]'),
 ('bypass stale bit','bypass ? edge_level : sample_q','bypass ? sample_q : edge_level'),
 ('emit on request','cfg_emit && retire','cfg_emit && demand'),
 ('broken CRC',"16'h1021","16'h1020"),
 ('late busy read','pending <= {pending[0],demand}','pending <= {demand,pending[0]}'),
],
'top':[
 ('WEN unlocked','wire write = !run && last','wire write = last'),
 ('lane broadcast','write && select_lane[i];\n        wire stimulus','write;\n        wire stimulus'),
 ('wrong address',"wr ? payload[8:0]","wr ? payload[9:1]"),
 ('bad SRAM data','always @(posedge clk) wdata <= {ui_in,payload[39:16]}','always @(posedge clk) wdata <= {ui_in,payload[38:15]}'),
 ('stale halt','diverged[1] || mismatch[1];','diverged[1];'),
 ('budget overrun','steps < cfg_eq_budget','steps <= cfg_eq_budget'),
 ('invert feedback','(lfsr[0] ? cfg_lfsr_poly','(!lfsr[0] ? cfg_lfsr_poly'),
 ('zero counter',"steps <= steps + 1'b1","steps <= steps + 1'b0"),
 ('wrong seed','cfg_lfsr_seed <= payload[15:0]','cfg_lfsr_seed <= payload[16:1]'),
 ('omit failure count',"failures <= failures + 1'b1","failures <= failures + 1'b0"),
 ('wrong token mask','lane_emit_sync & link_cfg[i][5:2]','lane_emit_sync & link_cfg[i][4:1]'),
 ('wrong TX lane','tx_push(push && select_lane[i])','tx_push(push && select_lane[0])'),
 ('bad upper mux',"ui_in[3] ? 3 : ui_in[2] ? 2","ui_in[3] ? 2 : ui_in[2] ? 3"),
 ('pace too slow',"paced ? cfg_spacing - 1'b1","paced ? cfg_spacing"),
],
'period':[
 ('false lock','confidence >= 6','confidence >= 5'),
 ('glitch passes','prev == pin_in && level != pin_in','level != pin_in'),
 ('period plus one','pe_period <= age;',"pe_period <= age + 1'b1;"),
 ('age wraps','else if (&age)',"else if (age == 16'hfffe)"),
 ('omit timeout','pe_timeout <= 1;','pe_timeout <= 0;'),
 ('lost overrun','pe_overrun <= seen;','pe_overrun <= 0;'),
 ('inverted idle','longest <= age;\n                    pe_idle_level <= level;', 'longest <= age;\n                    pe_idle_level <= !level;'),
 ('blind to harmonics','pe_period != 0 && !odd_span','pe_period != 0 && odd_span'),
 ('reject plus one','phase <= 1 || boundary','phase == 0 || boundary'),
 ('stale clear','!rst_n || clear || !arm','!rst_n || !arm'),
]}


def execute(cmd,wd):
    p=subprocess.run(cmd,cwd=wd,capture_output=True,text=True,timeout=150)
    return p.returncode,p.stdout+p.stderr


def experiment(job,base):
    unit,label,old,new=job
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        d=Path(tmp)
        for f in [*RTL,'src/sram_bb.v',f'formal/{unit}_formal.sby']:
            (d/f).parent.mkdir(exist_ok=True,parents=True)
            shutil.copy(ROOT/f,d/f)
        path=d/FILES[unit]
        if old:
            s=path.read_text()
            # Do not edit the property block.
            body,tail=s.split(chr(96)+'ifdef FORMAL',1)
            assert body.count(old)==1,(label,body.count(old))
            path.write_text(body.replace(old,new)+chr(96)+'ifdef FORMAL'+tail)
        rc,proof=execute(['sby','-f','-d','check',f'{unit}_formal.sby','quick'],d/'formal')
        fail=rc==2 and 'Assert failed' in proof and 'DONE (FAIL' in proof
        assert fail or (rc==0 and 'DONE (PASS' in proof),proof[-1400:]
        benches={'period':['period'],'lane':['fast','four'],'top':['four','spacing','fast']}[unit]
        killed=[]
        for b in benches:
            tb={'four':'pins','spacing':'pins'}.get(b,b)
            fname={'period':'period.txt','fast':'fast.hex','pins':'pins.hex'}[tb]
            shutil.copy(base/b,d/fname)
            if not (d/(tb+'.vvp')).exists():
                rc,log=execute(['iverilog','-g2012','-DFUNCTIONAL','-DSIM','-s','tb_'+tb,
                        '-o',tb+'.vvp',*RTL,*sorted((ROOT/'test/sram_model').glob('*.v')),
                        ROOT/f'test/tb_{tb}.v'],d)
                assert rc==0,log
            rc,log=execute(['vvp','-N',tb+'.vvp'],d)
            if rc!=0:
                assert 'FATAL:' in log and 'row ' in log or 'FATAL:' in log and 'cycle=' in log,log
                killed.append(b)
            else:
                assert 'PASS' in log,log
        assert old or not (fail or killed),('baseline broken',unit,proof,killed)
        return (unit,label,'FAIL' if fail else 'PASS',','.join(killed) or 'PASS',bool(fail or killed))


def main():
    jobs=[(unit,*row) for unit,items in CATALOG.items() for row in items]
    assert len(jobs)>=35
    with tempfile.TemporaryDirectory() as path:
        base=Path(path)
        with contextlib.redirect_stdout(io.StringIO()):
            fast(base/'fast',3500)
            periods(base/'period',8)
            four(base/'four',2)
            spacing_vectors(base/'spacing')
        with ThreadPoolExecutor(max_workers=3) as pool:
            for item in pool.map(lambda j:experiment(j,base),[(u,'clean','','') for u in FILES]):
                print(item,flush=True)
            rows=[]
            for item in pool.map(lambda j:experiment(j,base),jobs):
                print(item,flush=True)
                rows.append(item)
    n=sum(r[-1] for r in rows)
    result=f'Killed {n}/{len(rows)} ({100*n/len(rows):.2f}%).'
    print(result)
    lines=['# Mutation results','',result,'',
        'Three unmodified controls passed both checks. Each source copy gets one change before the formal block. '
        'Every mutant runs Bitwuzla bounded checking (5 clocks for lane/period, 10 for top) and at least one Icarus replay. '
        'FAIL denotes an assertion counterexample. A bench name denotes a mismatched row. '
        'Compiler and tool failures abort the run. A bounded PASS does not establish correctness. '
        'The score applies to this fixed catalog only.','',
        '| ID | Module | Injected fault | BMC | Failing benches | Result |','|---:|---|---|---|---|---|']
    for i,(u,name,formal,tests,dead) in enumerate(rows,1):
        lines.append(f'| {i} | {u} | {name} | {formal} | {tests} | {"killed" if dead else "survived"} |')
    (ROOT/'docs/MUTATION_REPORT.md').write_bytes(('\n'.join(lines)+'\n').encode())
    assert n==len(rows),[r for r in rows if not r[-1]]


if __name__=='__main__':
    main()
