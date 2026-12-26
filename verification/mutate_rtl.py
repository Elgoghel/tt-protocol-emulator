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

FILES=dict(zip(('top','lane','period','codec','chain','live'),RTL))
# Labels, unique source tokens, replacement tokens.
CATALOG={
'chain':[
 ('disable delayed TX','use_chain=cfg_subcycle_en','use_chain=0'),
 ('wrong tap','selected<=desired','selected<=~desired'),
 ('count falls',' count<=total;',' count<=count;'),
 ('halve replica result',"{total,1'b0}","{1'b0,total}"),
 ('no deskew correction','cfg_deskew_en && valid','0 && valid'),
 ('wrong loop pin','returning ? loop_in','returning ? launch'),
],
'lane':[
 ('intrusive OE','cfg_drive && !cfg_oracle_mode','cfg_drive && cfg_oracle_mode'),
 ('rewrite witness','if (!divergence_flag)','if (1)'),
 ('ignore witness','if (mismatch) begin','if (!mismatch) begin'),
 ('wrong pin edge','edge_level ? E_PIN_RISE : E_PIN_FALL','edge_level ? E_PIN_FALL : E_PIN_RISE'),
 ('swap queue tail','? edge_tail : pin_in','? pin_in : edge_tail'),
 ('drop busy edge','fresh && (pending != 0 || queued)','fresh && queued'),
 ('late overflow','!pop_edge && edge_count == 2','!pop_edge && edge_count == 3'),
 ('early deadline','timer_is_zero || (!cfg_fast','timer_is_one || (!cfg_fast'),
 ('short reload',"cfg_fast ? w_reload - 12'd1","cfg_fast ? w_reload - 12'd2"),
 ('prefetch late','timer_is_two && !event_valid','timer_is_one && !event_valid'),
 ('wrong prediction','bit_cnt == 0 ?\n                                    E_TIMER_LAST_BIT','bit_cnt != 0 ?\n                                    E_TIMER_LAST_BIT'),
 ('missing squash','spec[0] && !issue && tag[3] == pin_in','spec[0]'),
 ('bad CAM tag','row && cam_key[k][3:0] == low','row'),
 ('skip slot 3','cam_valid[cam_slot] <= cam_valid_in','cam_valid[cam_slot] <= cam_valid_in && cam_slot!=3'),
 ('spec beats CAM','select_hot ? hot : table_data','select_hot && !spec[1] ? hot : table_data'),
 ('false SRAM enable','demand || prefetch','issue || prefetch'),
 ('CAM mux','hit[0] ? cam_word[0]','hit[0] ? cam_word[1]'),
 ('bypass stale bit','bypass ? edge_level : sample_q','bypass ? sample_q : edge_level'),
 ('emit on request','cfg_emit && retire','cfg_emit && demand'),
 ('broken CRC',"16'h1021","16'h1020"),
 ('late busy read','pending <= {pending[0],demand}','pending <= {demand,pending[0]}'),
],
'top':[
 ('WEN unlocked','wire write = !run && last','wire write = last'),
 ('lane broadcast','wire wr = write && select_lane[i];','wire wr = write;'),
 ('wrong address',"wr ? payload[8:0]","wr ? payload[9:1]"),
 ('bad SRAM data','trace_word : {ui_in,payload[39:16]}','trace_word : {ui_in,payload[38:15]}'),
 ('stale halt','diverged[1] || retire_fault[1];','diverged[1];'),
 ('budget overrun','steps < cfg_eq_budget','steps <= cfg_eq_budget'),
 ('invert feedback','(lfsr[0] ? cfg_lfsr_poly','(!lfsr[0] ? cfg_lfsr_poly'),
 ('zero counter',"steps_next = steps + 1'b1","steps_next = steps + 1'b0"),
 ('wrong seed','cfg_lfsr_seed <= payload[15:0]','cfg_lfsr_seed <= payload[16:1]'),
 ('omit failure count',"failure_pending<=mismatch[1]","failure_pending<=0"),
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


CATALOG['codec']=[
 ('NRZI inverted','din ? line : !line','din ? !line : line'),
 ('no NRZI','nrzi=mode[1:0]==1','nrzi=0'),
 ('Manchester wrong second','half ? !held','half ? held'),
 ('no Manchester','man=mode[1:0]==2','man=0'),
 ('unlatched Manchester','held<=din','held<=!din'),
 ('RX half swapped','man ? first','man ? !first'),
 ('decode toggles','sense==prev : man','sense!=prev : man'),
 ('missing insert','stuff && tx_run==limit','stuff && tx_run>limit'),
 ('early discard','stuff && rx_run==limit','stuff && rx_run>=limit-1'),
 ('USB wrong threshold','mode[2]?6:5','mode[2]?5:5'),
 ('CAN wrong threshold','mode[2]?6:5','mode[2]?6:6'),
 ('stuff repeats','insert ? !line','insert ? line'),
 ('no hold','!insert && !(man && half)','1'),
 ('drop RAW','!discard && (!man || half)','!discard && half'),
 ('bad CRC5',"16'h001f","16'h000f"),
 ('bad CRC8',"16'h00ff","16'h007f"),
 ('bad CRC15',"16'h7fff","16'h3fff"),
 ('bad CRC16',"16'hffff","16'h7fff"),
 ('wrong CRC seed','initial_crc & mask','~initial_crc & mask'),
 ('wrong CRC direction','mode[5] ? sum>>1','!mode[5] ? sum>>1'),
 ('wrong CRC feedback','mode[5] ? sum[0]','!mode[5] ? sum[0]'),
 ('corrupt CRC polynomial','mix ? polynomial','mix ? ~polynomial'),
 ('no serial feedback','datum ^ (mode','datum & (mode'),
 ('no TX CRC','valid : ready','valid : 0'),
 ('bad edge history','prev<=sense','prev<=!sense'),
 ('no half toggle','half<=!half','half<=half'),
 ('RX Manchester held','first<=sense','first<=0'),
 ('initial line low','line<=1','line<=0'),
 ('insert sets error','if (discard && sense==prev)','if (discard)'),
 ('wrong USB reset','mode[2] && !dout','mode[2] && dout'),
]
CATALOG['lane'] += [
 ('no bitmap','cov_bitmap[state]<=1','cov_bitmap[state]<=0'),
 ('off by one bitmap','cov_bitmap[state]','cov_bitmap[state+1]'),
 ('negated offset','? fine_offset','? -fine_offset'),
 ('wrong sweep state','sweep[4:0]==state','sweep[4:0]!=state'),
 ('ignore enable','sweep[5] &&','!sweep[5] &&'),
 ('bad base command',"{w_dtc_tap,3'b0}","{w_dtc_tap,3'b1}"),
]
CATALOG['top'] += [
 ('prefix reverse bit','prefix[next_used[5:0]]','prefix[~next_used[5:0]]'),
 ('wrong prefix count','next_used<prefix_len','next_used<=prefix_len'),
 ('wide disabled','wide<=cfg_byte[7]','wide<=0'),
 ('Galois feedback',"32'h80200003","32'h80200002"),
 ('wide wrong bit',' : random32[0]', ' : random32[1]'),
 ('zero wide seed','random32<=seed32','random32<=0'),
 ('ignore trace arm','34: trace_mode[i]<=cfg_byte[0]','34: trace_mode[i]<=0'),
 ('trace overwrite','trace_valid && !frozen','trace_valid && 1'),
 ('late freeze','frozen<=remaining==1','frozen<=remaining==0'),
 ('missing trigger','trigger=|trace_word[15:12]','trigger=0'),
 ('stuck pointer',"ptr<=ptr+1'b1","ptr<=ptr"),
 ('wrong trace data','trace_word<={uio_in','trace_word<={ui_in'),
 ('bad trace read','index==19 && trace_mode','index==18 && trace_mode'),
 ('wrong trace slot','recording[i] ? ptr','recording[i] ? ~ptr'),
 ('lost trigger index','remaining<=post_depth','remaining<=post_depth+1'),
 ('wrong trace tick',"cycle_low<=cycle_low+1'b1","cycle_low<=cycle_low-1'b1"),
 ('wrong mode','35: mode<=cfg_byte','35: mode<=~cfg_byte'),
 ('bad offset index','index==32','index==31'),
 ('bad coverage bank','reply<=coverage[bank]','reply<=~coverage[bank]'),
]


CATALOG['live']=[
 ('wrong CAN polynomial',"16'h4599","16'h4598"),
 ('wrong token polynomial',"16'h0014","16'h0015"),
 ('wrong USB16 polynomial',"16'ha001","16'ha000"),
 ('skip FIFO writes','fifo[wr]<=data','fifo[wr]<=~data'),
 ('stuck write pointer','wr<=!wr','wr<=wr'),
 ('stuck read pointer','rd<=!rd','rd<=rd'),
 ('one slot only','space = count!=2','space = count==0'),
 ('off-by-one pop','take && pos==7','take && pos==6'),
 ('flip TX order','fifo[rd][pos]','fifo[rd][7-pos]'),
 ('truncate field','left<=length','left<=length-1'),
 ('wrong CAN limit',"streak == (usb ? 3'd6 : 3'd5","streak == (usb ? 3'd6 : 3'd4"),
 ('wrong USB limit',"streak == (usb ? 3'd6 : 3'd5","streak == (usb ? 3'd5 : 3'd5"),
 ('drop NRZI','symbol ? line : !line','symbol ? !line : line'),
 ('corrupt CRC input','mix = raw ^','mix = !raw ^'),
 ('wrong USB init',"16'd31","16'd30"),
 ('wrong CAN count',': 15;',': 14;'),
 ('wire inversion',': symbol;\n                last',': !symbol;\n                last'),
 ('no divider','phase<=divider','phase<=0'),
 ('no phase decrement',"phase<=phase-1'b1","phase<=phase"),
 ('no destuff','if (!skip) recovered','if (1) recovered'),
 ('decode inversion','line==prior_line','line!=prior_line'),
 ('bad recovery','{decoded,recovered[7:1]}','{!decoded,recovered[7:1]}'),
 ('sticky idle','done<=1','done<=0'),
 ('missing underflow','|| empty_read ||','|| 0 ||'),
 ('missing overflow','(push && !space)','(push && space)'),
]

def execute(cmd,wd):
    p=subprocess.run(cmd,cwd=wd,capture_output=True,text=True,timeout=150)
    return p.returncode,p.stdout+p.stderr


def experiment(job,base):
    unit,label,old,new=job
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        d=Path(tmp)
        task='top' if unit=='chain' else unit
        for f in [*RTL,'src/sram_bb.v',f'formal/{task}_formal.sby']:
            (d/f).parent.mkdir(exist_ok=True,parents=True)
            shutil.copy(ROOT/f,d/f)
        path=d/FILES[unit]
        if old:
            s=path.read_text()
            # Do not edit the property block.
            body,tail=s.split(chr(96)+'ifdef FORMAL',1)
            assert body.count(old)==1,(label,body.count(old))
            path.write_text(body.replace(old,new)+chr(96)+'ifdef FORMAL'+tail)
        rc,proof=execute(['sby','-f','-d','check',f'{task}_formal.sby','quick'],d/'formal')
        fail=rc==2 and 'Assert failed' in proof and 'DONE (FAIL' in proof
        assert fail or (rc==0 and 'DONE (PASS' in proof),proof[-1400:]
        benches={'chain':['chain'],'period':['period'],'lane':['fast','four','up'],'top':['four','spacing','fast','up'],'codec':['up'],'live':['live']}[unit]
        killed=[]
        for b in benches:
            tb={'four':'pins','spacing':'pins','up':'pins','live':'pins'}.get(b,b)
            fname={'chain':'chain.hex','period':'period.txt','fast':'fast.hex','pins':'pins.hex'}[tb]
            shutil.copy(base/b,d/fname)
            if not (d/(tb+'.vvp')).exists():
                rc,log=execute(['iverilog','-g2012','-DSC_PS=100','-DFUNCTIONAL','-DSIM','-s','tb_'+tb,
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
    assert len(jobs)>=125
    assert len({(u,a,b) for u,_,a,b in jobs})==len(jobs)
    with tempfile.TemporaryDirectory() as path:
        base=Path(path)
        with contextlib.redirect_stdout(io.StringIO()):
            from sim.test_slice6_upgrades import vectors as upgrades
            from sim.test_slice7_subcycle import vectors as chain
            from sim.test_live import vectors as live
            live(base/'live',48)
            chain(base/'chain')
            upgrades(base/'up',short=True)
            fast(base/'fast',3500)
            periods(base/'period',8)
            four(base/'four',2)
            spacing_vectors(base/'spacing')
        with ThreadPoolExecutor(max_workers=5) as pool:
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
        'Six unmodified controls passed both checks. Each source copy gets one change before the formal block. '
        'Every mutant runs Bitwuzla bounded checking (5 clocks for lane/period/codec, 6 for live, 10 for top and chain) and at least one Icarus replay. '
        'FAIL denotes an assertion counterexample. A bench name denotes a mismatched row. '
        'Compiler and tool failures abort the run. A bounded PASS does not establish correctness. '
        'The score applies to this fixed catalog only.','',
        '| ID | Module | Injected fault | BMC | Failing benches | Result |','|---:|---|---|---|---|---|']
    for i,(u,name,formal,tests,dead) in enumerate(rows,1):
        lines.append(f'| {i} | {u} | {name} | {formal} | {tests} | {"killed" if dead else "survived"} |')
    (ROOT/'docs/history/MUTATION_REPORT.md').write_bytes(('\n'.join(lines)+'\n').encode())
    assert n==len(rows),[r for r in rows if not r[-1]]


if __name__=='__main__':
    main()
