"""Rebuild the offline lab from frozen evidence. No network dependencies."""
from pathlib import Path
import re,json,hashlib,base64


def generate():
    root=Path('docs')
    f=root/'signoff8'
    def load(name):
        return json.loads((f/name).read_bytes())
    def txt(name):
        return (f/name).read_text(encoding='utf8')
    def trace(name):
        return [[int(t),v] for t,v in [l.split(',') for l in txt('trace-'+name+'.csv').splitlines()[1:]]]
    frozen=json.loads((root/'FROZEN_SILICON_MANIFEST.json').read_bytes())
    assert frozen['precheck_passed']==10 and frozen['jobs']['gl_test']=='success'
    data=dict(rev=frozen['commit'][:12],status='Frozen routed model',precheck='10/10 PASS',gl='PASS',
              slack=float(re.search('nom_slow_.* worst ns (\\S+)',txt('budget.log'))[1]),
              targets={},proofs={},protocols=[],devices=load('device-results.json'),pair=load('pair.json'),
              frozen=frozen,deskew=txt('deskew.txt'),curves={})
    for corner in ['fast','typ','slow']:
        for direction in ['rise','fall']:
            seq=[int(t) for i,t in re.findall('^'+direction+r' (\d+) (\d+)',txt(corner+'.chain.log'),re.M)]
            assert len(seq)==66
            data['curves'][corner+' '+direction]=[v-seq[0] for v in seq[:64]]
    phase=root/'phase6'
    decoders=json.loads((phase/'sigrok/coverage.json').read_bytes())
    data['cdf']=json.loads((phase/'cdf.json').read_bytes())['results']
    waves=load('waves.json')
    for name,r in load('results.json').items():
        assert (root/'waves'/r['vcd']).exists()
        data['protocols'].append(dict(name=name,mode=r['mode'],lanes=r['lanes'],rate=r['rate'],
            rows=r['sram'],cam=str(r['cam']),verdict=r['decoder'],capture=waves[name],sigrok='Field + timing' if Path(r['vcd']).stem in decoders else 'Timing only'))
    cases=load('cam-routed.json')
    data['protocols'].append(dict(name='Hot-edge control',mode='CAM 1-cycle reactive',lanes=1,rate=60000000,
        rows=4,cam='4',verdict='PASS',capture=cases[1]['capture'],cases=cases,sigrok='N/A'))
    for name in 'DE':
        p=load('probes-'+name+'.json')
        transcript=txt('deep.txt')
        p['log']=transcript[transcript.index(name+' period '):].split('holdout')[0]+'holdout'+transcript[transcript.index(name+' period '):].split('holdout')[1].splitlines()[0]
        assert 'holdout 2000 symbols 38000 mismatches=0' in p['log']
        p.update(holdout=2000,trace=trace(name))
        data['targets'][name]=p
    for name,r in data['devices'].items():
        r['trace']=trace(name)
    for module in ['top','lane','codec','period','live']:
        for task in ['prove','cover']:
            data['proofs'][module+' '+task]=txt(module+'_'+task+'.txt')
    data['mutations']=[[s.strip() for s in l.strip('|').split('|')] for l in
                       (root/'history/MUTATION_REPORT.md').read_text(encoding='utf8').splitlines() if re.match(r'\| \d+ \|',l)]
    data['hashes']={p.name:hashlib.sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest() for p in sorted(f.iterdir()) if p.is_file()}
    recovered=root/'phase6/recovered'
    data['exports']={v.stem:{ext:v.with_suffix('.'+ext).read_text(encoding='utf8')
                              for ext in ('v','sdc','json')} for v in sorted(recovered.glob('*.v'))}
    assert len(data['exports'])==10
    output=root/'arena'
    body=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    (output/'captures.json').write_bytes((body+'\n').encode())
    template=Path(__file__).parent/'arena'
    html=(template/'template.html').read_text(encoding='utf8')
    for token,path in [('__ENGINE__','learner.js'),('__UI__','ui.js')]:
        html=html.replace(token,(template/path).read_text(encoding='utf8').strip())
    wasm=template.parent/'wasm'
    glue=(wasm/'rtl_sim.js').read_text(encoding='utf8')
    driver=(template/'driver.js').read_text(encoding='utf8')
    html=html.replace('const $=id',glue+'\n'+driver+'\nconst $=id')
    html=html.replace('__WASM64__',base64.b64encode((wasm/'rtl_sim.wasm').read_bytes()).decode())
    (output/'index.html').write_bytes(html.replace('__DATA__',body).encode())
    print('Frozen entries',len(data['protocols']),'including CAM control')


if __name__=='__main__':
    generate()
