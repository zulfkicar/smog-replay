"""This project's own next-day forecast of each monitor's daily mean PM2.5, scored on years it was not trained on.

Fixed before any test score was looked at (8 December 2026):

  target    a monitor's daily mean on day d+1 (the value the site shows for that monitor), PAQI and US monitors only
            (low-cost sensors are uncorrected, so they are neither inputs nor targets)
  issued    at the end of day d, from that monitor's daily means up to day d and its city's mean on day d
  inputs    log of: day d, d-1, d-2, the 3- and 7-day means, the city mean on d and over 7 days; the change d-1 -> d;
            day of year (sin, cos); day of week
  learner   LightGBM regressor on log(1 + target), the paper's settings: 250 trees, learning rate 0.08, 31 leaves,
            min leaf 30, 0.9 row and feature subsampling, seed 42
  replay    model A trained on targets up to 31 Dec 2024, tested on 2025; model B trained up to 31 Dec 2025, tested on
            2026 (to 7 Dec). Nothing from a test year is used to fit or choose anything. For comparison with
            published work, a third fit trained up to 31 May 2022 is scored at the four US monitors over
            1 Jun 2022 - 31 May 2023, the test year of Iftikhar et al. (2024); this window was added after the
            first two had been scored, but nothing in the design changed.
  baselines persistence (tomorrow = today), the 7-day mean, and PAQI's own forecast map at the monitor: the mean of
            its 24-hour-lead forecasts for the day's 3-hourly times (issued on day d), where at least 6 of 8 exist
            (11 Nov - 4 Dec 2026 only). On those days, ours, persistence and PAQI are scored on identical monitor-days.
  calls     a smog day is a daily mean above 75 ug/m3; a forecast's call is "right" when it is on the same side

The test years were not touched while choosing this design, but the station studies in research/ looked at
2025-26 winters, so treat the result as exploratory, not confirmatory. Training support is thin and uneven:
13 monitors in 2019, 250 in 2025, 484 in 2026.

Run: python pipeline/own_forecast.py   -> docs/own-forecast.json   (reads only public/full; needs lightgbm, numpy)
"""
import datetime as dt
import json
import math
from collections import defaultdict
from pathlib import Path

import lightgbm as lgb
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
FULL = ROOT / 'public' / 'full'
OUT = ROOT / 'docs' / 'own-forecast.json'
SMOG = 75
PARAMS = dict(objective='regression', n_estimators=250, learning_rate=0.08, num_leaves=31, min_child_samples=30,
              subsample=0.9, subsample_freq=1, colsample_bytree=0.9, random_state=42, verbose=-1)
FOLDS = [('A', '2024-12-31', '2025-01-01', '2025-12-31'), ('B', '2025-12-31', '2026-01-01', '2026-12-31')]
CITIES = ['Lahore', 'Islamabad', 'Rawalpindi', 'Karachi', 'Peshawar']


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))


def day(s):
    return dt.date.fromisoformat(s)


# ---------- daily series per monitor
ARCH = read(FULL / 'archive.json')
META = {k: v for k, v in ARCH['stations'].items() if v['net'] in ('paqi', 'us')}
FIRST = day(ARCH['first'])
NDAYS = (day(ARCH['last']) - FIRST).days + 1
series = {k: np.full(NDAYS, np.nan) for k in META}
for y in ARCH['years']:
    a = read(FULL / f'archive-{y}.json')
    off = (day(a['days'][0]) - FIRST).days
    for k, rec in a.get('stations', {}).items():
        if k in series:
            v = np.array([np.nan if x is None else x for x in rec['v']], float)
            s = off + int(rec['o'])
            series[k][s:s + len(v)] = v

city_of = {k: v['c'] for k, v in META.items()}
by_city = defaultdict(list)
for k, c in city_of.items():
    by_city[c].append(k)
city_mean = {}
for c, ks in by_city.items():
    with np.errstate(all='ignore'):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', RuntimeWarning)
            city_mean[c] = np.nanmean(np.vstack([series[k] for k in ks]), axis=0)


def rolling_mean(x, w, need):
    out = np.full_like(x, np.nan)
    ok = np.isfinite(x)
    cs = np.concatenate([[0], np.cumsum(np.where(ok, x, 0))])
    cn = np.concatenate([[0], np.cumsum(ok)])
    for i in range(w - 1, len(x)):
        n = cn[i + 1] - cn[i + 1 - w]
        if n >= need:
            out[i] = (cs[i + 1] - cs[i + 1 - w]) / n
    return out


L = np.log1p
rows = []   # (station, target index t, features, target, persistence, mean7)
for k, x in series.items():
    c = city_of[k]
    m3, m7 = rolling_mean(x, 3, 2), rolling_mean(x, 7, 5)
    cm, cm7 = city_mean[c], rolling_mean(city_mean[c], 7, 5)
    for t in range(3, NDAYS):
        d = t - 1   # issue day
        if not (np.isfinite(x[t]) and np.isfinite(x[d]) and np.isfinite(x[d - 1]) and np.isfinite(m7[d])):
            continue
        date = FIRST + dt.timedelta(days=t)
        doy = date.timetuple().tm_yday
        f = [L(x[d]), L(x[d - 1]), L(x[d - 2]) if np.isfinite(x[d - 2]) else np.nan, L(m3[d]), L(m7[d]),
             L(cm[d]), L(cm7[d]) if np.isfinite(cm7[d]) else np.nan, x[d] - x[d - 1],
             math.sin(2 * math.pi * doy / 365.25), math.cos(2 * math.pi * doy / 365.25), date.weekday()]
        rows.append((k, t, f, x[t], x[d], m7[d]))
X = np.array([r[2] for r in rows], float)
Y = np.array([r[3] for r in rows], float)
T = np.array([r[1] for r in rows])
DATES = np.array([(FIRST + dt.timedelta(days=int(t))).isoformat() for t in T])
pred = np.full(len(rows), np.nan)
fold_info = []
for name, train_end, test_start, test_end in FOLDS:
    tr = DATES <= train_end
    te = (DATES >= test_start) & (DATES <= test_end)
    model = lgb.LGBMRegressor(**PARAMS).fit(X[tr], L(Y[tr]))
    pred[te] = np.expm1(model.predict(X[te]))
    fold_info.append(dict(model=name, trained_to=train_end, train_rows=int(tr.sum()),
                          train_monitors=len({rows[i][0] for i in np.flatnonzero(tr)}),
                          tested=f'{test_start} to {min(test_end, ARCH["last"])}', test_rows=int(te.sum()),
                          test_monitors=len({rows[i][0] for i in np.flatnonzero(te)})))

# ---------- PAQI's forecast map at the monitor, daily mean of its 24-hour-lead forecasts
paqi = {}
for f in set(read(FULL / 'series' / 'index.json').values()):
    for k, srows in read(FULL / 'series' / f).items():
        acc = defaultdict(list)
        for valid, h, fc, _, _ in srows:
            if h == 24 and fc is not None:
                acc[valid[:10]].append(fc)
        for d, v in acc.items():
            if len(v) >= 6:
                paqi[k, d] = sum(v) / len(v)


# ---------- scoring
def calls(fc, ob):
    fc, ob = np.asarray(fc) > SMOG, np.asarray(ob) > SMOG
    return dict(right=int((fc == ob).sum()), wrong=int((fc != ob).sum()), smog_days=int(ob.sum()),
                caught=int((fc & ob).sum()), missed=int((~fc & ob).sum()), false_alarms=int((fc & ~ob).sum()),
                commoner_right=int(max(ob.sum(), (~ob).sum())))


def score(idx, extra=None):
    y = Y[idx]
    out = dict(n=int(len(idx)), monitors=len({rows[i][0] for i in idx}), measured_mean=round(float(y.mean()), 1))
    cols = dict(ours=pred[idx], persistence=np.array([rows[i][4] for i in idx]),
                mean7=np.array([rows[i][5] for i in idx]))
    if extra is not None:
        cols['paqi'] = extra
    for nm, p in cols.items():
        out[nm] = dict(mae=round(float(np.abs(p - y).mean()), 2), rmse=round(float(np.sqrt(((p - y) ** 2).mean())), 2),
                       bias=round(float((p - y).mean()), 2),
                       **calls(p, y))
    return out


tested = np.flatnonzero(np.isfinite(pred))
groups = {}
for yr in ('2025', '2026'):
    sel = tested[np.char.startswith(DATES[tested].astype(str), yr)]
    groups[yr] = {'All monitors': score(sel)}
    for c in CITIES:
        s = sel[[city_of[rows[i][0]] == c for i in sel]]
        if len(s):
            groups[yr][c] = score(s)
# smog season only (Nov-Feb), both years
season = tested[[int(DATES[i][5:7]) in (11, 12, 1, 2) for i in tested]]
groups['smog season'] = {'All monitors': score(season)}
for c in CITIES:
    s = season[[city_of[rows[i][0]] == c for i in season]]
    if len(s):
        groups['smog season'][c] = score(s)
# identical monitor-days with PAQI's forecast
both = np.array([i for i in tested if (rows[i][0], DATES[i]) in paqi], int)
pq = np.array([paqi[rows[i][0], DATES[i]] for i in both])
vs = {'All monitors': score(both, pq)}
for c in CITIES:
    m = np.array([city_of[rows[i][0]] == c for i in both])
    if m.any():
        vs[c] = score(both[m], pq[m])
by_day = defaultdict(lambda: [0, 0, 0])   # dates where ours beat PAQI on mean error
for i, p in zip(both, pq):
    by_day[DATES[i]][0] += abs(pred[i] - Y[i]); by_day[DATES[i]][1] += abs(p - Y[i]); by_day[DATES[i]][2] += 1
days_won = sum(1 for a, b, _ in by_day.values() if a < b)

# the test year of Iftikhar et al. (2024): the four US monitors, 1 Jun 2022 - 31 May 2023, trained on earlier days only
pred_lit = np.full(len(rows), np.nan)
tr = DATES <= '2022-05-31'
te = (DATES >= '2022-06-01') & (DATES <= '2023-05-31') & np.array([r[0].startswith('us-') for r in rows])
pred_lit[te] = np.expm1(lgb.LGBMRegressor(**PARAMS).fit(X[tr], L(Y[tr])).predict(X[te]))
saved, pred = pred, pred_lit
lit = {}
for c in ['Islamabad', 'Lahore', 'Karachi', 'Peshawar']:
    lit[c] = score(np.flatnonzero(te & np.array([city_of[r[0]] == c for r in rows])))
pred = saved
literature_window = dict(test='2022-06-01 to 2023-05-31', trained_to='2022-05-31', train_rows=int(tr.sum()),
                         train_monitors=len({rows[i][0] for i in np.flatnonzero(tr)}), by_city=lit)

out = dict(
    about=__doc__.split('\n\n')[0] + ' Design fixed before scoring; see the docstring of pipeline/own_forecast.py.',
    folds=fold_info, by_year_and_city=groups,
    against_paqi=dict(first=min(DATES[both]), last=max(DATES[both]), days=len(by_day), days_ours_better=days_won,
                      by_city=vs),
    literature_window=literature_window)
OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding='utf-8')
print('wrote', OUT.relative_to(ROOT))
for g, d in out['by_year_and_city'].items():
    a = d['All monitors']
    print(g, a['n'], 'ours', a['ours']['mae'], 'persist', a['persistence']['mae'], 'mean7', a['mean7']['mae'])
for c, d in lit.items():
    print('lit', c, d['n'], 'ours', d['ours']['mae'], d['ours']['rmse'], 'persist', d['persistence']['mae'], d['persistence']['rmse'])
a = vs['All monitors']
print('vs PAQI', a['n'], 'ours', a['ours']['mae'], 'persist', a['persistence']['mae'], 'paqi', a['paqi']['mae'],
      'days won', days_won, '/', len(by_day))
