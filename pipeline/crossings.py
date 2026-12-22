"""Replay the archived 24 h calls. Run python pipeline/crossings.py from the repo root."""
import json
import math
from collections import Counter
from pathlib import Path

LIBRARY = Path(__file__).resolve().parents[1] / "public/full/alert-library"
CITIES = ("Lahore", "Karachi", "Islamabad", "Peshawar")


def issues():
    index = json.loads((LIBRARY / "index.json").read_text())
    seen = set()
    for series in index["series"]:
        if series["horizon"] != 24:
            continue
        # Both Islamabad feeds count towards one city. Do not overwrite overlaps.
        city = series["city"].capitalize()
        for row in json.loads((LIBRARY / series["file"]).read_text()):
            key = city, row["date"]
            if city not in CITIES or key in seen:
                raise ValueError(f"Unexpected or repeated city-issue: {key}")
            seen.add(key)
            yield city, row


def eligible(rows, complete=False):
    """Apply the same outcome and optional predictor exclusions at every cutoff."""
    for row in rows:
        if row["estimated"] or row["mean"] is None or (complete and row["input_estimated"]):
            continue
        if not 0 <= row["p"] <= 1 or not all(math.isfinite(row[k]) for k in ("past", "mean")):
            raise ValueError("Invalid probability or PM mean")
        yield row


def score(rows, complete=False):
    """Count by prior state, event and call using unrounded library values."""
    counts = Counter()
    for row in eligible(rows, complete):
        counts[row["past"] > 75, row["mean"] > 75, row["p"] >= .5] += 1
    return counts


def summary(counts, prior=None):
    """Return N, hits, events, false alarms, correct calls and correct persistence calls."""
    cells = [(a, y, call, n) for (a, y, call), n in counts.items() if prior is None or a == prior]
    return (sum(n for a, y, call, n in cells),
            sum(n for a, y, call, n in cells if y and call),
            sum(n for a, y, call, n in cells if y),
            sum(n for a, y, call, n in cells if call and not y),
            sum(n for a, y, call, n in cells if call == y),
            sum(n for a, y, call, n in cells if a == y))


def table(rows, complete=False):
    print("| City | Issues | New hits/events | New false alarms | Continued hits/events | Continued false alarms | Model right | Persistence right |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for city in (*CITIES, "All four"):
        counts = score((r for c, r in rows if c == city or city == "All four"), complete)
        n, _, _, _, right, repeat = summary(counts)
        _, hits, events, false, _, _ = summary(counts, False)
        _, kept, ongoing, stale, _, _ = summary(counts, True)
        print(f"| {city} | {n:,} | {hits}/{events} | {false} | {kept}/{ongoing} | {stale} | {right:,} | {repeat:,} |")


if __name__ == "__main__":
    rows = list(issues())
    print(f"{len(rows):,} archived 24 h issues\n\nUnfilled targets\n")
    table(rows)
    print("\nUnfilled targets and complete PM predictors\n")
    table(rows, complete=True)
