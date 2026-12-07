"""Read the OpenAQ archive files saved by fetch_openaq_archive.py into hourly PM2.5 series.

Each series is {hour label: value}, labelled like PAQI's own history: the local (PKT) time that ends the hour.
Readings inside an hour (low-cost sensors report every few minutes) are averaged. QC: PM2.5 only; values
below 0 or above 1500 µg/m³ are dropped. A parsed copy is cached next to the files.
"""
from pathlib import Path
import csv, datetime as dt, gzip, io, json, math

ROOT = Path(__file__).resolve().parent.parent  # the repository root
S3 = ROOT / 'winter-cache' / 'openaq-s3'
LOCS = ROOT / 'winter-cache' / 'openaq-pk.json.gz'
MAX_PM25 = 1500


def km(a, b, c, d):
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(min(1, h)))


def locations(providers):
    return [l for l in json.loads(gzip.open(LOCS).read()) if l['provider']['name'] in providers
            and any(s['parameter']['name'] == 'pm25' for s in l['sensors'])]


def hour_end(iso):
    t = dt.datetime.fromisoformat(iso)
    if t.minute or t.second or t.microsecond:
        t = t.replace(minute=0, second=0, microsecond=0) + dt.timedelta(hours=1)
    return t.strftime('%Y-%m-%dT%H:%M:%S+05:00') if t.utcoffset() == dt.timedelta(hours=5) else \
        t.astimezone(dt.timezone(dt.timedelta(hours=5))).strftime('%Y-%m-%dT%H:%M:%S+05:00')


def hourly(loc):
    d = S3 / str(loc)
    if not d.is_dir():
        return {}
    files = sorted(d.glob('*.csv.gz'))
    cache = d / '_hourly.json'
    if cache.exists():
        c = json.loads(cache.read_text())
        if c['files'] == len(files):
            return c['hours']
    acc = {}
    for f in files:
        for r in csv.DictReader(io.StringIO(gzip.open(f).read().decode('utf-8'))):
            if r['parameter'] != 'pm25':
                continue
            try:
                v = float(r['value'])
            except ValueError:
                continue
            if not (0 <= v <= MAX_PM25):
                continue
            a = acc.setdefault(hour_end(r['datetime']), [0.0, 0])
            a[0] += v; a[1] += 1
    hours = {k: round(s / n, 2) for k, (s, n) in sorted(acc.items())}
    cache.write_text(json.dumps(dict(files=len(files), hours=hours)))
    return hours
