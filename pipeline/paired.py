"""Read paired 24-hour PM2.5 windows locally. No network or output files."""
import csv
import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pipeline.crossings import issues

PKT = timezone(timedelta(hours=5))
DAY = timedelta(days=1)
HEADER = ("site", "issued_at", "prior_end", "inputs_available_at", "target_start",
          "target_available_at", "prior_mean", "probability", "target_mean",
          "input_estimated", "target_estimated")


@dataclass(frozen=True)
class Pair:
    site: str
    issued: datetime
    available: datetime
    prior: float
    probability: float
    target: float
    filled: bool
    record: int = 0


def timestamp(value):
    """Require an explicit offset and keep the instant, independent of the host timezone."""
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?(Z|[+-]\d\d:[0-5]\d)", value):
        raise ValueError("use ISO timestamps with a UTC offset")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise ValueError("invalid timestamp") from None


def numeric(value, name):
    if not value:
        return None
    try:
        number = float(value)
    except ValueError:
        raise ValueError(f"invalid {name}") from None
    if not math.isfinite(number) or number < 0 or (name == "probability" and number > 1):
        raise ValueError(f"out-of-range {name}")
    return number


def _record(row):
    if len(row) != len(HEADER):
        raise ValueError("wrong column count")
    r = dict(zip(HEADER, (value.strip() for value in row)))
    site = r["site"]
    if not site or not site.isprintable() or len(site) > 80:
        raise ValueError("use a short printable site code")
    issue, prior_end, inputs, start = (timestamp(r[k]) for k in HEADER[1:5])
    if not prior_end <= inputs <= issue <= start:
        raise ValueError("require prior_end <= inputs_available_at <= issued_at <= target_start")
    available = timestamp(r["target_available_at"]) if r["target_available_at"] else None
    if available is not None and available - start < DAY:
        raise ValueError("target_available_at precedes the end of the 24-hour target")
    prior, p, target = (numeric(r[k], k) for k in HEADER[6:9])
    if target is not None and available is None:
        raise ValueError("record target_available_at for a supplied target")
    if any(r[k] not in ("0", "1") for k in HEADER[9:]):
        raise ValueError("estimate flags must be 0 or 1")
    return (site, issue, available, prior, p, target, r["input_estimated"] == "1",
            r["target_estimated"] == "1")


def _csv_rows(stream):
    reader = csv.reader(stream, strict=True)
    if tuple(next(reader, ())) != HEADER:
        raise ValueError("expected CSV header: " + ",".join(HEADER))
    for row in reader:
        try:
            yield _record(row)
        except ValueError as exc:
            raise ValueError(f"CSV line {reader.line_num}: {exc}") from None


def _archive_rows():
    for site, r in issues():
        issue = datetime.fromisoformat(r["date"] + "T08:00:00+05:00")
        yield (site, issue, issue + timedelta(hours=25), r["past"], r["p"], r["mean"],
               r["input_estimated"], r["estimated"])


def audit(records, allow_filled=False, cases=None):
    """Count each excluded record once. Duplicate keys are fatal, even on excluded rows."""
    counts = Counter()
    seen, pairs = set(), []
    for site, issued, available, prior, p, target, filled, estimated in records:
        counts["rows"] += 1
        key = site, issued
        if key in seen:
            raise ValueError(f"record {counts['rows']}: duplicate site and issue instant")
        seen.add(key)
        reason = next((label for flag, label in (
            (estimated, "estimated_target"), (target is None, "missing_target"),
            (prior is None, "missing_prior"), (p is None, "missing_probability"),
            (filled and not allow_filled, "excluded_filled_input")) if flag), None)
        if reason:
            counts[reason] += 1
            if cases is not None:
                cases.append(dict(record=counts["rows"], excluded=reason))
        else:
            pairs.append(Pair(site, issued, available, prior, p, target, filled, counts["rows"]))
    counts["eligible"] = len(pairs)
    counts["included_filled_input"] = sum(r.filled for r in pairs)
    return sorted(pairs, key=lambda r: (r.issued, r.site)), dict(counts)


def read_pairs(path=None, allow_filled=False, cases=None):
    if path is None:
        return audit(_archive_rows(), allow_filled, cases)
    if str(path).startswith(("//", "\\\\")) or "://" in str(path):
        raise ValueError("use a local CSV file")
    try:
        file = Path(path)
        if not file.is_file():
            raise ValueError("expected a local CSV file")
        with file.open(encoding="utf-8-sig", newline="") as stream:
            return audit(_csv_rows(stream), allow_filled, cases)
    except (OSError, csv.Error, UnicodeError):
        raise ValueError("cannot read file as UTF-8 CSV") from None
