"""Compare onset alerts on identical rows. Run python -m pipeline.onset --help."""
import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from datetime import datetime
from itertools import groupby
from operator import attrgetter
from statistics import quantiles

from pipeline.paired import PKT, read_pairs, timestamp

ARCHIVE_SPLIT = datetime(2024, 1, 1, 8, tzinfo=PKT)
BUDGETS = (1, 5, 10)


def score(rows, limit, alert):
    events = hits = false = 0
    for r in rows:
        event = r.target > limit
        events += event
        if alert(r):
            hits += event
            false += not event
    return dict(n=len(rows), events=events, hits=hits, missed=events-hits, false=false,
                correct_negative=len(rows)-events-false)


def boundaries(negatives, field):
    # A strict cut at the next negative score admits all higher scores, never part of a tie.
    result, used = {}, 0
    ordered = sorted((rank_value(r, field) for r in negatives), reverse=True)
    for value, tied in groupby(ordered):
        result[used] = value
        used += sum(1 for _ in tied)
    # All inputs are non-negative. A negative cutoff represents alerting on every issue.
    result[used] = -1
    return result


def thresholds(earlier, limit, percent=5, *, count=None):
    """Only earlier non-events contribute to either cutoff."""
    negatives = [r for r in earlier if r.target <= limit]
    if not negatives:
        return None
    p = boundaries(negatives, "probability")
    x = boundaries(negatives, "prior")
    cap = count if count is not None else len(negatives)*percent//100
    budget = max(n for n in p.keys() & x.keys() if n <= cap)
    return dict(non_events=len(negatives), cap=cap, used=budget, probability=p[budget], prior=x[budget])


def rank_value(r, field):
    # Treat floating-point noise from hourly averaging as ties. Event labels remain unrounded.
    return round(r.prior, 9) if field == "prior" else r.probability


def decisions(r, cuts):
    return r.probability > cuts["probability"], rank_value(r, "prior") > cuts["prior"]


def paired(rows, limit, cuts):
    if cuts is None:
        return None
    calls = Counter((r.target > limit, *decisions(r, cuts)) for r in rows)
    return dict(
        probability=score(rows, limit, lambda r: r.probability > cuts["probability"]),
        prior=score(rows, limit, lambda r: rank_value(r, "prior") > cuts["prior"]),
        probability_only_hits=calls[True, True, False], prior_only_hits=calls[True, False, True],
        probability_only_false=calls[False, True, False], prior_only_false=calls[False, False, True])


def split_rows(rows, split):
    early, later, immature = [], [], 0
    for r in rows:
        if r.issued >= split:
            later.append(r)
        elif r.available <= split:
            early.append(r)
        else:
            immature += 1
    return early, later, immature


def blocks(rows, limit, cuts, split, days, draws=2000):
    """Fixed non-overlapping calendar blocks. Pair both rules and every site in each draw."""
    totals = defaultdict(lambda: [0, 0, 0, 0])
    for r in rows:
        index = (r.issued - split).days // days
        event = r.target > limit
        p, x = decisions(r, cuts)
        totals[index][int(event)] += 1
        totals[index][2 + int(event)] += p - x
    if len(totals) < 2:
        return None
    size = max(totals) + 1
    if size > 5000:  # Avoid unbounded simulation work on implausibly long imported timelines.
        return None
    rng = random.Random(20261212 + days)
    changes = [[], []]
    # Multinomial counts for nonempty blocks. Empty calendar intervals contribute zero.
    for _ in range(draws):
        sums = [0, 0, 0, 0]
        for _ in range(size):
            item = totals.get(rng.randrange(size))
            if item:
                for k in range(4):
                    sums[k] += item[k]
        for k in (0, 1):
            if sums[k]:
                changes[k].append(100*sums[k+2]/sums[k])

    def interval(values):
        if len(values) < 2:
            return None
        q = quantiles(values, n=40, method="inclusive")
        return dict(valid=len(values), low=q[0], high=q[-1])

    return dict(blocks=size, occupied=len(totals), draws=draws, recall_pp=interval(changes[1]),
                false_positive_pp=interval(changes[0]))


def groups(rows, key):
    result = defaultdict(list)
    for r in rows:
        result[key(r)].append(r)
    return result


def trial(early, later, limit, percent):
    cuts = thresholds(early, limit, percent)
    return dict(cuts=cuts, development=paired(early, limit, cuts), later=paired(later, limit, cuts))


def evaluate(rows, limit, split=None):
    low = [r for r in rows if r.prior <= limit]
    high = [r for r in rows if r.prior > limit]
    default = lambda r: r.probability >= .5
    base = score(low, limit, default)
    out = dict(limit=limit, onset_at_50=base, continuation_at_50=score(high, limit, default),
               brier=sum((r.probability - (r.target > limit))**2 for r in low)/len(low) if low else None)
    matches = {}
    for name, percent in [('original_false_count', None)] + [(str(k)+'%', k) for k in BUDGETS]:
        cuts = thresholds(low, limit, percent, count=base["false"] if percent is None else None)
        matches[name] = dict(cuts=cuts, scores=paired(low, limit, cuts))
    out["descriptive_only"] = matches
    if split is None:
        return out

    early, later, immature = split_rows(low, split)
    frozen = dict(split=split.isoformat(), development_n=len(early), later_n=len(later),
                  immature=immature, later_at_50=score(later, limit, default))
    out["frozen"] = frozen
    if not later or not any(r.target <= limit for r in early):
        frozen["unavailable"] = "need earlier mature non-events and later prior-low rows"
        return out
    frozen["budgets"] = {str(k)+'%': trial(early, later, limit, k) for k in BUDGETS}
    main = frozen["budgets"]["5%"]["cuts"]
    by_site = groups(later, attrgetter("site"))
    past_sites = groups(early, attrgetter("site"))
    frozen["by_site"] = {site: paired(group, limit, main) for site, group in by_site.items()}
    frozen["site_specific"] = {site: trial(past_sites[site], group, limit, 5) for site, group in by_site.items()}
    years = groups(later, lambda r: r.issued.astimezone(split.tzinfo).year)
    frozen["by_year"] = {str(year): paired(group, limit, main) for year, group in years.items()}
    frozen["blocks"] = {str(d): blocks(later, limit, main, split, d) for d in (7, 28, 56)}
    return out


def audit_cases(rows, excluded, limit, split, report):
    """Report one-based input record numbers without copying readings into the audit."""
    cuts = report.get("frozen", {}).get("budgets", {}).get("5%", {}).get("cuts")
    cases = list(excluded)
    for r in rows:
        event = r.target > limit
        alert = r.probability >= .5
        case = dict(record=r.record, prior="high" if r.prior > limit else "low",
                    default=("hit" if alert else "miss") if event else ("false_alarm" if alert else "correct_negative"),
                    filled_input=r.filled)
        if split and r.prior <= limit:
            case["period"] = "later" if r.issued >= split else "development" if r.available <= split else "immature"
            if cuts and case["period"] == "later":
                p, pm = decisions(r, cuts)
                case.update(frozen_p_alert=p, frozen_pm_alert=pm)
        cases.append(case)
    return sorted(cases, key=lambda c: c["record"])


def record(s):
    return f"{s['hits']}/{s['events']} hits, {s['false']}/{s['n']-s['events']} false"


def comparison(name, scores, cuts=None):
    if scores is None:
        print(name, "unavailable (no mature non-events)")
        return
    if cuts:
        print(f"{name}  {cuts['used']} matched false alarms (cap {cuts['cap']} of {cuts['non_events']} non-events)"
              f"  p > {cuts['probability']}  prior > {cuts['prior']}")
    print(f"  {name}  P {record(scores['probability'])}  |  PM {record(scores['prior'])}")


def display(report):
    print(report["source"], "|", "filled inputs allowed" if report["allow_filled"] else "complete inputs only")
    print("Audit", json.dumps(report["audit"], sort_keys=True))
    print(f"Event above {report['limit']} ug/m3. P = probability, PM = previous 24 h mean.")
    print("Original p >= 0.5, onset:", record(report["onset_at_50"]))
    print("Original p >= 0.5, continuation:", record(report["continuation_at_50"]))
    if report["brier"] is not None:
        print("Onset Brier loss", round(report["brier"], 5))
    print("\nDescriptive only - full sample, equal false alarm counts")
    for name, item in report["descriptive_only"].items():
        label = "50% rule's budget" if name == "original_false_count" else name
        comparison(label, item["scores"], item["cuts"])
    f = report.get("frozen")
    if not f:
        print("\nNo chronological comparison requested. Supply --split to freeze earlier cutoffs.")
        return
    print(f"\nFreeze {f['split']}  development {f['development_n']}  immature {f['immature']}  later {f['later_n']}")
    if "unavailable" in f:
        print(f["unavailable"])
        return
    print("Later original p >= 0.5:", record(f["later_at_50"]))
    print("Development budgets and cutoffs, then actual later results")
    for name, item in f["budgets"].items():
        comparison(name, item["later"], item["cuts"])
    primary = f["budgets"]["5%"]
    comparison("5% development", primary["development"])
    later = primary["later"]
    print(f"5% later, hits unique to each rule: P {later['probability_only_hits']}, PM {later['prior_only_hits']}")
    print("\nLater subsets with pooled 5% development cuts")
    for key in ("by_site", "by_year"):
        for name, item in f[key].items():
            comparison(name, item)
    print("\nLater with site-specific 5% development cuts")
    for name, item in f["site_specific"].items():
        comparison(name, item["later"], item["cuts"])
    print("\nPaired calendar blocks, P minus PM, middle 95% (percentage points)")
    for days, item in f["blocks"].items():
        if not item:
            print(days, "days: need two occupied blocks and at most 5000 calendar blocks")
            continue
        def bounds(v):
            return f"{v['low']:+.2f} to {v['high']:+.2f} ({v['valid']} draws)" if v else "unavailable"
        print(f"{days} days ({item['occupied']}/{item['blocks']} occupied): recall",
              bounds(item["recall_pp"]), "FPR", bounds(item["false_positive_pp"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", help="local UTF-8 paired readings, otherwise use the frozen archive")
    parser.add_argument("--split", help="first later issue instant, e.g. 2024-01-01T08:00+05:00")
    parser.add_argument("--limit", type=float, default=75, help="event threshold in ug/m3 for CSV only")
    parser.add_argument("--complete", action="store_true", help="exclude filled PM inputs from the archive")
    parser.add_argument("--allow-filled", action="store_true", help="allow flagged CSV inputs, never filled targets")
    parser.add_argument("--json", action="store_true", help="emit aggregate JSON instead of text")
    parser.add_argument("--cases", action="store_true", help="include record numbers, exclusions and calls for CSV rows")
    args = parser.parse_args()
    if args.csv is None and (args.split is not None or args.allow_filled or args.limit != 75 or args.cases):
        parser.error("--split, --cases, --allow-filled and a changed --limit require --csv")
    if args.csv is not None and args.complete:
        parser.error("CSV already excludes filled inputs by default. Omit --complete.")
    if not 0 < args.limit < float("inf"):
        parser.error("--limit must be finite and positive")
    try:
        split = ARCHIVE_SPLIT if args.csv is None else timestamp(args.split) if args.split is not None else None
        excluded = [] if args.cases else None
        allow_filled = not args.complete if args.csv is None else args.allow_filled
        rows, audit = read_pairs(args.csv, allow_filled, excluded)
        report = dict(source="Archive" if args.csv is None else "Local CSV", allow_filled=allow_filled,
                      audit=audit, **evaluate(rows, args.limit, split))
        if args.cases:
            report["cases"] = audit_cases(rows, excluded, args.limit, split, report)
    except ValueError as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False))
    else:
        display(report)
        if args.cases:
            print("\nInput record audit (first data record = 1)")
            for item in report["cases"]:
                print(" ".join(f"{key}={value}" for key, value in item.items()))
    if not rows or "unavailable" in report.get("frozen", {}):
        print("Insufficient eligible data. Check the audit and split.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
