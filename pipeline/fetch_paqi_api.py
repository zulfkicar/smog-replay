"""Download PAQI's history from its API, politely (one or two requests at a time), resumably.

    python pipeline/fetch_paqi_api.py estimation   # daily estimate maps, every day the open API has (from 1 Jan 2025)
    python pipeline/fetch_paqi_api.py history      # hourly readings for every PAQI monitor, 2018 to 10 Nov 2026

Estimates go to winter-cache/paqi-estimation/<day>.json.gz in the grid format build_archive.py reads.
History caches each request as winter-cache/hist-<sha256 of the URL, 18 hex>.json.gz (the name the earlier
research scripts used, so their downloads are reused): batches of 25 monitors, one calendar month per request
(the endpoint's limits), newest month first.
"""
import gzip, hashlib, json, re, subprocess, sys, time
from urllib.parse import urlencode
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # the repository root
CACHE = ROOT / 'winter-cache'
EST = CACHE / 'paqi-estimation'
OPEN = 'https://hawanama.org/api/v1/open'
LAST_HIST_MONTH = '2026-11'   # the detailed period (from 11 Nov 2026) is already on disk
PAUSE = 0.5                   # seconds between requests per worker; well under the stated 120 a minute


def get_json(url):
    for i in range(4):
        r = subprocess.run(['curl.exe', '-fsSL', '--compressed', '--max-time', '120', url], capture_output=True)
        if r.returncode == 0:
            return json.loads(r.stdout)
        if r.returncode == 22 and b'404' in r.stderr:
            return None
        time.sleep(5 * (i + 1))
    raise RuntimeError(f'{url}: {r.stderr.decode()[:200]}')


def estimation():
    EST.mkdir(parents=True, exist_ok=True)
    dates = get_json(f'{OPEN}/estimation/dates')
    dates = dates.get('dates', dates) if isinstance(dates, dict) else dates
    todo = [d for d in dates if not (EST / f'{d}.json.gz').exists()]
    print(len(dates), 'dates,', len(todo), 'to fetch', flush=True)
    for i, d in enumerate(todo, 1):
        g = get_json(f'{OPEN}/estimation/{d}')
        if g is None:
            continue
        grid = g['grid']; h, w = grid['shape']
        assert grid.get('row_order') == 'south_to_north' and grid['resolution_deg'][0] == 0.1, grid.get('row_order')
        out = dict(w=w, h=h, west=grid['bounds']['west'], south=grid['bounds']['south'], step=0.1,
                   values=[v for row in g['pm25'] for v in row], model=g.get('model'), provisional=g.get('provisional'))
        (EST / f'{d}.json.gz').write_bytes(gzip.compress(json.dumps(out, separators=(',', ':')).encode(), mtime=0))
        if i % 50 == 0:
            print(i, d, flush=True)
        time.sleep(PAUSE)
    print('estimation done', flush=True)


def hist(ids, a, b):
    url = 'https://hawanama.org/api/v1/reports/stations/history?' + urlencode(dict(
        station_ids=','.join(ids), start=a, end=b, parameters='pm25', include_punjab='true'))
    p = CACHE / ('hist-' + hashlib.sha256(url.encode()).hexdigest()[:18] + '.json.gz')
    if p.exists():
        return json.loads(gzip.decompress(p.read_bytes()))
    r = get_json(url)
    assert not r['meta']['truncated'] and r['meta']['units']['pm25'] == 'µg/m³'
    p.write_bytes(gzip.compress(json.dumps(r, separators=(',', ':')).encode(), mtime=0))
    return r


def history():
    meta = json.loads((ROOT / 'public' / 'full' / 'stations.json').read_bytes())['meta']
    ids = sorted(k for k in meta if re.fullmatch('[0-9a-f]{16}', k))
    months = []
    y, m = 2018, 1
    while f'{y}-{m:02d}' <= LAST_HIST_MONTH:
        months.append((f'{y}-{m:02d}-01', f'{y + m // 12}-{m % 12 + 1:02d}-01'))
        y, m = y + m // 12, m % 12 + 1
    months[-1] = (months[-1][0], LAST_HIST_MONTH + '-11')
    tasks = [(ids[i:i + 25], a, b) for a, b in reversed(months) for i in range(0, len(ids), 25)]
    print(len(ids), 'monitors,', len(tasks), 'requests', flush=True)

    def one(task):
        batch, a, b = task
        try:
            n = len(hist(batch, a, b)['rows'])
        except AssertionError:  # truncated: split the batch
            n = sum(len(hist(batch[j:j + 8], a, b)['rows']) for j in range(0, len(batch), 8))
        time.sleep(PAUSE)
        return a, n

    done, t0 = 0, time.time()
    with ThreadPoolExecutor(2) as pool:
        for a, n in pool.map(one, tasks):
            done += 1
            if done % 26 == 0:
                print(f'{done}/{len(tasks)} month {a} rows {n} {done / (time.time() - t0) * 60:.0f}/min', flush=True)
    print('history done', flush=True)


if __name__ == '__main__':
    {'estimation': estimation, 'history': history}[sys.argv[1]]()
