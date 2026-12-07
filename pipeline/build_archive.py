"""Build the research archive the site reads, plus the CSV downloads. Local files only; no clock, no network.

Sources (all already on disk):
  full/observations/*.json         PAQI network, 3-hourly, 11 Nov - 7 Dec 2026 (the detailed period)
  winter-cache/hist-*.json.gz      PAQI monitor history, hourly, 2018 - Nov 2026 (patchy; used before 11 Nov 2026)
  winter-cache/paqi-estimation/    PAQI's daily estimate maps from its open API, 1 Jan 2025 on (fetch_paqi_api.py)
  winter-cache/openaq-s3/          OpenAQ archive: PAQI readings from Nov 2025 (fill missing station-days), and
                                   AirGradient/Clarity low-cost sensors (fetch_openaq_archive.py downloads them)
  full/long-record.json            US embassy/consulate reference monitors (AirNow/StateAir via OpenAQ), daily, 2019 - 2026
  full/estimates, full/grids       PAQI model surfaces, only for the detailed period
  full/alert-library/*.json        the paper's past-only smog-day chances, 2021 - 2025 (held out)
  Research/.../live/artifacts      the experimental low-cost model's chances, Oct - Dec 2026 (in-sample tuning)

Writes:
  public/full/archive.json          index: years, default day, every monitor's name/place/network, years with data
  public/full/archive-YYYY.json     one file per year: per-district and per-monitor daily values, chances
  public/full/districts-lite.json    simplified district shapes with centroids
  public/downloads/*                the same numbers as CSV (readings zipped)

One daily value per district and day, used everywhere (map, card, chat, CSV):
  measured = mean of the district's monitors' daily means. A monitor counts on a day with at least
  18 of 24 hourly readings, or 6 of 8 three-hourly readings in the detailed period.
  Otherwise the model: the daily estimate map ("estimate", from 1 Jan 2025), else in the last days the forecast.
  Otherwise, the mean of the district's low-cost sensors, uncorrected ("l").
Run:  python pipeline/build_archive.py   (from the repository root or anywhere)
"""
import csv
import datetime as dt
import gzip
import json
import math
import zipfile

import openaq_archive
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # the repository root
PUB = ROOT / 'public'
FULL = PUB / 'full'
DL = PUB / 'downloads'
RESEARCH_LIVE = ROOT / '..' / '..' / '..' / 'Research' / 'pm25-conformal' / 'live'
PK = dt.timezone(dt.timedelta(hours=5))
MIN_3H, MIN_1H, MIN_REF = 6, 18, 18
# Low-cost sensors are shown as reported, without a correction (see README).
LOWCOST_SCALE = 1.0
CHANCE_CITIES = ['lahore', 'karachi', 'islamabad', 'peshawar']
# Reference monitors. Islamabad's two US monitors are at the embassy, about 250 m apart: one series,
# StateAir first, AirNow where StateAir has no day.
REF = {
    'us-lahore': dict(n='US Consulate Lahore', c='Lahore', la=31.5601, lo=74.3359, src=[('lahore', 'StateAir Lahore')]),
    'us-karachi': dict(n='US Consulate Karachi', c='Karachi', la=24.8415, lo=67.0091, src=[('karachi', 'AirNow')]),
    'us-islamabad': dict(n='US Embassy Islamabad', c='Islamabad', la=33.7235, lo=73.1182, src=[('islamabad', 'StateAir Islamabad'), ('islamabad', 'AirNow')]),
    'us-peshawar': dict(n='US Consulate Peshawar', c='Peshawar', la=34.0059, lo=71.5378, src=[('peshawar', 'AirNow')]),
}


# The long-running PAQI panel (2018-2024) has no coordinates in the station list. Place each monitor by its
# city, and in Karachi by its neighbourhood name (approximate: no map dot, district only).
PANEL_DISTRICT = {
    'fc116f1068f643b3': 'Karachi South',   # DHA Phase 5
    '8461c694542143c5': 'Karachi Central', # Ayesha Manzil
    'b1855e24e6bb49d0': 'Malir',           # Quaidabad
    '1e48c2bc3d5d4b77': 'Karachi East',    # CP & Berar Society, Shaheed-e-Millat Road
    '5bae3de5ea11466b': 'Rawalpindi', '52e7c00fed5b4653': 'Islamabad', '23f4ac47431744ec': 'Islamabad',
    'eea288b3c4d7418e': 'Lahore', '2216975f45524fde': 'Lahore', '1024c906582e42cc': 'Lahore', '6a53bbe36400484c': 'Lahore',
    'e0decb7284e949f2': 'Multan',
}


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))


def write_json(p, data):
    tmp = p.with_suffix(p.suffix + '.new')
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False), encoding='utf-8')
    tmp.replace(p)


def write_csv(p, header, rows):
    tmp = p.with_suffix('.new')
    with tmp.open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    tmp.replace(p)


STUCK = 985  # the BAM-1020 ceiling: hourly values at or above it are a stuck instrument, not air
RESEARCH_RAW = ROOT / '..' / '..' / '..' / 'Research' / 'pm25-conformal' / 'data' / 'raw'
REF_HOURLY = {('lahore', 'StateAir Lahore'): 'openaq_pm25_lahore.csv', ('karachi', 'AirNow'): 'openaq_pm25_karachi.csv',
              ('islamabad', 'StateAir Islamabad'): 'openaq_pm25_islamabad.csv',
              ('islamabad', 'AirNow'): 'openaq_airnow_islamabad_1343270.csv', ('peshawar', 'AirNow'): 'openaq_pm25_peshawar.csv'}


def stuck_days(name):
    """{day: (hours, mean)} recomputed without stuck hours, for days that had any; None if the hourly file is missing.
    Hours are labelled by their start, in Pakistan time (this reproduces long-record.json's daily means exactly)."""
    p = RESEARCH_RAW / name if name else None
    if not p or not p.exists():
        return None
    by = {}
    with open(p, encoding='utf-8') as f:
        for row in csv.DictReader(f):
            v = row.get('pm25') or row.get('value')
            if v in ('', None):
                continue
            day = (dt.datetime.fromisoformat(row[next(k for k in row if k.startswith('time') or k.startswith('date'))]) + dt.timedelta(hours=5)).date().isoformat()
            by.setdefault(day, []).append(float(v))
    out = {}
    for day, vs in by.items():
        if any(x >= STUCK for x in vs):
            ok = [x for x in vs if x < STUCK]
            out[day] = (len(ok), sum(ok) / len(ok) if ok else None)
    return out


def r1(v):
    return None if v is None else round(v, 1)


def ring_centroid(r):
    a = x = y = 0.0
    for (x0, y0), (x1, y1) in zip(r[-1:] + r[:-1], r):
        f = x0 * y1 - x1 * y0
        a += f; x += (x0 + x1) * f; y += (y0 + y1) * f
    return (x / (3 * a), y / (3 * a), abs(a / 2)) if a else (r[0][0], r[0][1], 0.0)


def simplify(r, tol=0.01):
    out = [r[0]]
    for p in r[1:]:
        if math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) >= tol:
            out.append(p)
    src = out if len(out) >= 4 else r
    return [[round(a, 3), round(b, 3)] for a, b in src]


def point_in(r, x, y):
    c = False
    for i in range(len(r)):
        (x0, y0), (x1, y1) = r[i - 1], r[i]
        if (y1 > y) != (y0 > y) and x < (x0 - x1) * (y - y1) / (y0 - y1) + x1:
            c = not c
    return c


def sample(g, lat, lon):
    col = round((lon - g['west']) / g['step']); row = round((lat - g['south']) / g['step'])
    w, h, vals = g['w'], g['h'], g['values']
    if 0 <= row < h and 0 <= col < w and vals[row * w + col] is not None:
        return vals[row * w + col]
    got = [vals[r * w + c] for r in range(row - 1, row + 2) for c in range(col - 1, col + 2)
           if 0 <= r < h and 0 <= c < w and vals[r * w + c] is not None]
    return sum(got) / len(got) if got else None


def pkt_day(iso):
    return dt.datetime.fromisoformat(iso).astimezone(PK).date().isoformat()


def day_range(a, b):
    d0, d1 = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    return [(d0 + dt.timedelta(days=i)).isoformat() for i in range((d1 - d0).days + 1)]


def sparse(arr):
    """{o: offset of the first value, v: values to the last one} or None when empty."""
    idx = [i for i, v in enumerate(arr) if v is not None]
    return None if not idx else dict(o=idx[0], v=arr[idx[0]:idx[-1] + 1])


def main():
    DL.mkdir(exist_ok=True)
    # ---------- districts ----------
    places = read(PUB / 'places.json')
    districts = []
    for d in places:
        lon, lat, _ = max((ring_centroid(r) for r in d['rings']), key=lambda t: t[2])
        districts.append(dict(id=d['id'], name=d['name'], province=d['province'], ids=d['ids'],
                              lat=round(lat, 4), lon=round(lon, 4), rings=[simplify(r) for r in d['rings']]))
    write_json(FULL / 'districts-lite.json', districts)
    station_district = {sid: d['id'] for d in districts for sid in d['ids']}

    def district_at(lat, lon):
        for d in places:
            if any(point_in(r, lon, lat) for r in d['rings']):
                return d['id']
        return ''

    meta = read(FULL / 'stations.json')['meta']
    mon = {}  # monitor id -> {name, city, district, lat, lon, net}
    for sid, m in meta.items():
        if m.get('lat') is not None:
            mon[sid] = dict(n=m.get('name') or sid, c=m.get('city') or '', d=station_district.get(sid, ''),
                            la=round(m['lat'], 4), lo=round(m['lon'], 4), net='paqi')
    by_name = {d['name']: d['id'] for d in districts}
    for sid, dname in PANEL_DISTRICT.items():
        if sid in meta and sid not in mon:
            m = meta[sid]
            mon[sid] = dict(n=m.get('name') or sid, c=m.get('city') or ('Karachi' if dname in ('Karachi South', 'Karachi Central', 'Karachi East', 'Malir') else dname),
                            d=by_name[dname], la=None, lo=None, net='paqi', approx=1)
    for rid, r in REF.items():
        mon[rid] = dict(n=r['n'], c=r['c'], d=district_at(r['la'], r['lo']), la=r['la'], lo=r['lo'], net='us')

    # ---------- detailed period: PAQI 3-hourly readings (raw/ok QC only) ----------
    cur, readings_rows = {}, []
    for p in sorted((FULL / 'observations').glob('*.json')):
        for t, rows in read(p).items():
            day = pkt_day(t)
            for sid, r in rows.items():
                if not (isinstance(r, list) and r[0] is not None and str(r[1]).lower() in ('raw', 'ok')):
                    continue
                cur.setdefault(sid, {}).setdefault(day, []).append(r[0])
                readings_rows.append((t, sid, r[0], r[1], '3h'))
    cat = read(FULL / 'catalog.json')
    best = {}
    for f in cat['frames']:
        b = best.get(f['valid'])
        if b is None or f['h'] < b['h'] or (f['h'] == b['h'] and f['init'] > b['init']):
            best[f['valid']] = f
    fc_by_day = {}
    for f in best.values():
        fc_by_day.setdefault(f['day'], []).append(f)
    est_days = {p.stem for p in (FULL / 'estimates').glob('*.json')}
    cur_days = sorted({d for s in cur.values() for d in s} | est_days | {d for d, fs in fc_by_day.items() if len(fs) >= 4})
    CUR0 = cur_days[0]

    daily = {}  # monitor id -> {day: mean}
    counts = {}  # monitor id -> {day: readings}
    for sid, by in cur.items():
        if sid not in mon:
            continue
        for day, v in by.items():
            counts.setdefault(sid, {})[day] = len(v)
            if len(v) >= MIN_3H:
                daily.setdefault(sid, {})[day] = r1(sum(v) / len(v))

    # ---------- history: PAQI hourly (hour-ending labels; only before the detailed period) ----------
    qc_seen = set()
    hist = {}
    for f in sorted((ROOT / 'winter-cache').glob('hist-*.json.gz')):
        for r in json.load(gzip.open(f, 'rt', encoding='utf-8'))['rows']:
            qc_seen.add(r['qc_state'])
            if r['pm25'] is None or r['pm25'] < 0 or str(r['qc_state']).lower() not in ('raw', 'ok'):
                continue
            t = dt.datetime.fromisoformat(r['timestamp_pk'])
            day = (t - dt.timedelta(hours=1)).date().isoformat()  # 00:00 closes the previous day's last hour
            if day >= CUR0 or r['station_id'] not in mon:
                continue
            hist.setdefault(r['station_id'], {}).setdefault(day, {})[r['timestamp_pk']] = r['pm25']  # one value per hour
    for sid, by in hist.items():
        for day, hrs in by.items():
            counts.setdefault(sid, {})[day] = len(hrs)
            for t, v in hrs.items():
                readings_rows.append((t, sid, v, '', '1h'))
            if len(hrs) >= MIN_1H:
                daily.setdefault(sid, {})[day] = r1(sum(hrs.values()) / len(hrs))
    print('PAQI history QC states:', sorted(qc_seen))

    # ---------- history: US reference monitors (daily, with hours) ----------
    # The BAM monitors report 985 µg/m³, their ceiling, when stuck (Peshawar read 985.0 for most of 30 Sep to 3 Oct 2023).
    # Where the hourly record is on disk, a day with stuck hours is recomputed from its other hours (kept only with
    # at least 18); without it, a day whose mean is at the ceiling is dropped.
    lr = read(FULL / 'long-record.json')['stations']
    stuck_fixed = []
    for rid, r in REF.items():
        for city, prov in r['src']:
            s = next((x for x in lr if x['city'] == city and x['provider'] == prov), None)
            if not s:
                continue
            fixed = stuck_days(REF_HOURLY.get((city, prov)))
            for day, hours, v in s['days']:
                if fixed is not None and day in fixed:
                    hours, v = fixed[day]; stuck_fixed.append((rid, day, hours, v))
                elif fixed is None and v is not None and v >= STUCK:
                    stuck_fixed.append((rid, day, 0, None)); continue
                if hours >= MIN_REF and v is not None and day not in daily.get(rid, {}):
                    daily.setdefault(rid, {})[day] = r1(v); counts.setdefault(rid, {})[day] = hours
    print('US monitor days with stuck hours (recomputed or dropped):', stuck_fixed)

    # ---------- OpenAQ archive: PAQI monitors as republished by OpenAQ (provider "Hawanama", from Nov 2025) ----------
    # The same monitors and the same hourly values as PAQI's own history (checked hour by hour), so they fill
    # station-days the local history lacks. They never replace a day it has, nor the detailed period.
    karachi = {'Karachi Central', 'Karachi East', 'Karachi South', 'Karachi West', 'Keamari', 'Korangi', 'Malir'}
    dname = {d['id']: d['name'] for d in districts}
    city_of = lambda did: 'Karachi' if dname.get(did) in karachi else dname.get(did, '')
    known = [(sid, m) for sid, m in meta.items() if m.get('lat') is not None]
    by_meta_name = {(m.get('name') or '').strip().lower(): sid for sid, m in meta.items()}
    oaq_filled = 0
    paqi_points = [(m['lat'], m['lon']) for _, m in known]
    for l in openaq_archive.locations({'Hawanama'}):
        la, lo = l['coordinates']['latitude'], l['coordinates']['longitude']
        paqi_points.append((la, lo))
        sid, dist = min(((s, openaq_archive.km(la, lo, m['lat'], m['lon'])) for s, m in known), key=lambda x: x[1])
        if dist > 0.2:
            sid = by_meta_name.get(l['name'].strip().lower()) or f'oaq-{l["id"]}'
        if sid not in mon:
            did = district_at(la, lo)
            mon[sid] = dict(n=l['name'].strip(), c=city_of(did), d=did, la=round(la, 4), lo=round(lo, 4), net='paqi')
        byday = {}
        for t, v in openaq_archive.hourly(l['id']).items():
            day = (dt.datetime.fromisoformat(t) - dt.timedelta(hours=1)).date().isoformat()
            if day < CUR0:
                byday.setdefault(day, {})[t] = v
        for day, hrs in byday.items():
            if day in daily.get(sid, {}) or len(hrs) < MIN_1H:
                continue
            daily.setdefault(sid, {})[day] = r1(sum(hrs.values()) / len(hrs)); counts.setdefault(sid, {})[day] = len(hrs)
            readings_rows.extend((t, sid, v, '', '1h') for t, v in hrs.items())
            oaq_filled += 1
    print('station-days filled from the OpenAQ archive:', oaq_filled)

    # ---------- low-cost sensors (AirGradient, Clarity via OpenAQ): shown, never mixed into a measured mean ----------
    # A sensor within 50 m of a PAQI monitor is that monitor's own device, already counted: skipped.
    lowcost, lowcost_rows = {}, []
    for l in openaq_archive.locations({'AirGradient', 'Clarity'}):
        la, lo = l['coordinates']['latitude'], l['coordinates']['longitude']
        if any(openaq_archive.km(la, lo, a, b) < 0.05 for a, b in paqi_points):
            continue
        did = district_at(la, lo)
        if not did:
            continue
        sid = f'lc-{l["id"]}'
        byday = {}
        for t, v in openaq_archive.hourly(l['id']).items():
            byday.setdefault((dt.datetime.fromisoformat(t) - dt.timedelta(hours=1)).date().isoformat(), {})[t] = v
        for day, hrs in byday.items():
            if len(hrs) >= MIN_1H:
                v = r1(LOWCOST_SCALE * sum(hrs.values()) / len(hrs))
                lowcost.setdefault(sid, {})[day] = v; counts.setdefault(sid, {})[day] = len(hrs)
                lowcost_rows.extend((t, sid, x, l['provider']['name']) for t, x in hrs.items())
        if sid in lowcost:
            mon[sid] = dict(n=l['name'].strip(), c=city_of(did), d=did, la=round(la, 4), lo=round(lo, 4), net='lowcost')
    print('low-cost sensors kept:', len(lowcost))

    # ---------- the calendar ----------
    first = min(min(by) for by in daily.values())
    days = day_range(first, cur_days[-1])
    di = {d: i for i, d in enumerate(days)}

    # model values per district: detailed period only
    # ... and before it, PAQI's daily estimate maps from its open API (from 1 Jan 2025; fetch_paqi_api.py)
    past_est = {p.name[:10]: p for p in (ROOT / 'winter-cache' / 'paqi-estimation').glob('*.json.gz') if p.name[:10] < CUR0}
    model, model_basis = {}, {}
    for day in sorted(past_est) + cur_days:
        if day in past_est:
            grids, b = [json.load(gzip.open(past_est[day], 'rt'))], 'estimate'
        elif day in est_days:
            grids, b = [read(FULL / 'estimates' / f'{day}.json')], 'estimate'
        elif len(fc_by_day.get(day, [])) >= 4:
            grids, b = [read(FULL / 'grids' / f"{f['key']}.json") for f in fc_by_day[day]], 'forecast'
        else:
            grids, b = [], None
        model_basis[day] = b
        for d in districts:
            vs = [v for v in (sample(g, d['lat'], d['lon']) for g in grids) if v is not None]
            model.setdefault(d['id'], {})[day] = r1(sum(vs) / len(vs)) if vs else None

    by_district, lc_by_district = {}, {}
    for sid, m in mon.items():
        if m['d'] and sid in daily:
            by_district.setdefault(m['d'], []).append(sid)
        if m['d'] and sid in lowcost:
            lc_by_district.setdefault(m['d'], []).append(sid)

    # ---------- per-district daily values ----------
    D = {}
    district_rows = []
    for d in districts:
        rec = dict(v=[None] * len(days), b=['-'] * len(days), m=[None] * len(days), n=[0] * len(days), x=[None] * len(days))
        for day in days:
            i = di[day]
            vals = [daily[s][day] for s in by_district.get(d['id'], []) if day in daily[s]]
            mm = r1(sum(vals) / len(vals)) if vals else None
            xm = model.get(d['id'], {}).get(day)
            rec['m'][i], rec['n'][i], rec['x'][i] = mm, len(vals), xm
            if mm is not None:
                rec['v'][i], rec['b'][i] = mm, 'm'
            elif xm is not None:
                rec['v'][i], rec['b'][i] = xm, {'estimate': 'e', 'forecast': 'f'}[model_basis[day]]
            else:
                lc = [lowcost[s][day] for s in lc_by_district.get(d['id'], []) if day in lowcost[s]]
                if lc:
                    rec['v'][i], rec['b'][i], rec['n'][i] = r1(sum(lc) / len(lc)), 'l', len(lc)
            if rec['v'][i] is not None:
                district_rows.append((day, d['id'], d['name'], d['province'], rec['v'][i],
                                      {'m': 'measured', 'e': 'estimate', 'f': 'forecast', 'l': 'low-cost sensors'}[rec['b'][i]], mm, rec['n'][i], xm, model_basis.get(day) or ''))
        D[d['id']] = rec

    # ---------- smog-day chances ----------
    chance, chance_rows = {}, []
    lib = FULL / 'alert-library'
    for s in read(lib / 'index.json')['series']:
        city = s['city'].capitalize()
        for e in read(lib / s['file']):
            y = None if e.get('estimated') or e.get('mean') is None else int(e['mean'] > 75)
            mean = None if y is None else r1(e['mean'])
            chance.setdefault(city, {}).setdefault(str(s['horizon']), {})[e['date']] = [round(e['p'], 4), y, mean, 'paper']
            chance_rows.append((city, e['date'], s['horizon'], round(e['p'], 4), '' if y is None else y, '' if mean is None else mean,
                                'paper', 'US embassy/consulate monitor', 'held out (past-only replay)'))
    try:
        import pandas as pd
        for c in CHANCE_CITIES:
            t = pd.read_parquet(RESEARCH_LIVE / 'artifacts' / f'test_rows_{c}.parquet')
            for _, r in t.iterrows():
                day = r['time'].tz_convert('Asia/Karachi').date().isoformat(); h = int(r['horizon'])
                y = None if pd.isna(r['y24_mean']) else int(r['y_exceed'])
                y24 = None if pd.isna(r['y24_mean']) else round(float(r['y24_mean']), 1)
                chance.setdefault(c.capitalize(), {}).setdefault(str(h), {})[day] = [round(float(r['p_two_stage']), 4), y, y24, 'live']
                chance_rows.append((c.capitalize(), day, h, round(float(r['p_two_stage']), 4), '' if y is None else y, '' if y24 is None else y24,
                                    'live', 'low-cost AirGradient sensors', 'tuning period (in-sample)'))
        latest = read(RESEARCH_LIVE / 'chance-latest.json')
        for e in latest.get('entries', []):
            day = latest['issued_pkt'][:10]
            chance.setdefault(e['city'], {}).setdefault(str(e['horizon_hours']), {})[day] = [round(e['probability'], 4), None, None, 'live']
            chance_rows.append((e['city'], day, e['horizon_hours'], round(e['probability'], 4), '', '', 'live', 'low-cost AirGradient sensors', 'forward (not used for tuning)'))
    except Exception as ex:  # the research repo is optional
        print('no low-cost chances:', ex)

    # ---------- write one file per year, plus the index ----------
    series = {**daily, **lowcost}
    full_days = [d for d in cur_days if sum(1 for s in daily.values() if d in s) > 0]
    top = max(sum(1 for s in daily.values() if d in s) for d in cur_days)
    default_day = [d for d in cur_days if sum(1 for s in daily.values() if d in s) >= 0.8 * top][-1]
    years = sorted({d[:4] for d in days})
    district_years, monitor_years = {}, {}
    for y in years:
        ydays = [d for d in days if d[:4] == y]
        sl = slice(di[ydays[0]], di[ydays[-1]] + 1)
        yd = {}
        for did, rec in D.items():
            sv = sparse(rec['v'][sl])
            if not sv:
                continue
            o, n = sv['o'], len(sv['v'])
            pick = lambda arr: arr[sl][o:o + n]
            yd[did] = dict(o=o, v=sv['v'], b=''.join(pick(rec['b'])), m=pick(rec['m']), n=pick(rec['n']), x=pick(rec['x']))
            district_years.setdefault(did, []).append(int(y))
        ys = {}
        for sid, by in series.items():
            sv = sparse([by.get(d) for d in ydays])
            if sv:
                ys[sid] = sv; monitor_years.setdefault(sid, []).append(int(y))
        yc = {c: {h: {d: v for d, v in byday.items() if d[:4] == y} for h, byday in hs.items()} for c, hs in chance.items()}
        yc = {c: {h: v for h, v in hs.items() if v} for c, hs in yc.items()}
        write_json(FULL / f'archive-{y}.json', dict(year=int(y), days=[ydays[0], ydays[-1]], districts=yd, stations=ys,
                                                    model_basis={d: model_basis[d] for d in ydays if model_basis.get(d)},
                                                    chance={c: hs for c, hs in yc.items() if hs}))
    write_json(FULL / 'archive.json', dict(
        first=days[0], last=days[-1], detailed_from=CUR0, default_day=default_day, years=[int(y) for y in years],
        min_readings=dict(hourly=MIN_1H, three_hourly=MIN_3H),
        stations={s: dict(**mon[s], y=monitor_years[s]) for s in monitor_years},
        district_years=district_years))

    # ---------- downloads ----------
    names = {d['id']: d for d in districts}
    write_csv(DL / 'district_daily.csv', ['day', 'district_id', 'district', 'province', 'pm25_daily', 'basis', 'measured_mean', 'monitors', 'model_value', 'model_basis'], district_rows)
    write_csv(DL / 'monitor_daily.csv', ['day', 'monitor_id', 'monitor', 'network', 'city', 'district_id', 'pm25_daily_mean', 'readings'],
              [(day, s, mon[s]['n'], mon[s]['net'], mon[s]['c'], mon[s]['d'], v, counts.get(s, {}).get(day, ''))
               for s in sorted(series) for day, v in sorted(series[s].items())])
    write_csv(DL / 'monitors.csv', ['monitor_id', 'monitor', 'network', 'city', 'district_id', 'district', 'lat', 'lon', 'first_day', 'last_day', 'days'],
              [(s, m['n'], m['net'], m['c'], m['d'], names.get(m['d'], {}).get('name', ''), m['la'], m['lo'], min(series[s]), max(series[s]), len(series[s]))
               for s, m in mon.items() if s in series])
    write_csv(DL / 'smog_day_chance.csv', ['city', 'issue_day', 'horizon_hours', 'probability', 'smog_day', 'outcome_24h_mean', 'model', 'outcome_measured_on', 'note'], chance_rows)
    readings_csv = DL / 'monitor_readings.csv'
    write_csv(readings_csv, ['time', 'monitor_id', 'pm25', 'qc', 'cadence'], sorted(readings_rows))
    with zipfile.ZipFile(DL / 'monitor_readings.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(readings_csv, 'monitor_readings.csv')
    readings_csv.unlink()
    lc_csv = DL / 'lowcost_readings.csv'
    write_csv(lc_csv, ['time', 'sensor_id', 'pm25_raw', 'provider'], sorted(lowcost_rows))
    with zipfile.ZipFile(DL / 'lowcost_readings.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(lc_csv, 'lowcost_readings.csv')
    lc_csv.unlink()
    for old in ('monitor_3hourly.csv',):
        (DL / old).unlink(missing_ok=True)
    files = [('district_daily', 'district_daily.csv'), ('monitor_daily', 'monitor_daily.csv'), ('monitor_readings', 'monitor_readings.zip'),
             ('lowcost_readings', 'lowcost_readings.zip'), ('monitors', 'monitors.csv'), ('smog_day_chance', 'smog_day_chance.csv')]
    rows = dict(district_daily=len(district_rows), monitor_daily=sum(len(v) for v in series.values()), monitor_readings=len(readings_rows),
                lowcost_readings=len(lowcost_rows), monitors=sum(1 for s in mon if s in series), smog_day_chance=len(chance_rows))
    write_json(DL / 'index.json', dict(days=[days[0], days[-1]], files=[
        dict(name=n, file=f, bytes=(DL / f).stat().st_size, rows=rows[n]) for n, f in files]))

    print(f'{len(days)} days {days[0]}..{days[-1]} in {len(years)} year files; detailed from {CUR0}; default {default_day}')
    print(f'{len(daily)} monitors with daily values; districts with data by year:',
          {y: sum(1 for v in district_years.values() if int(y) in v) for y in years})
    print('chance rows', len(chance_rows), 'cities', sorted(chance))


if __name__ == '__main__':
    main()
