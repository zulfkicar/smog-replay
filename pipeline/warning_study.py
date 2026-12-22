"""Descriptive replay only. From the repo root: python -m pipeline.warning_study"""
import argparse
import csv
import sys
from itertools import groupby
from math import inf
from statistics import mean
from typing import NamedTuple

from pipeline.crossings import eligible, issues


class Point(NamedTuple):
    cutoff: float
    new: int
    continued: int
    false_low: int
    false_high: int

    @property
    def false(self):
        return self.false_low + self.false_high


def sweep(rows):
    """Every attainable set of alerts under p >= cutoff, including no alerts."""
    if not rows:
        raise ValueError("No eligible forecasts")
    yield Point(inf, 0, 0, 0, 0)
    new = continued = low = high = 0
    probability = lambda r: r["p"]
    ordered = sorted(rows, key=probability, reverse=True)
    for p, tied in groupby(ordered, key=probability):
        for r in tied:
            above = r["past"] > 75
            if r["mean"] > 75:
                continued += above
                new += not above
            else:
                high += above
                low += not above
        yield Point(p, new, continued, low, high)


def at(curve, cutoff):
    return next(point for point in reversed(curve) if point.cutoff >= cutoff)


def budget_edges(curve, budget):
    """Return all exact matches or the two points bracketing an indivisible tie."""
    if not 0 <= budget <= curve[-1].false:
        raise ValueError("False alarm budget outside the curve")
    exact = [point for point in curve if point.false == budget]
    if exact:
        return exact
    over = next(i for i, point in enumerate(curve) if point.false > budget)
    return curve[over-1:over+1]


class Band(NamedTuple):
    n: int
    events: int
    forecast: float
    observed: float
    brier: float


def metrics(rows):
    if not rows:
        return None
    events = sum(r["mean"] > 75 for r in rows)
    loss = mean((r["p"] - (r["mean"] > 75))**2 for r in rows)
    return Band(len(rows), events, mean(r["p"] for r in rows), events / len(rows), loss)


def calibration(rows):
    """Group on information known at issue, retaining non-events in each bin."""
    for above in (False, True):
        group = [r for r in rows if (r["past"] > 75) == above]
        bins = [[] for _ in range(5)]
        for r in group:
            bins[min(4, int(5 * r["p"]))].append(r)
        yield metrics(group), [metrics(b) for b in bins]


def describe(rows):
    curve = list(sweep(rows))
    total = curve[-1]
    budget = total.false_high  # persistence alerts on every prior-high row
    print("| Cutoff | New hits | Continued hits | All hits | False if prior low | False if prior high | All false |")
    print("|---|---:|---:|---:|---:|---:|---:|")

    def line(label, pt):
        print(f"| {label} | {pt.new} | {pt.continued} | {pt.new + pt.continued} | "
              f"{pt.false_low} | {pt.false_high} | {pt.false} |")

    for k in range(10, 100, 10):
        line(f"{k}%", at(curve, k / 100))
    line("Persistence", Point(inf, 0, total.continued, 0, budget))
    for pt in budget_edges(curve, budget):
        label = "Exact" if pt.false == budget else "Below" if pt.false < budget else "Above"
        line(f"{label} · {pt.cutoff!r}", pt)
    zero = [pt for pt in curve if pt.false_low == 0]
    line(f"Zero false when prior ≤75 · {zero[-1].cutoff!r}", zero[-1])
    print()
    print("| Prior mean | Forecast band | Events / forecasts | Mean forecast | Observed | Brier |")
    print("|---|---|---:|---:|---:|---:|")
    for name, (overall, bins) in zip(("≤75", ">75"), calibration(rows)):
        for i, m in enumerate(bins + [overall]):
            band = f"{20*i}–{20*i+20}%" if i < 5 else "All"
            if m is None:
                print(f"| {name} | {band} | 0 / 0 | — | — | — |")
            else:
                print(f"| {name} | {band} | {m.events} / {m.n} | {m.forecast:.1%} | {m.observed:.1%} | {m.brier:.4f} |")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    opts = parser.add_mutually_exclusive_group()
    opts.add_argument("--curve", action="store_true", help="write every operating point to stdout as CSV")
    opts.add_argument("--figure", action="store_true", help="also render the main figure with Matplotlib")
    args = parser.parse_args()
    rows = [r for _, r in issues()]
    if args.curve:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(("sample", *Point._fields))
    for complete, name in ((False, "Unfilled targets"), (True, "Complete PM inputs")):
        sample = list(eligible(rows, complete))
        if args.curve:
            writer.writerows((name, *point) for point in sweep(sample))
            continue
        print(f"### {name} ({len(sample):,})\n")
        describe(sample)
        print()
        if args.figure and not complete:
            from pipeline.warning_figure import draw
            draw(list(sweep(sample)), list(calibration(sample)))


if __name__ == "__main__":
    main()
