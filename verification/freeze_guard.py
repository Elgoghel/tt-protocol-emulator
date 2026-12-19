from pathlib import Path
import subprocess,json,hashlib,zipfile,sys
if not __debug__:
    sys.exit("Assertions required")
def git(*a):return subprocess.check_output(['git',*a])
def sha(b):return hashlib.sha256(b).hexdigest()
m=json.loads(Path('docs/FROZEN_SILICON_MANIFEST.json').read_bytes())
assert m['commit']=='144c159438749040406d4b266bf9345289d5a434'
assert git('rev-parse','144c159').decode().strip()==m['commit']
assert git('rev-parse','HEAD:src')==git('rev-parse','144c159:src')
files={p.as_posix():sha(git('show','144c159:'+p.as_posix())) for p in sorted(Path('src').rglob('*')) if p.is_file()}
assert files==m['src_files']
assert sha(''.join(f'{v}  {k}\n' for k,v in files.items()).encode())==m['src_sha256']
for k,v in files.items():
 b=Path(k).read_bytes()
 assert sha(b if '--windows' not in sys.argv else b.replace(b'\r\n',b'\n'))==v
if '--artifacts' in sys.argv:
    with zipfile.ZipFile('build/tt_submission.zip') as z:
        for ext,key in [('gds','gds_sha256'),('v','netlist_sha256')]:
            assert sha(z.read('tt_submission/tt_um_transducer_top.'+ext))==m[key]
print(len(files), 'source hashes PASS', m['src_sha256'])
