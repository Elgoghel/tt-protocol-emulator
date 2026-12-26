"""Fetch one named Quicknet round and verify its BLS signature offline."""
import hashlib
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHAIN = '52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971'
PUBLIC_KEY = ('83cf0f2896adee7eb8b5f01fcad3912212c437e0073e911fb90022d3e760183c'
              '8c4b450b6a0a6c3ac6a5776a2d1064510d1fec758c921cc22b0e17e63aaf4bcb'
              '5ed66304de9cf809bd274ca73bab4af5a6e9c76a4bc09e76eae8991ef5ece45a')
GENESIS, PERIOD = 1692803367, 3
DST = b'BLS_SIG_BLS12381G1_XMD:SHA-256_SSWU_RO_NUL_'


def published(number):
    return GENESIS + (number - 1)*PERIOD


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def verify(number, randomness, signature):
    """Signature on G1 over sha256(round), key on G2 (bls-unchained-g1-rfc9380)."""
    from py_ecc.bls.hash_to_curve import hash_to_G1
    from py_ecc.bls.point_compression import decompress_G1, decompress_G2
    from py_ecc.optimized_bls12_381 import G2, pairing
    sig, key = bytes.fromhex(signature), bytes.fromhex(PUBLIC_KEY)
    assert hashlib.sha256(sig).hexdigest() == randomness, 'randomness is not the signature hash'
    message = hashlib.sha256(number.to_bytes(8, 'big')).digest()
    point = decompress_G1(int.from_bytes(sig, 'big'))
    public = decompress_G2((int.from_bytes(key[:48], 'big'), int.from_bytes(key[48:], 'big')))
    assert pairing(G2, point) == pairing(public, hash_to_G1(message, DST, hashlib.sha256)), 'bad BLS signature'


def fetch(number):
    url = f'https://api.drand.sh/{CHAIN}/public/{number}'
    # The default urllib agent gets a 403 from the CDN in front of drand.
    request = urllib.request.Request(url, headers={'User-Agent': 'curl/8'})
    return url, json.load(urllib.request.urlopen(request, timeout=30))


def main():
    plan = json.loads((HERE/'draw_plan.json').read_bytes())
    number = plan['round']
    path = HERE/'drand_beacon.json'
    if '--check' in sys.argv:
        record = json.loads(path.read_bytes())
    else:
        assert not path.exists(), 'the beacon is already saved, there is no second fetch'
        url, reply = fetch(number)
        record = dict(chain_hash=CHAIN, url=url, fetched_utc=datetime.now(timezone.utc).isoformat(),
                      published_utc=utc(published(number)), response=reply)
    reply = record['response']
    assert record['chain_hash'] == plan['chain_hash'] == CHAIN and reply['round'] == number
    verify(number, reply['randomness'], reply['signature'])
    if '--check' not in sys.argv:
        path.write_text(json.dumps(record, indent=1) + '\n')
    print('Quicknet round', number, 'published', utc(published(number)), 'BLS signature valid')


if __name__ == '__main__':
    main()
