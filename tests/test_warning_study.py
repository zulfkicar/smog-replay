"""Independent direct counts, calibration checks and edge cases for the replay."""
from contextlib import redirect_stdout
from io import StringIO
import hashlib
from math import inf
import unittest

from pipeline.crossings import LIBRARY, eligible, issues
from pipeline.warning_study import Point, at, budget_edges, calibration, describe, sweep


def row(p, past=75, target=76):
    return dict(p=p, past=past, mean=target, estimated=False, input_estimated=False)


class WarningStudyTest(unittest.TestCase):
    def test_frozen_probabilities(self):
        # Pin the public inputs byte for byte.
        hashes = {
            "islamabad-24.json": "d938373003c4747c963c5fde1986a3226c12b987754c1fd75f4c9f7b7aed0af3",
            "islamabad_extension-24.json": "d9d4dbadd50d786a706528282e0a2fb40f7b75202667b65c54291e2f532ec6cf",
            "karachi-24.json": "aaed03c7f716e2a6ba6947eecc7259aa8fa4f545eba44706eac2b0da1c61c0bc",
            "lahore-24.json": "e17d7c18065138b2cfc3b5b9ea9b400f376db800d5975e26f65295cf94698a90",
            "peshawar-24.json": "cdf7c7871367f78350b27a61398ce6ea5d34b17bae1a165c5ec5a850087d3ab7",
        }
        self.assertEqual({p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in LIBRARY.glob("*-24.json")}, hashes)

    def test_tied_probabilities_stay_together(self):
        rows = [row(.5, 76, 75), row(.5, 75, 75), row(.5), row(1)]
        curve = list(sweep(rows))
        self.assertEqual(curve, [Point(inf, 0, 0, 0, 0), Point(1, 1, 0, 0, 0), Point(.5, 2, 0, 1, 1)])
        self.assertEqual(budget_edges(curve, 1), curve[1:])  # cannot match
        self.assertEqual(budget_edges(curve, 0), curve[:2])
        self.assertEqual(at(curve, .5), curve[-1])
        self.assertEqual(at(curve, 1), curve[1])
        with self.assertRaises(ValueError):
            budget_edges(curve, 3)

    def test_boundaries_and_empty_bins(self):
        low, high = calibration([row(p) for p in (0, .2, .4, .6, .8, 1)])
        self.assertEqual([b.n for b in low[1]], [1, 1, 1, 1, 2])
        self.assertEqual(high, (None, [None] * 5))
        with self.assertRaises(ValueError):
            list(sweep([]))
        for invalid in (row(-.01), row(1.1), row(float("nan")), row(.5, inf)):
            with self.assertRaises(ValueError):
                list(eligible([invalid]))

    def test_all_points_against_direct_counts(self):
        # Distinct issue sets, independent of the cumulative count implementation.
        archive = [r for _, r in issues() if not r["estimated"] and r["mean"] is not None]
        for complete in (False, True):
            sample = [r for r in archive if not (complete and r["input_estimated"])]
            groups = [[r["p"] for r in sample if (r["past"] > 75) == prior and (r["mean"] > 75) == event]
                      for event in (True, False) for prior in (False, True)]
            curve = list(sweep(sample))
            self.assertEqual([p.cutoff for p in curve], [inf] + sorted({r["p"] for r in sample}, reverse=True))
            for pt in curve:
                self.assertEqual(pt[1:], tuple(sum(p >= pt.cutoff for p in g) for g in groups))
            matches = budget_edges(curve, len(groups[3]))
            expected = ([(21, i, 19, 44) for i in range(333, 337)] if complete else
                        [(35, 599, 38, 76), (36, 599, 38, 76)])
            self.assertEqual([p[1:] for p in matches], expected)

    def test_calibration_and_report(self):
        rows = [r for _, r in issues()]
        report = (LIBRARY.parents[2] / "docs/WARNINGS.md").read_text(encoding="utf-8")
        for complete in (False, True):
            sample = list(eligible(rows, complete))
            for above, (overall, bins) in enumerate(calibration(sample)):
                group = [r for r in sample if (r["past"] > 75) == above]
                for i, m in enumerate(bins):
                    chosen = [r for r in group if i/5 <= r["p"] < (i+1)/5 or (i == 4 and r["p"] == 1)]
                    self.assertEqual(m.n, len(chosen))
                    self.assertAlmostEqual(m.forecast, sum(r["p"] for r in chosen)/m.n)
                    self.assertAlmostEqual(m.observed, sum(r["mean"] > 75 for r in chosen)/m.n)
                self.assertAlmostEqual(overall.brier, sum(b.brier*b.n for b in bins)/len(group))
            with redirect_stdout(StringIO()) as output:
                describe(sample)
            self.assertIn(output.getvalue(), report)

    def test_reported_examples_and_zero_budget(self):
        archive = {(city, r["date"]): r for city, r in issues()}
        for date, values in (("2021-01-06", (80, 63.3, 78.2)), ("2021-03-22", (72, 41.2, 55.1)),
                             ("2021-04-08", (36, 45.9, 76.4)), ("2024-12-29", (96, 146.8, 159.9))):
            r = archive["Lahore", date]
            self.assertFalse(r["estimated"])
            self.assertEqual((round(100*r["p"]), round(r["past"], 1), round(r["mean"], 1)), values)
        curve = list(sweep(list(eligible(archive.values()))))
        self.assertEqual({pt.new for pt in curve if pt.false_low == 0}, {0, 1, 2})
        self.assertEqual(at(curve, .5550091222598329).false, 115)
        self.assertEqual(archive["Karachi", "2023-12-21"]["p"], .5588186421089529)
        self.assertEqual(at(curve, .5588186421089529), Point(.5588186421089529, 36, 599, 38, 76))
