"""Draw the README's paper-style figures from the files the site ships (public/full) and docs/model-scores.json.

  fig1-overview   the whole method at a glance: sources -> daily district archive -> smog-day chance -> site, scored
  fig2-model      the smog-day chance model: inputs, three probability components (+ the paper's GRU), the
                  two-stage update, the average, and the rolling-origin replay; the 2026 low-cost variant
  fig3-results    scores: the paper's 13 models, calibration of the chances the site shows, PAQI's estimate map
                  against measured district values, PAQI's forecast at the monitors against persistence

Run: python pipeline/model_scores.py (writes docs/model-scores.json), then python pipeline/figures.py.
Needs matplotlib and numpy. Writes PNGs into docs/images.

The maps, the archive matrix, the chance curve and every score are drawn from the shipped files. The 13-model Brier
values in fig3 (a) are quoted from the research paper's model table (paper/policy_alerts.tex, tab:models). The
small glyphs in fig2 (the weather trace, the error histogram, the curves) are schematic.
"""
import datetime as dt
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PolyCollection
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Ellipse, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

ROOT = Path(__file__).resolve().parent.parent
FULL = ROOT / 'public' / 'full'
OUT = ROOT / 'docs' / 'images'

plt.rcParams.update({'font.family': 'Arial', 'font.size': 9, 'svg.fonttype': 'path', 'axes.linewidth': .8,
                     'xtick.major.width': .8, 'ytick.major.width': .8, 'xtick.major.size': 3, 'ytick.major.size': 3,
                     'mathtext.fontset': 'custom', 'mathtext.rm': 'Arial', 'mathtext.it': 'Arial:italic',
                     'mathtext.bf': 'Arial:bold'})

# One meaning per colour, in every figure.
INK, MUTED, LINE, PANEL = '#1d2228', '#5b636d', '#c9ced4', '#f3f5f7'
DATA, MODEL, UPDATE, OUTC = '#2f6f9f', '#c96a1b', '#2a8a7d', '#1d2228'
# The site's level colours (US EPA 24-hour PM2.5 bands, 2024).
LEVEL_MAX = [9, 35.4, 55.4, 125.4, 225.4, 1e9]
LEVEL_RGB = ['#3fae5a', '#f2d23c', '#f39a33', '#d93a2b', '#8e3f97', '#7e0023']
LEVEL_CMAP = ListedColormap(LEVEL_RGB)
LEVEL_NORM = BoundaryNorm([0] + LEVEL_MAX, 6)
SMOG = 75


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))


def day_add(d0, n):
    return (dt.date.fromisoformat(d0) + dt.timedelta(days=n)).isoformat()


# ---------------------------------------------------------------- data
ARCH = read(FULL / 'archive.json')
DISTRICTS = read(FULL / 'districts-lite.json')
YEARS = {y: read(FULL / f'archive-{y}.json') for y in ARCH['years']}
SCORES = read(ROOT / 'docs' / 'model-scores.json')


def district_day_values(day, field='v'):
    """field 'v': the value the site shows (measured, else PAQI's map); 'x': PAQI's map alone."""
    a = YEARS[int(day[:4])]
    i0 = (dt.date.fromisoformat(day) - dt.date.fromisoformat(a['days'][0])).days
    out = {}
    for did, rec in a['districts'].items():
        k = i0 - int(rec['o'])
        vals = rec.get(field) or []
        if 0 <= k < len(vals) and vals[k] is not None:
            out[did] = vals[k]
    return out


def archive_matrix():
    """Districts x weeks of the daily district value (weekly mean), 2018 to the last day."""
    first, last = dt.date.fromisoformat(ARCH['first']), dt.date.fromisoformat(ARCH['last'])
    ndays = (last - first).days + 1
    ids = [d['id'] for d in DISTRICTS]
    row = {d: i for i, d in enumerate(ids)}
    m = np.full((len(ids), ndays), np.nan)
    for a in YEARS.values():
        off = (dt.date.fromisoformat(a['days'][0]) - first).days
        for did, rec in a['districts'].items():
            if did not in row:
                continue
            v = np.array([np.nan if x is None else x for x in rec['v']], float)
            s = off + int(rec['o'])
            m[row[did], s:s + len(v)] = v
    nw = ndays // 7
    import warnings
    with np.errstate(all='ignore'), warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        w = np.nanmean(m[:, :nw * 7].reshape(len(ids), nw, 7), axis=2)
    order = np.argsort(np.isnan(w).sum(1), kind='stable')   # best-covered districts on top
    measured = int(np.isfinite(m).sum())
    return w[order], ndays, measured, len(ids)


def chance_rows(city, h, src=None):
    rows = []
    for a in YEARS.values():
        for day, (p, y, _, s) in a.get('chance', {}).get(city, {}).get(str(h), {}).items():
            if p is not None and (src is None or s == src):
                rows.append((day, p, y))
    return sorted(rows)


# ---------------------------------------------------------------- drawing helpers
def panel(ax, x, y, w, h, letter, title, color=PANEL):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=0.012', fc=color, ec='none',
                                transform=ax.transAxes, zorder=0))
    ax.text(x + .008, y + h - .014, letter, transform=ax.transAxes, fontsize=11, fontweight='bold', va='top',
            color=INK)
    ax.text(x + .03, y + h - .016, title, transform=ax.transAxes, fontsize=9.5, va='top', color=INK)


def box(ax, x, y, w, h, text='', fc='white', ec=INK, tc=INK, fs=8.5, lw=1, ls='-', bold=False, r=.008, z=3):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f'round,pad=0,rounding_size={r}', fc=fc, ec=ec, lw=lw, ls=ls,
                                transform=ax.transAxes, zorder=z))
    if text:
        ax.text(x + w / 2, y + h / 2, text, transform=ax.transAxes, ha='center', va='center', fontsize=fs, color=tc,
                fontweight='bold' if bold else 'normal', zorder=z + 1)


def circ(ax, x, y, r, **kw):
    """A circle of radius r (in axes-width units) that stays round on a non-square figure."""
    w, h = ax.figure.get_size_inches()
    ax.add_patch(Ellipse((x, y), 2 * r, 2 * r * w / h, transform=ax.transAxes, **kw))


def arrow(ax, p, q, color=INK, lw=1.1, ls='-', rad=0, head=7, z=2):
    ax.add_patch(FancyArrowPatch(p, q, transform=ax.transAxes, arrowstyle=f'-|>,head_length={head / 18},'
                                 f'head_width={head / 30}', color=color, lw=lw, ls=ls, zorder=z,
                                 connectionstyle=f'arc3,rad={rad}', shrinkA=0, shrinkB=0, mutation_scale=10))


def label(ax, x, y, s, fs=8, c=INK, ha='center', va='center', **kw):
    fs = fs if fs < 6 else max(fs, 7.2)   # keep text legible at the README's ~830 px width
    ax.text(x, y, s, transform=ax.transAxes, fontsize=fs, color=c, ha=ha, va=va, **{'zorder': 10, **kw})


def inset(fig, ax, x, y, w, h):
    """An axes placed in ax's axes-fraction coordinates."""
    b = ax.get_position()
    return fig.add_axes([b.x0 + x * b.width, b.y0 + y * b.height, w * b.width, h * b.height])


def bare(a):
    a.set_xticks([]); a.set_yticks([])
    for s in a.spines.values():
        s.set_visible(False)
    a.patch.set_alpha(0)


def draw_districts(a, values=None, edge='white', lw=.15, nodata='#dfe3e8'):
    polys, colors = [], []
    for d in DISTRICTS:
        v = None if values is None else values.get(d['id'])
        c = nodata if v is None else LEVEL_RGB[next(i for i, hi in enumerate(LEVEL_MAX) if v <= hi)]
        for ring in d['rings']:
            polys.append(np.array(ring)); colors.append(c)
    a.add_collection(PolyCollection(polys, facecolors=colors, edgecolors=edge, linewidths=lw))
    a.set_xlim(60.6, 77.9); a.set_ylim(23.6, 37.2); a.set_aspect(1.1)
    bare(a)


def tree_icon(a, x, y, s=.03, color=MODEL):
    """A small decision tree glyph centred at (x, y) in axes fraction."""
    pts = [(x, y + s), (x - s * .9, y), (x + s * .9, y), (x - s * 1.35, y - s), (x - s * .45, y - s),
           (x + s * .45, y - s), (x + s * 1.35, y - s)]
    for i, j in [(0, 1), (0, 2), (1, 3), (1, 4), (2, 5), (2, 6)]:
        a.plot([pts[i][0], pts[j][0]], [pts[i][1], pts[j][1]], color=color, lw=1, transform=a.transAxes, zorder=5)
    for px, py in pts:
        circ(a, px, py, s * .2, fc=color, ec='none', zorder=6)


def sparkline(a, x, y, w, h, vals, color=DATA, lw=1, thr=None, fill=False):
    v = np.asarray(vals, float)
    lo, hi = np.nanmin(v), np.nanmax(v)
    xs = x + np.linspace(0, w, len(v))
    ys = y + (v - lo) / (hi - lo or 1) * h
    a.plot(xs, ys, color=color, lw=lw, transform=a.transAxes, zorder=5, solid_capstyle='round')
    if fill:
        a.fill_between(xs, y, ys, color=color, alpha=.15, transform=a.transAxes, zorder=4, lw=0)
    if thr is not None and lo < thr < hi:
        ty = y + (thr - lo) / (hi - lo) * h
        a.plot([x, x + w], [ty, ty], color=LEVEL_RGB[3], lw=.8, ls=(0, (2, 1.5)), transform=a.transAxes, zorder=5)


def sigmoid_glyph(a, x, y, w, h, color=UPDATE, lw=1.2):
    t = np.linspace(-5, 5, 40)
    a.plot(x + (t + 5) / 10 * w, y + 1 / (1 + np.exp(-t)) * h, color=color, lw=lw, transform=a.transAxes, zorder=6)


def save(fig, name, svg=True):
    for ext in ('svg', 'png') if svg else ('png',):
        fig.savefig(OUT / f'{name}.{ext}', dpi=220 if ext == 'png' else None, facecolor='white')
    plt.close(fig)
    print('wrote', f'docs/images/{name}' + ('.svg/.png' if svg else '.png'))


def lahore_series():
    """Daily Lahore district value over the 2024-25 winter, for small glyphs."""
    lahore = next(d['id'] for d in DISTRICTS if d['name'] == 'Lahore')
    vals = []
    for i in range(0, 120):
        day = day_add('2024-10-15', i)
        vals.append(district_day_values(day).get(lahore, np.nan))
    v = np.array(vals, float)
    return np.where(np.isnan(v), np.nanmean(v), v)


def lahore_has(y):
    lahore = next(d['id'] for d in DISTRICTS if d['name'] == 'Lahore')
    rec = YEARS[y]['districts'].get(lahore)
    return bool(rec) and any(v is not None for v in rec['v'])


# ---------------------------------------------------------------- figure 1: overview
def fig_overview():
    fig = plt.figure(figsize=(10, 3.9))
    ax = fig.add_axes([0, 0, 1, 1]); bare(ax); ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    P = [(.008, .19), (.208, .19), (.432, .196), (.64, .17), (.822, .17)]   # x, width
    titles = ['Sources', 'Daily district archive', 'Smog-day chance', 'Interactive atlas', 'Held-out scoring']
    for k, ((x, w), t) in enumerate(zip(P, titles)):
        panel(ax, x, .04, w, .92, 'abcde'[k], t)
    for k in range(4):
        x0 = P[k][0] + P[k][1]; x1 = P[k + 1][0]
        arrow(ax, (x0 - .004, .5), (x1 + .004, .5), lw=1.6, head=9)

    # a. sources: the monitor network on the district map, and PAQI's estimate map
    st = ARCH['stations']
    a1 = inset(fig, ax, .012, .47, .18, .40)
    draw_districts(a1, None, edge='white', lw=.2, nodata='#dde2e7')
    for net, c, m, s in [('paqi', DATA, 'o', 4), ('lowcost', '#7fb2d6', 'o', 4), ('us', INK, '*', 60)]:
        pts = [(v['lo'], v['la']) for v in st.values() if v['net'] == net]
        a1.scatter(*zip(*pts), s=s, c=c, marker=m, lw=0, zorder=5, edgecolors='white')
    label(ax, .10, .45, f'{len(st)} monitors', fs=8, c=MUTED)
    for k, (c, m, s, nm) in enumerate([(DATA, 'o', 3, 'PAQI'), ('#7fb2d6', 'o', 3, 'low-cost'), (INK, '*', 6, 'US')]):
        xx = .03 + k * .058
        ax.plot([xx], [.41], marker=m, ms=s, color=c, mew=0, transform=ax.transAxes)
        label(ax, xx + .007, .41, nm, fs=7, c=MUTED, ha='left')
    a2 = inset(fig, ax, .022, .13, .16, .27)
    draw_districts(a2, district_day_values('2025-11-20', 'x'), lw=.1)
    label(ax, .10, .085, 'daily estimate maps', fs=8, c=MUTED)

    # b. the archive: one district's daily values as a calendar (rows = years, columns = days of the year)
    _, ndays, _, nd = archive_matrix()
    lahore = next(d['id'] for d in DISTRICTS if d['name'] == 'Lahore')
    years = [y for y in ARCH['years'] if lahore_has(y)]
    cal = np.full((len(years), 366), np.nan)
    for r, y in enumerate(years):
        a = YEARS[y]
        rec = a['districts'].get(lahore)
        if not rec:
            continue
        d0 = dt.date.fromisoformat(a['days'][0]) + dt.timedelta(days=int(rec['o']))
        for i, v in enumerate(rec['v']):
            day = d0 + dt.timedelta(days=i)
            if v is not None and day.year == y:
                cal[r, day.timetuple().tm_yday - 1] = v
    a3 = inset(fig, ax, .228, .25, .155, .55)
    a3.imshow(np.where(np.isnan(cal), -1, cal), aspect='auto', interpolation='nearest',
              cmap=ListedColormap(['#e4e7eb'] + LEVEL_RGB), norm=BoundaryNorm([-2, 0] + LEVEL_MAX, 7))
    bare(a3)
    for r, y in enumerate(years):
        if r % 2 == 0:
            a3.text(-6, r, str(y), fontsize=6.5, color=MUTED, ha='right', va='center')
    for m, nm in [(0, 'Jan'), (181, 'Jul'), (334, 'Dec')]:
        a3.text(m, len(years) - .3, nm, fontsize=6.5, color=MUTED, ha='left', va='top')
    label(ax, .222, .86, f'{nd} districts × {ndays:,} days', fs=8, c=MUTED, ha='left')
    label(ax, .305, .2, 'Lahore, one cell per day', fs=7.5, c=MUTED)
    label(ax, .305, .085, 'one value per district per day', fs=8, c=MUTED)
    # level colour key
    for i, c in enumerate(LEVEL_RGB):
        ax.add_patch(Rectangle((.262 + i * .014, .125), .014, .022, transform=ax.transAxes, fc=c, ec='white', lw=.4))
    label(ax, .2585, .136, '0', fs=7, c=MUTED, ha='right'); label(ax, .35, .136, '>225', fs=7, c=MUTED,
                                                                 ha='left')

    # c. the chance model as a glyph, and its output through one winter
    x0 = .445
    sparkline(ax, x0, .72, .045, .09, lahore_series()[:40], color=DATA, lw=.9)
    label(ax, x0 + .022, .665, 'PM$_{2.5}$,\nweather', fs=7, c=MUTED, linespacing=1)
    for j, (yy, c) in enumerate([(.80, MODEL), (.73, MODEL), (.66, MODEL)]):
        box(ax, x0 + .065, yy - .025, .035, .05, '', fc='white', ec=c, lw=1.1)
        label(ax, x0 + .0825, yy, ['E', 'G', 'C'][j], fs=8, c=c, fontweight='bold')
        arrow(ax, (x0 + .05, .76), (x0 + .063, yy), lw=.7, head=5)
        arrow(ax, (x0 + .102, yy), (x0 + .123, .73), lw=.7, head=5)
    circ(ax, x0 + .133, .73, .011, fc='white', ec=INK, lw=1.1, zorder=5)
    label(ax, x0 + .133, .73, r'$\bar{q}$', fs=8.5)
    arrow(ax, (x0 + .145, .73), (x0 + .16, .73), lw=.8, head=5)
    label(ax, x0 + .172, .73, 'p', fs=10, c=INK, fontstyle='italic')
    label(ax, .53, .60, 'Fig. 2', fs=7.5, c=MUTED)
    rows = [r for r in chance_rows('Islamabad', 24) if '2024-10-01' <= r[0] <= '2025-02-28' and r[2] is not None]
    a4 = inset(fig, ax, .447, .12, .17, .38)
    xs = np.arange(len(rows))
    a4.bar(xs, [y for _, _, y in rows], width=1, color=LEVEL_RGB[3], alpha=.22, lw=0)
    a4.plot(xs, [p for _, p, _ in rows], color=INK, lw=.9)
    a4.set_ylim(0, 1.02); a4.set_xlim(0, len(rows) - 1)
    a4.set_yticks([0, .5, 1]); a4.set_yticklabels(['0', '', '1'], fontsize=7); a4.set_xticks([])
    for s in ['top', 'right']:
        a4.spines[s].set_visible(False)
    a4.tick_params(length=2, pad=1)
    label(ax, .532, .075, 'Islamabad, Oct 2024 – Feb 2025', fs=7.5, c=MUTED)
    ax.add_patch(Rectangle((.452, .52), .012, .02, transform=ax.transAxes, fc=LEVEL_RGB[3], alpha=.3, lw=0))
    label(ax, .467, .53, 'smog day', fs=7, c=MUTED, ha='left')
    ax.plot([.53, .545], [.53, .53], color=INK, lw=.9, transform=ax.transAxes)
    label(ax, .548, .53, 'chance', fs=7, c=MUTED, ha='left')

    # d. the site: map, chat, data
    a5 = inset(fig, ax, .65, .44, .15, .42)
    draw_districts(a5, district_day_values(ARCH['default_day']), lw=.1)
    cx = .655
    for j, (wd, al) in enumerate([(.09, 'left'), (.075, 'right'), (.1, 'left')]):
        yy = .33 - j * .065
        xx = cx if al == 'left' else cx + .145 - wd
        box(ax, xx, yy, wd, .045, '', fc='white' if al == 'left' else '#dbe9f4', ec=LINE, lw=.8, r=.012)
        for k, ln in enumerate([.75, .45]):
            ax.plot([xx + .01, xx + .01 + (wd - .02) * ln], [yy + .031 - k * .016] * 2, color='#9aa3ad', lw=1.4,
                    transform=ax.transAxes, solid_capstyle='round', zorder=5)
    label(ax, .725, .085, 'map · chat · data, English and Urdu', fs=7.5, c=MUTED)

    # e. scoring: a reliability glyph and the persistence check
    a6 = inset(fig, ax, .845, .40, .12, .40)
    paper = next(s for s in SCORES['smog_day_chance'] if s['source'] == 'paper' and s['city'] == 'all four'
                 and s['horizon_h'] == 24)
    a6.plot([0, 1], [0, 1], color=LINE, lw=1)
    a6.plot([b['mean_chance'] for b in paper['bands']], [b['smog_share'] for b in paper['bands']], 'o-', color=INK,
            ms=3.5, lw=1)
    a6.set_xlim(0, 1); a6.set_ylim(0, 1); a6.set_xticks([0, 1]); a6.set_yticks([0, 1])
    a6.tick_params(labelsize=7, length=2, pad=1); a6.set_aspect('equal')
    for s in ['top', 'right']:
        a6.spines[s].set_visible(False)
    a6.set_xlabel('forecast', fontsize=7.5, labelpad=0, color=MUTED)
    a6.set_ylabel('observed', fontsize=7.5, labelpad=0, color=MUTED)
    label(ax, .905, .25, f"Brier {paper['brier']:.3f}", fs=8)
    label(ax, .905, .19, f"{paper['accuracy_at_50']:.0%} days right", fs=8, c=MUTED)
    label(ax, .905, .085, 'held out, 2021–25', fs=7.5, c=MUTED)
    save(fig, 'fig1-overview', svg=False)   # three district maps make the SVG ~1.7 MB


# ---------------------------------------------------------------- figure 2: model architecture
def fig_model():
    fig = plt.figure(figsize=(10, 5.3))
    ax = fig.add_axes([0, 0, 1, 1]); bare(ax); ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    top, bot = .27, .965   # the model row
    panel(ax, .008, top, .175, bot - top, 'a', 'Inputs at 08:00')
    panel(ax, .191, top, .335, bot - top, 'b', 'Probability components')
    panel(ax, .534, top, .27, bot - top, 'c', 'Two-stage update')
    panel(ax, .812, top, .18, bot - top, 'd', 'Smog-day chance')
    panel(ax, .008, .02, .49, .225, 'e', 'Rolling-origin replay, 2021–25')
    panel(ax, .506, .02, .486, .225, 'f', 'Conformal calibration')

    # a. inputs: three groups, then the feature vector
    lv = lahore_series()
    rng = np.random.default_rng(3)
    groups = [(.83, 'PM$_{2.5}$', DATA, lv[30:102]), (.69, 'weather', DATA, 12 + 4 * np.sin(np.linspace(0, 9, 72))
                                                     + rng.normal(0, .6, 72)), (.55, 'calendar', DATA, None)]
    for y, name, c, vals in groups:
        box(ax, .02, y - .045, .095, .09, '', fc='white', ec=LINE, lw=.8)
        if vals is not None:
            sparkline(ax, .027, y - .03, .081, .055, vals, color=c, lw=.9, thr=SMOG if name == 'PM$_{2.5}$' else None)
        else:
            for k, ph in enumerate([0, math.pi / 2]):
                t = np.linspace(0, 2 * math.pi, 50)
                ax.plot(.03 + t / (2 * math.pi) * .075, y - .002 + .026 * np.sin(t + ph), color=c, lw=.9,
                        transform=ax.transAxes, alpha=1 - .45 * k, zorder=5)
        label(ax, .067, y - .062, name, fs=7.5, c=MUTED)
    # feature vector
    for k in range(33):
        ax.add_patch(Rectangle((.135, .8515 - k * .0155), .022, .0155, transform=ax.transAxes,
                               fc=DATA if k < 12 else ('#7fb2d6' if k < 27 else '#c4dbec'), ec='white', lw=.4,
                               zorder=3))
    label(ax, .146, .335, r'$x \in \mathbb{R}^{33}$', fs=8)
    for y, _, _, _ in groups:
        arrow(ax, (.117, y), (.133, min(max(y, .4), .86)), lw=.7, head=5)

    # b. components
    xr = .21
    # regressor -> y-hat -> residual distribution -> pE and pG
    box(ax, xr, .755, .072, .12, '', ec=MODEL, lw=1.2)
    tree_icon(ax, xr + .036, .825, .018)
    label(ax, xr + .036, .775, 'LightGBM\nregressor', fs=7, c=MODEL, linespacing=1)
    arrow(ax, (.16, .78), (xr - .002, .815), lw=.9)
    label(ax, xr + .095, .835, 'ŷ', fs=10, fontstyle='italic')
    arrow(ax, (xr + .074, .815), (xr + .118, .815), lw=.9)
    # residual histogram with the threshold
    hx, hy, hw, hh = xr + .12, .735, .1, .16
    box(ax, hx, hy, hw, hh, '', ec=LINE, lw=.8)
    e = np.random.default_rng(1).normal(0, 1, 4000)
    cnt, edges = np.histogram(e, bins=14, range=(-3, 3))
    for k, n in enumerate(cnt):
        xx = hx + .008 + k * (hw - .016) / 14
        hcol = LEVEL_RGB[3] if edges[k] >= 1.0 else '#b8c4cf'
        ax.add_patch(Rectangle((xx, hy + .03), (hw - .016) / 14 * .9, n / cnt.max() * (hh - .06),
                               transform=ax.transAxes, fc=hcol, lw=0, zorder=4))
    t = np.linspace(-3, 3, 60)
    ax.plot(hx + .008 + (t + 3) / 6 * (hw - .016), hy + .03 + np.exp(-t * t / 2) * (hh - .06), color=INK, lw=.8,
            transform=ax.transAxes, zorder=5)
    tx = hx + .008 + 4 / 6 * (hw - .016)
    ax.plot([tx, tx], [hy + .02, hy + hh - .02], color=LEVEL_RGB[3], lw=1, ls=(0, (2, 1.5)), transform=ax.transAxes,
            zorder=6)
    label(ax, tx + .002, hy + hh - .012, r'$75-\hat{y}$', fs=6.5, c=LEVEL_RGB[3], ha='left', va='top')
    label(ax, hx + hw / 2, hy + .013, '90-day scores', fs=6.5, c=MUTED)
    for yy, nm in [(.85, 'p_E'), (.78, 'p_G')]:
        arrow(ax, (hx + hw + .002, .815), (hx + hw + .03, yy), lw=.8, head=5)
        label(ax, hx + hw + .042, yy, nm.replace('_', ''), fs=8.5, c=MODEL, fontweight='bold')
    label(ax, hx + hw + .042, .888, 'conformal', fs=6.5, c=UPDATE)
        # classifier -> Platt -> pC
    yc = .58
    box(ax, xr, yc - .06, .072, .12, '', ec=MODEL, lw=1.2)
    tree_icon(ax, xr + .036, yc + .01, .018)
    label(ax, xr + .036, yc - .04, 'LightGBM\nclassifier', fs=7, c=MODEL, linespacing=1)
    arrow(ax, (.16, .6), (xr - .002, yc), lw=.9)
    arrow(ax, (xr + .074, yc), (xr + .118, yc), lw=.9)
    box(ax, xr + .12, yc - .045, .1, .09, '', ec=LINE, lw=.8)
    sigmoid_glyph(ax, xr + .135, yc - .03, .07, .06, color=MODEL, lw=1.1)
    label(ax, xr + .17, yc - .058, 'Platt, last 90 d', fs=6.5, c=MUTED)
    arrow(ax, (xr + .222, yc), (xr + .25, yc), lw=.8, head=5)
    label(ax, xr + .262, yc, 'pC', fs=8.5, c=MODEL, fontweight='bold')
    # GRU: paper hybrid only (dashed)
    yg = .385
    box(ax, xr - .008, yg - .085, .318, .145, '', fc='none', ec=MUTED, lw=.9, ls=(0, (3, 2)), z=2)
    label(ax, xr + .305, yg + .045, 'hybrid ensemble: + pR, lowest Brier at 24 h', fs=6.5, c=MUTED, ha='right')
    # 72 x 14 sequence tensor
    for k in range(5):
        ax.add_patch(Rectangle((xr + .004 + k * .004, yg - .06 + k * .008), .04, .07, transform=ax.transAxes,
                               fc='white', ec=DATA, lw=.7, zorder=3 + k))
    label(ax, xr + .034, yg - .072, '72 h × 14', fs=7, c=MUTED)
    arrow(ax, (.16, .42), (xr + .002, yg - .02), lw=.7, head=5, ls=(0, (3, 2)))
    # unrolled GRU cells
    gx = xr + .07
    for k in range(4):
        box(ax, gx + k * .032, yg - .035, .024, .05, 'h' if k < 3 else '', ec=MODEL, lw=1, fs=7, tc=MODEL)
        if k < 3:
            arrow(ax, (gx + k * .032 + .025, yg - .01), (gx + (k + 1) * .032 - .001, yg - .01), lw=.7, head=4)
    label(ax, gx + 3 * .032 + .012, yg - .01, '…', fs=8, c=MODEL)
    label(ax, gx + .06, yg - .065, 'GRU, 48 units', fs=7, c=MODEL)
    arrow(ax, (gx + .13, yg - .01), (gx + .152, yg - .01), lw=.8, head=5)
    sigmoid_glyph(ax, gx + .155, yg - .035, .03, .05, color=MODEL, lw=1)
    arrow(ax, (gx + .188, yg - .01), (gx + .205, yg - .01), lw=.8, head=5)
    label(ax, gx + .219, yg - .01, 'pR', fs=8.5, c=MUTED, fontweight='bold')

    # c. two-stage update: one logistic map per component, chosen by a two-stage gate
    label(ax, .669, .905, r'$q = \sigma(a + b\,\mathrm{logit}\,p)$', fs=8.5, c=UPDATE)
    mx, mw, mh = .565, .062, .055
    for nm, yy in [('E', .85), ('G', .78), ('C', .58)]:
        arrow(ax, (.486, yy), (mx - .003, yy), lw=.8, head=5)
        box(ax, mx, yy - mh / 2, mw, mh, '', ec=UPDATE, lw=1.1)
        t = np.linspace(-5, 5, 40)
        ax.plot(mx + .008 + (t + 5) / 10 * (mw - .016), yy - mh / 2 + .008 + 1 / (1 + np.exp(-t)) * (mh - .016),
                color=LINE, lw=1, transform=ax.transAxes, zorder=5)
        ax.plot(mx + .008 + (t + 5) / 10 * (mw - .016),
                yy - mh / 2 + .008 + 1 / (1 + np.exp(-1.5 * (t - 1))) * (mh - .016), color=UPDATE, lw=1.3,
                transform=ax.transAxes, zorder=6)
        label(ax, mx + mw + .016, yy, 'q' + nm, fs=8.5, c=UPDATE, fontweight='bold')
    # the gate: other cities nominate, the own city's earlier outcomes may veto
    gy = .43
    for k, nm in enumerate(['ISB', 'KHI', 'PEW']):
        circ(ax, .566 + k * .03, gy, .013, fc='white', ec=UPDATE, lw=1, zorder=5)
        label(ax, .566 + k * .03, gy, nm, fs=5.5, c=UPDATE)
    label(ax, .596, gy - .06, '1  nominate', fs=7.5, c=UPDATE)
    arrow(ax, (.616, gy), (.69, gy), lw=.9, head=6)
    circ(ax, .71, gy, .018, fc='white', ec=UPDATE, lw=1.2, zorder=5)
    label(ax, .71, gy, 'LHE', fs=6, c=UPDATE)
    label(ax, .71, gy - .06, '2  veto', fs=7.5, c=UPDATE)
    arrow(ax, (.71, gy + .036), (.612, .68), lw=.9, head=6, rad=.3, color=UPDATE)
    label(ax, .596, .68, 'a, b', fs=7.5, c=UPDATE, fontstyle='italic')
    arrow(ax, (.596, .70), (.596, .75), lw=.8, head=5, color=UPDATE)
    arrow(ax, (.596, .66), (.596, .61), lw=.8, head=5, color=UPDATE)
    label(ax, .653, .31, 'matured outcomes only', fs=7, c=MUTED)

    # d. average and output
    for yy in [.85, .78, .58]:
        arrow(ax, (.655, yy), (.826, .70), lw=.8, head=5)
    circ(ax, .845, .70, .02, fc='white', ec=INK, lw=1.3, zorder=5)
    label(ax, .845, .70, r'$\bar{q}$', fs=10)
    label(ax, .845, .64, 'mean', fs=7, c=MUTED)
    arrow(ax, (.867, .70), (.892, .70), lw=1.1)
    gx0, gy0, rx, ry = .94, .69, .042, .042 * 10 / 5.3
    for k in range(40):
        th0, th1 = math.pi * (1 - k / 40), math.pi * (1 - (k + 1) / 40)
        ax.add_patch(Polygon([(gx0 + rx * math.cos(th0), gy0 + ry * math.sin(th0)),
                              (gx0 + rx * math.cos(th1), gy0 + ry * math.sin(th1)),
                              (gx0 + .7 * rx * math.cos(th1), gy0 + .7 * ry * math.sin(th1)),
                              (gx0 + .7 * rx * math.cos(th0), gy0 + .7 * ry * math.sin(th0))], closed=True,
                             transform=ax.transAxes, fc='#cfd5db' if k < 30 else LEVEL_RGB[3], ec='none', zorder=4))
    th = math.pi * (1 - .82)
    ax.plot([gx0, gx0 + .9 * rx * math.cos(th)], [gy0, gy0 + .9 * ry * math.sin(th)], color=INK, lw=1.5,
            transform=ax.transAxes, zorder=6)
    label(ax, gx0, gy0 - .045, r'$P(\bar{Y} > 75)$', fs=9)
    label(ax, .902, .5, '24 h · 72 h', fs=8, c=MUTED)
    paper24 = next(x for x in SCORES['smog_day_chance'] if x['source'] == 'paper' and x['city'] == 'all four'
                   and x['horizon_h'] == 24)
    label(ax, .902, .42, f"held out: Brier {paper24['brier']:.3f}", fs=7.5)
    label(ax, .902, .37, f"{paper24['accuracy_at_50']:.0%} of days right", fs=7.5, c=MUTED)

    # e. rolling-origin replay
    x0, x1 = .03, .47
    span = x1 - x0
    for k in range(3):
        y = .165 - k * .045
        o = .62 + k * .1
        ax.add_patch(Rectangle((x0, y), (o - .18) * span, .03, transform=ax.transAxes, fc='#cfdbe6', lw=0))
        ax.add_patch(Rectangle((x0 + (o - .18) * span, y), .18 * span, .03, transform=ax.transAxes, fc=UPDATE,
                               alpha=.55, lw=0))
        ax.add_patch(Rectangle((x0 + o * span, y), .06 * span, .03, transform=ax.transAxes, fc=INK, lw=0))
    label(ax, x0 + .25 * span, .18, 'train (expanding)', fs=7.5, c=MUTED)
    label(ax, x0 + .53 * span, .209, '90 d calibrate', fs=7.5, c=UPDATE)
    label(ax, x0 + .69 * span, .209, '30 d test', fs=7.5)
    label(ax, x0, .045, 'monthly origins from January 2021; every model refit each month', fs=7.5, c=MUTED, ha='left')

    # f. conformal calibration: held-out errors give the exceedance probability
    rng = np.random.default_rng(7)
    errs = np.sort(rng.normal(0, 1, 46))
    ex0, ex1, ey = .53, .73, .125
    ax.plot([ex0, ex1], [ey, ey], color=LINE, lw=1, transform=ax.transAxes)
    thr = 1.0
    for k, e in enumerate(errs):
        xx = ex0 + (e + 3) / 6 * (ex1 - ex0)
        jitter = (k % 4) * .012
        circ(ax, xx, ey + .012 + jitter, .0035, fc=LEVEL_RGB[3] if e > thr else '#9aa3ad', ec='none', zorder=5)
    tx = ex0 + (thr + 3) / 6 * (ex1 - ex0)
    ax.plot([tx, tx], [ey - .01, ey + .07], color=LEVEL_RGB[3], lw=1, ls=(0, (2, 1.5)), transform=ax.transAxes)
    label(ax, tx + .003, ey + .075, r'$75-\hat{y}$', fs=7.5, c=LEVEL_RGB[3], ha='left')
    label(ax, (ex0 + ex1) / 2, .085, r'errors $e_i = y_i - \hat{y}_i$ on the 90-day calibration block', fs=7.2,
          c=MUTED)
    arrow(ax, (ex1 + .01, .15), (ex1 + .035, .15), lw=.9)
    label(ax, .86, .155, r'$p_E = \dfrac{1 + \#\{e_i > 75-\hat{y}\}}{n + 2}$', fs=10, c=INK)
    label(ax, .86, .06, 'an outcome joins only once observed (s + h)', fs=7.2, c=MUTED)
    save(fig, 'fig2-model', svg=False)


# ---------------------------------------------------------------- figure 3: results
PAPER_TABLE = [  # (model, 24 h, 72 h, kind) from paper/policy_alerts.tex, tab:models
    ('90-day event rate', .1872, .1850, 'base'), ('persistence', .1166, .1790, 'base'),
    ('point forecast + threshold', .1391, .1721, 'base'), ('calendar-neighbourhood rate', .1053, .1103, 'base'),
    ('seasonal Fourier logistic', .0984, .1040, 'base'), ('SARIMAX', .1008, .1072, 'base'),
    ('residual ECDF (pE)', .1011, .1290, 'comp'), ('Gaussian residual (pG)', .1025, .1294, 'comp'),
    ('LightGBM classifier (pC)', .1003, .1523, 'comp'), ('LSTM', .1010, .1453, 'seq'),
    ('GRU (pR)', .0907, .1537, 'seq'), ('three-component ensemble', .0955, .1269, 'ens'),
    ('hybrid ensemble (+GRU)', .0889, .1265, 'ens')]


def fig_results():
    fig, axs = plt.subplots(1, 4, figsize=(10, 3.5), gridspec_kw=dict(width_ratios=[1.55, 1, 1, 1]))
    fig.subplots_adjust(left=.165, right=.97, bottom=.3, top=.84, wspace=.35)
    titles = ['13 models, held out', 'Calibration, held out', 'Days called right, 24 h', 'Days called right, 72 h']
    for k, a in enumerate(axs):
        x0 = .008 if k == 0 else a.get_position().x0 - .055
        fig.text(x0, .95, 'abcd'[k], fontsize=11, fontweight='bold', va='center')
        fig.text(x0 + .02, .95, titles[k], fontsize=9, va='center')
        for s in ['top', 'right']:
            a.spines[s].set_visible(False)
        a.tick_params(labelsize=7.5)

    # a. 13 models, Brier, 24 h and 72 h
    a = axs[0]
    rows = sorted(PAPER_TABLE, key=lambda r: -r[1])
    col = {'base': '#9aa3ad', 'comp': MODEL, 'seq': '#e0a46e', 'ens': INK}
    for i, (nm, b24, b72, kind) in enumerate(rows):
        a.plot([b24, b72], [i, i], color=LINE, lw=1, zorder=1)
        a.scatter([b24], [i], s=22, color=col[kind], zorder=3)
        a.scatter([b72], [i], s=22, facecolor='white', edgecolor=col[kind], lw=1.1, zorder=3)
    a.set_yticks(range(len(rows))); a.set_yticklabels([r[0] for r in rows], fontsize=7.5)
    a.set_xlim(.08, .195); a.set_xlabel('Brier loss (lower is better)', fontsize=8)
    a.scatter([], [], s=22, color=INK, label='24 h'); a.scatter([], [], s=22, fc='white', ec=INK, label='72 h')
    a.legend(fontsize=7, frameon=False, loc='upper right', handletextpad=.2, borderaxespad=0)

    # b. calibration of the chances, held out
    a = axs[1]
    a.plot([0, 1], [0, 1], color=LINE, lw=1)
    for h, fc in [(24, INK), (72, 'white')]:
        r = next(x for x in SCORES['smog_day_chance'] if x['source'] == 'paper' and x['city'] == 'all four'
                 and x['horizon_h'] == h)
        xs_, ys_ = [b['mean_chance'] for b in r['bands']], [b['smog_share'] for b in r['bands']]
        a.plot(xs_, ys_, '-', color=INK, lw=.8, alpha=.6)
        a.scatter(xs_, ys_, s=[8 + b['n'] / 12 for b in r['bands']], fc=fc, ec=INK, lw=1, zorder=3, label=f'{h} h')
    a.set_xlim(0, 1); a.set_ylim(0, 1); a.set_aspect('equal')
    a.set_xlabel('chance given', fontsize=8); a.set_ylabel('share that were smog days', fontsize=8)
    a.legend(fontsize=7, frameon=False, loc='upper left', handletextpad=.1, borderaxespad=0, markerscale=.6)

    # c, d. right and wrong calls by city
    cities = ['Lahore', 'Peshawar', 'Karachi', 'Islamabad', 'all four']
    parts = [('caught', 'smog day called', LEVEL_RGB[3], 1), ('right_clean', 'clean day called', '#8fbf9a', 1),
             ('missed', 'smog day missed', '#c9ced4', .9), ('false_alarms', 'false alarm', '#5b636d', .9)]
    for a, h in [(axs[2], 24), (axs[3], 72)]:
        for i, c in enumerate(cities):
            r = next(x for x in SCORES['smog_day_chance'] if x['source'] == 'paper' and x['city'] == c
                     and x['horizon_h'] == h)
            vals = dict(caught=r['caught'], right_clean=r['right'] - r['caught'], missed=r['missed'],
                        false_alarms=r['false_alarms'])
            left = 0
            y = len(cities) - 1 - i
            for k, nm, col, al in parts:
                share = vals[k] / r['n']
                a.barh(y, share, left=left, color=col, height=.62, lw=0, alpha=al,
                       label=nm if i == 0 and a is axs[2] else None)
                left += share
            a.text(1.02, y, f"{r['right'] / r['n']:.0%}", fontsize=7.5, va='center',
                   fontweight='bold' if c == 'all four' else 'normal')
        a.set_yticks(range(len(cities))); a.set_yticklabels([c if c != 'all four' else 'All four' for c in cities][::-1],
                                                           fontsize=7.5)
        a.set_xlim(0, 1); a.set_xticks([0, .5, 1]); a.set_xticklabels(['0', '50%', '100%'])
        a.set_xlabel('share of held-out days', fontsize=8)
        a.spines['left'].set_visible(False); a.tick_params(axis='y', length=0)
    axs[3].set_yticklabels([])
    axs[2].legend(fontsize=6.5, frameon=False, ncol=2, loc='upper center', bbox_to_anchor=(1.05, -.32),
                  handlelength=1, columnspacing=1)
    save(fig, 'fig3-results', svg=False)



# ---------------------------------------------------------------- figure 4: conformal intervals
CONFORMAL_METHODS = [  # (key, label, conformal?)
    ('split', 'Split conformal', True),
    ('cqr', 'Conformalized quantile regression', True),
    ('aci_g0.01', 'Adaptive conformal (ACI)', True),
    ('ewa_aci', 'ACI, ensemble of step sizes', True),
    ('normalized', 'Normalized by recent volatility', True),
    ('mondrian', 'Mondrian: calibrated per season', True),
    ('gaussian', 'Gaussian errors (not conformal)', False),
]


def fig_conformal():
    """90% intervals for hourly PM2.5, 24 h ahead: coverage and width, smog season against the rest of the year.

    Reads docs/conformal-intervals.csv, the pooled scores copied from the research repository's
    results/interval_metrics_pooled.csv and results/mondrian_metrics.csv.
    """
    import csv
    rows = list(csv.DictReader(open(ROOT / 'docs' / 'conformal-intervals.csv', encoding='utf-8')))
    get = {(r['method'], int(r['horizon']), r['regime']): r for r in rows}
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.1), gridspec_kw=dict(width_ratios=[1.25, 1]))
    fig.subplots_adjust(left=.25, right=.98, bottom=.2, top=.82, wspace=.08)
    for k, (a, t) in enumerate(zip(axs, ['Coverage of a 90% interval, 24 h ahead', 'Mean interval width'])):
        x0 = .008 if k == 0 else a.get_position().x0 - .02
        fig.text(x0, .94, 'ab'[k], fontsize=11, fontweight='bold', va='center')
        fig.text(x0 + .02, .94, t, fontsize=9, va='center')
        for sp in ['top', 'right']:
            a.spines[sp].set_visible(False)
        a.tick_params(labelsize=7.5)
    ys = np.arange(len(CONFORMAL_METHODS))[::-1]
    for (key, lab, conf), y in zip(CONFORMAL_METHODS, ys):
        c = UPDATE if conf else '#9aa3ad'
        o, sm = get[key, 24, 'other'], get[key, 24, 'smog']
        for a, f in [(axs[0], 'coverage'), (axs[1], 'mean_width_ugm3')]:
            v0, v1 = float(o[f]), float(sm[f])
            a.plot([v0, v1], [y, y], color=LINE, lw=1.2, zorder=1)
            a.scatter([v0], [y], s=26, fc='white', ec=c, lw=1.2, zorder=3)
            a.scatter([v1], [y], s=26, color=LEVEL_RGB[3] if conf else '#9aa3ad', zorder=3)
    axs[0].axvline(.9, color=INK, lw=.8, ls=(0, (2, 2)))
    axs[0].text(.902, ys[0] + .55, 'promised 90%', fontsize=7, color=MUTED, va='bottom')
    axs[0].set_xlim(.7, .95); axs[0].set_xlabel('share of outcomes inside the interval', fontsize=8)
    axs[0].set_yticks(ys); axs[0].set_yticklabels([m[1] for m in CONFORMAL_METHODS], fontsize=7.5)
    axs[0].set_ylim(-.6, len(ys) - .2)
    axs[1].set_yticks([]); axs[1].spines['left'].set_visible(False); axs[1].set_ylim(-.6, len(ys) - .2)
    axs[1].set_xlim(80, 330); axs[1].set_xlabel('µg/m³ (narrower is more useful)', fontsize=8)
    axs[1].scatter([], [], s=26, fc='white', ec=UPDATE, lw=1.2, label='rest of year, Feb–Oct')
    axs[1].scatter([], [], s=26, color=LEVEL_RGB[3], label='smog season, Nov–Jan')
    axs[1].legend(fontsize=7, frameon=False, loc='lower right', handletextpad=.2, borderaxespad=0)
    save(fig, 'fig4-conformal', svg=False)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    fig_overview()
    fig_model()
    fig_results()
    fig_conformal()
