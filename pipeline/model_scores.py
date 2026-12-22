"""Score every prediction the site shows, from the files it ships (public/full), and write docs/model-scores.json.

  1. The smog-day chance (a probability that the next day's mean is above 75 µg/m³), by city, horizon and
     source: the paper's held-out replay (2021-2025) and the experimental 2026 model.
  2. PAQI's daily estimate map, against the measured district value on days that have both.
  3. PAQI's forecast map: per district on its forecast days, and per monitor (3-hourly, 11 Nov - 4 Dec 2026)
     at each lead time, beside "same as the last reading" (persistence).

Run: python pipeline/model_scores.py   (reads only public/full; needs no downloads)
"""
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FULL = ROOT / 'public' / 'full'
OUT = ROOT / 'docs' / 'model-scores.json'
SMOG = 75
# The level boundaries the site uses (US EPA 24-hour PM2.5, 2024), upper bounds in µg/m³.
LEVEL_MAX = [9, 35.4, 55.4, 125.4, 225.4, math.inf]


def level(v):
    v = math.floor(v * 10) / 10
    return next(i for i, hi in enumerate(LEVEL_MAX) if v <= hi)


def r(x, n=4):
    return None if x is None else round(x, n)


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))


def corr(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    return sxy / math.sqrt(sxx * syy) if sxx and syy else None


def years():
    a = read(FULL / 'archive.json')
    for y in range(int(a['first'][:4]), int(a['last'][:4]) + 1):
        p = FULL / f'archive-{y}.json'
        if p.exists():
            yield read(p)


def add_day(day0, n):
    import datetime as dt
    return (dt.date.fromisoformat(day0) + dt.timedelta(days=n)).isoformat()


# ---------- 1. smog-day chance ----------
def chance_scores(rows):
    """rows: [(p, y)] with y in {0, 1}."""
    n = len(rows)
    if not n:
        return None
    ev = sum(y for _, y in rows)
    rate = ev / n
    brier = sum((p - y) ** 2 for p, y in rows) / n
    brier_rate = sum((rate - y) ** 2 for _, y in rows) / n  # the in-sample event rate: a generous baseline
    hits = sum(1 for p, y in rows if p >= .5 and y)
    misses = sum(1 for p, y in rows if p < .5 and y)
    false_alarms = sum(1 for p, y in rows if p >= .5 and not y)
    correct = sum(1 for p, y in rows if (p >= .5) == bool(y))
    bands = []
    for lo, hi, name in [(0, .2, 'under 20%'), (.2, .5, '20-50%'), (.5, .8, '50-80%'), (.8, 1.01, '80% and over')]:
        b = [(p, y) for p, y in rows if lo <= p < hi]
        if b:
            bands.append(dict(band=name, n=len(b), mean_chance=r(sum(p for p, _ in b) / len(b), 3),
                              smog_share=r(sum(y for _, y in b) / len(b), 3)))
    return dict(n=n, smog_days=ev, right=correct, wrong=n - correct, caught=hits, missed=misses,
                false_alarms=false_alarms, commoner_right=max(ev, n - ev), smog_rate=r(rate, 3), brier=r(brier), brier_event_rate=r(brier_rate),
                brier_skill=r(1 - brier / brier_rate) if brier_rate else None,
                accuracy_at_50=r(correct / n, 3), accuracy_commoner_answer=r(max(rate, 1 - rate), 3),  # always 'yes' or always 'no', whichever is more often right
                hit_rate=r(hits / (hits + misses), 3) if hits + misses else None,
                false_alarm_share=r(false_alarms / (hits + false_alarms), 3) if hits + false_alarms else None,
                first=None, last=None, bands=bands)


def score_chance():
    by = defaultdict(list)
    span = defaultdict(lambda: [None, None])
    for a in years():
        for city, hs in a.get('chance', {}).items():
            for h, days in hs.items():
                for day, (p, y, _, src) in days.items():
                    if y is None or p is None:
                        continue
                    for key in [(src, city, h), (src, 'all four', h)]:
                        by[key].append((p, y))
                        s = span[key]
                        s[0] = min(s[0] or day, day); s[1] = max(s[1] or day, day)
    out = []
    for (src, city, h), rows in sorted(by.items()):
        s = chance_scores(rows)
        s.update(source=src, city=city, horizon_h=int(h), first=span[src, city, h][0], last=span[src, city, h][1])
        out.append(s)
    return out


# ---------- 2 and 3a. PAQI's maps against measured district values ----------
def map_errors(pairs):
    if not pairs:
        return None
    e = [x - m for x, m in pairs]
    return dict(n=len(pairs), mae=r(sum(abs(v) for v in e) / len(e), 1), bias=r(sum(e) / len(e), 1),
                rmse=r(math.sqrt(sum(v * v for v in e) / len(e)), 1),
                r=r(corr([x for x, _ in pairs], [m for _, m in pairs]), 3),
                same_level=r(sum(level(x) == level(m) for x, m in pairs) / len(pairs), 3),
                same_smog_call=r(sum((x > SMOG) == (m > SMOG) for x, m in pairs) / len(pairs), 3),
                measured_mean=r(sum(m for _, m in pairs) / len(pairs), 1))


def score_maps():
    groups = defaultdict(list)
    for a in years():
        mb = a.get('model_basis', {})
        for rec in a['districts'].values():
            for i, (b, m, x) in enumerate(zip(rec['b'], rec['m'], rec['x'])):
                if b != 'm' or m is None or x is None:
                    continue
                day = add_day(a['days'][0], rec['o'] + i)
                kind = mb.get(day)
                if not kind:
                    continue
                season = 'smog season (Nov-Feb)' if int(day[5:7]) in (11, 12, 1, 2) else 'rest of year (Mar-Oct)'
                groups[kind, day[:4], 'all'].append((x, m))
                groups[kind, day[:4], season].append((x, m))
                groups[kind, 'all', 'all'].append((x, m))
    return [dict(map=k, year=y, part=s, **map_errors(v)) for (k, y, s), v in sorted(groups.items())]


# ---------- 3b. PAQI's forecast map at the monitors, by lead time ----------
def score_station_forecasts():
    idx = read(FULL / 'series' / 'index.json')
    by = defaultdict(lambda: dict(f=[], p=[]))
    days = set()
    for f in idx.values():
        for rows in read(FULL / 'series' / f).values():
            for valid, h, fc, m, last in rows:
                if fc is None or m is None:
                    continue
                days.add(valid[:10])
                g = by[h]
                g['f'].append((fc, m))
                if last is not None:
                    g['p'].append((fc, m, last))
    out = []
    for h in sorted(by):
        g = by[h]
        both = g['p']
        out.append(dict(lead_h=h, n=len(g['f']), mae=r(sum(abs(f - m) for f, m in g['f']) / len(g['f']), 1),
                        bias=r(sum(f - m for f, m in g['f']) / len(g['f']), 1),
                        n_with_persistence=len(both),
                        mae_on_those=r(sum(abs(f - m) for f, m, _ in both) / len(both), 1) if both else None,
                        mae_persistence=r(sum(abs(l - m) for _, m, l in both) / len(both), 1) if both else None))
    return dict(first=min(days), last=max(days), leads=out)


def main():
    out = dict(
        about='Scores computed by pipeline/model_scores.py from the files the site ships (public/full). '
              'Brier: mean squared error of a probability (0 is perfect). brier_event_rate: the Brier of always '
              'saying the in-sample smog-day rate. accuracy_at_50: share of days called right with a 50% cutoff.',
        smog_day_chance=score_chance(),
        paqi_maps_vs_measured=score_maps(),
        paqi_forecast_at_monitors=score_station_forecasts(),
    )
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding='utf-8')
    print('wrote', OUT.relative_to(ROOT))


if __name__ == '__main__':
    main()
