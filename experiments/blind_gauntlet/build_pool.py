"""Classify every installed libsigrokdecode decoder. Runs before any randomness exists."""
import hashlib
import importlib
import json
import subprocess
import sys
import types
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
DECODERS = Path('/usr/share/libsigrokdecode/decoders')
OUTPUTS = 4  # lane pads UIO0, UIO2, UIO4, UIO5

# Everything this repository generated before the draw, whichever decoder read it back.
KNOWN = {
    **dict.fromkeys(('uart', 'spi', 'i2c'), 'frozen V2 suite, verification/v2_decode.py'),
    **dict.fromkeys(('am230x', 'can', 'i2s', 'ir_nec', 'ir_rc5', 'jtag', 'mdio', 'onewire_link',
                     'ps2', 'rgb_led_ws281x', 'swd', 'tdm_audio', 'usb_signalling', 'wiegand'),
                    'earlier waveform suite, verification/upstream.py'),
    'dmx512': 'earlier waveform suite as dmx512.vcd, read back with the uart decoder',
    'microwire': 'earlier waveform suite as microwire_write.vcd, read back with the spi decoder',
}
WIDE = {'ieee488': 'eight data lines plus handshake. Its serial variant is the same wire as iec, which stays eligible'}
UNFRAMED = {
    'graycode': 'rotary position count, no message to check',
    'pwm': 'duty-cycle measurement, no message to check',
    'stepper_motor': 'step and direction position count, no message to check',
}
CRC = {
    'flexray': 'CRC-24 per frame. V2 CRC hardware stops at 16 bits, so the host would have to compute it',
    'usb_power_delivery': 'CRC-32 per message. V2 CRC hardware stops at 16 bits, so the host would have to compute it',
}


def load():
    stub = types.ModuleType('sigrokdecode')
    stub.Decoder = type('Decoder', (), {})
    for i, k in enumerate('ANN PYTHON BINARY LOGIC META'.split()):
        setattr(stub, 'OUTPUT_' + k, i)
    stub.SRD_CONF_SAMPLERATE = 10000
    sys.modules['sigrokdecode'] = stub
    sys.path.insert(0, str(DECODERS))
    sys.dont_write_bytecode = True
    warnings.simplefilter('ignore')
    for line in listing():
        name = line.split()[0]
        yield name, importlib.import_module(name).Decoder


def listing():
    text = subprocess.run(['sigrok-cli', '-L'], capture_output=True, text=True, check=True).stdout
    tail = text.split('Supported protocol decoders:\n')[1].split('\n\n')[0]
    return [x for x in tail.splitlines() if x.startswith('  ')]


def classify(name, d, need, tags):
    if d.inputs != ['logic']:
        return 'stacked', f"no wire of its own, consumes {'/'.join(d.inputs)} decoder output"
    if name in KNOWN:
        return 'already_exercised', KNOWN[name]
    if 'Util' in tags:
        return 'measurement_tool', 'tagged Util upstream, a measurement helper and not a protocol'
    if name in UNFRAMED:
        return 'measurement_tool', UNFRAMED[name]
    if name in WIDE:
        return 'too_many_pins', WIDE[name]
    if len(need) > OUTPUTS:
        return 'too_many_pins', f'{len(need)} required lines, V2 has {OUTPUTS} lane outputs'
    if name in CRC:
        return 'crc_too_wide', CRC[name]
    return 'eligible', 'own digital wire protocol within four lane outputs'


def tree_hash(name):
    h = hashlib.sha256()
    for p in sorted((DECODERS/name).glob('*.py')):
        h.update(p.name.encode() + b'\0' + p.read_bytes())
    return h.hexdigest()


def build():
    rows = []
    for name, d in load():
        need = [c['id'] for c in getattr(d, 'channels', ())]
        tags = list(getattr(d, 'tags', ()))
        kind, reason = classify(name, d, need, tags)
        rows.append(dict(decoder=name, longname=d.longname, classification=kind, reason=reason,
                         required_channels=need,
                         optional_channels=[c['id'] for c in getattr(d, 'optional_channels', ())],
                         inputs=d.inputs, tags=tags, source_sha256=tree_hash(name)))
    names = {r['decoder'] for r in rows}
    assert {*KNOWN, *WIDE, *UNFRAMED, *CRC} <= names
    version = subprocess.run(['sigrok-cli', '--version'], capture_output=True, text=True, check=True).stdout
    pool = sorted(r['decoder'] for r in rows if r['classification'] == 'eligible')
    counts = {}
    for r in rows:
        counts[r['classification']] = counts.get(r['classification'], 0) + 1
    return dict(silicon='60198eaee59094707d3866153355cde98ed78d60',
                sigrok_cli=version.splitlines()[0].split()[1],
                libsigrokdecode=version.split('- libsigrokdecode ')[1].split('/')[0],
                total=len(rows), counts=counts, eligible=pool, decoders=rows)


if __name__ == '__main__':
    data = (json.dumps(build(), indent=1, ensure_ascii=False) + '\n').encode()
    path = HERE/'pool_manifest.json'
    if '--check' in sys.argv:
        assert path.read_bytes() == data, 'installed decoders do not reproduce the committed pool'
    else:
        path.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    if '--check' in sys.argv:
        assert (HERE/'pool_manifest.sha256').read_text().split()[0] == digest
    else:
        (HERE/'pool_manifest.sha256').write_text(digest + '  pool_manifest.json\n')
    m = json.loads(data)
    print(m['total'], 'decoders', m['counts'], digest)
    print(' '.join(m['eligible']))
