"""Download the OpenAQ public archive (AWS open data, no key) for Pakistan's PM2.5 locations.

Reads the location list in winter-cache/openaq-pk.json.gz and saves each location-day file as published,
under winter-cache/openaq-s3/<location id>/. Resumable: files already saved are skipped.

    python pipeline/fetch_openaq_archive.py                         # Hawanama, then Clarity, then AirGradient
    python pipeline/fetch_openaq_archive.py Hawanama                # one provider
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import gzip, json, os, re, sys, threading, time
import requests

ROOT = Path(__file__).resolve().parent.parent  # the repository root
OUT = ROOT / 'winter-cache' / 'openaq-s3'
BUCKET = 'https://openaq-data-archive.s3.amazonaws.com'
LAST_DAY = '20261207'
PROVIDERS = sys.argv[1:] or ['Hawanama', 'Clarity', 'AirGradient']
THREADS = int(os.environ.get('THREADS', 48))
local = threading.local()


def session():
    if not hasattr(local, 's'):
        local.s = requests.Session()
    return local.s


def get(url, tries=5):
    for i in range(tries):
        try:
            r = session().get(url, timeout=60)
            if r.status_code == 404: return None
            r.raise_for_status()
            return r.content
        except Exception:
            if i == tries - 1: raise
            time.sleep(2 ** i)


def keys(loc):
    out, token = [], None
    while True:
        q = f'{BUCKET}/?list-type=2&prefix=records/csv.gz/locationid={loc}/'
        if token: q += '&continuation-token=' + requests.utils.quote(token, safe='')
        x = get(q).decode()
        out += re.findall(r'<Key>([^<]+)</Key>', x)
        m = re.search(r'<NextContinuationToken>([^<]+)</NextContinuationToken>', x)
        if not m: return loc, out
        token = m.group(1)


def fetch(task):
    loc, k = task
    p = OUT / str(loc) / k.rsplit('/', 1)[1]
    if p.exists(): return 0
    b = get(f'{BUCKET}/{k}')
    if b is None: return 0
    tmp = p.with_suffix('.part'); tmp.write_bytes(b); tmp.replace(p)
    return 1


if __name__ == '__main__':
    locs = json.loads(gzip.open(ROOT / 'winter-cache' / 'openaq-pk.json.gz').read())
    for prov in PROVIDERS:
        ids = [l['id'] for l in locs if l['provider']['name'] == prov
               and any(s['parameter']['name'] == 'pm25' for s in l['sensors'])]
        with ThreadPoolExecutor(THREADS) as pool:
            listed = list(pool.map(keys, ids))
        tasks = []
        for loc, ks in listed:
            (OUT / str(loc)).mkdir(parents=True, exist_ok=True)
            have = {p.name for p in (OUT / str(loc)).glob('*.csv.gz')}
            tasks += [(loc, k) for k in ks if k.rsplit('-', 1)[1][:8] <= LAST_DAY and k.rsplit('/', 1)[1] not in have]
        print(prov, len(ids), 'locations,', len(tasks), 'files to fetch', flush=True)
        t0, n = time.time(), 0
        with ThreadPoolExecutor(THREADS) as pool:
            for i, got in enumerate(pool.map(fetch, tasks), 1):
                n += got
                if i % 2000 == 0: print(f'{prov} {i}/{len(tasks)} {i / (time.time() - t0):.0f}/s', flush=True)
        print(prov, 'done', n, 'new files', flush=True)
