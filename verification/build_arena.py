"""Build a stand-alone judge page from logs of one implementation."""
from pathlib import Path
import re, json, argparse, hashlib

def generate(folder, output):
    def read(name):
        return (folder/name).read_text(encoding='utf-8-sig')
    def load(name):
        return json.loads(read(name))
    data=load('meta.json')
    data.update(protocols=[],targets={},proofs={})
    for name,r in load('bursts.json').items():
        bounds=sorted(set(r['rows']))
        rows=str(bounds[0]) if len(bounds)==1 else f'{bounds[0]}–{bounds[-1]}'
        data['protocols'].append(dict(name=name,mode='Fixed Waveform Playback',lanes=r['lanes'],
            rate=r['rate'],rows=rows,cam='0',verdict='PASS',capture=r['capture'],entries=r['rows']))
    for name,r in load('host.json').items():
        if name=='SPI 0':continue
        frames,size,lanes,rate,cam=r['results']
        data['protocols'].append(dict(name=name,mode='Host-Framed',lanes=lanes,rate=rate,
            rows='0',cam=cam,verdict='PASS',capture=r['capture'],frames=frames,size=size))
    cases=load('cam.json')
    data['protocols'].append(dict(name='Hot-edge responder',mode='Reactive',lanes=1,rate=60000000,
        rows='4',cam='4',verdict='PASS',capture=cases[1]['capture'],cases=cases))
    transcript=read('deep.txt')
    assert transcript.count('holdout 2000 symbols 38000 mismatches=0 SRAM ')==2
    for name in 'DE':
        p=load(f'probes-{name}.json')
        p['log']=transcript[transcript.index(name+' period '):].split('holdout')[0]+'holdout'+transcript[transcript.index(name+' period '):].split('holdout')[1].splitlines()[0]
        assert 'holdout 2000 symbols 38000 mismatches=0' in p['log']
        p['holdout']=2000
        p['trace']=[[int(t),w] for t,w in (l.split(',') for l in read('trace-'+name+'.csv').splitlines()[1:])]
        data['targets'][name]=p
    for name in ('lane','top','period','codec'):
        for task in ('prove','cover'):
            log=read(name+'_'+task+'.txt')
            assert 'DONE (PASS' in log
            data['proofs'][name+' '+task]='\n'.join(l for l in log.splitlines() if
                any(s in l for s in ('Reached cover','successful proof','returned pass','DONE (','engine_0: smtbmc')))
    data['mutations']=[[s.strip() for s in l.strip('|').split('|')] for l in
                       read('MUTATION_REPORT.md').splitlines() if re.match(r'\| \d+ \|',l)]
    data['hashes']={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(folder.iterdir()) if f.is_file()}
    output.mkdir(parents=True,exist_ok=True)
    body=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    (output/'captures.json').write_bytes((body+'\n').encode())
    template=Path(__file__).parent/'arena'
    html=(template/'template.html').read_text(encoding='utf8')
    for token,path in [('__ENGINE__','learner.js'),('__UI__','ui.js')]:
        html=html.replace(token,(template/path).read_text(encoding='utf8').strip())
    (output/'index.html').write_bytes(html.replace('__DATA__',body).encode())
    return data

if __name__=='__main__':
    raise SystemExit('This builder needs the V3 page template. Run it from submission-v3-final. V2 uses verification.frozen_arena.')
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--out',type=Path,default=Path('docs/arena'))
    args=p.parse_args()
    generate(args.folder,args.out)
