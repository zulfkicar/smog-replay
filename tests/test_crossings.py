"""Run from the repository root with python -m unittest discover -s tests."""
import json
import unittest
from contextlib import redirect_stdout
from io import StringIO

from pipeline.crossings import LIBRARY, issues, score, summary, table


class CrossingsTest(unittest.TestCase):
    def test_boundaries_and_missingness(self):
        row = dict(past=75, mean=75.01, p=.5, estimated=False, input_estimated=False)
        rows = [row, dict(row, past=75.01, mean=75, p=.49999),
                dict(row, estimated=True), dict(row, mean=None), dict(row, input_estimated=True)]
        self.assertEqual(score(rows), {(False, True, True): 2, (True, False, False): 1})
        self.assertEqual(score(rows, complete=True), {(False, True, True): 1, (True, False, False): 1})

    def test_replay(self):
        rows = [r for city, r in issues()]
        self.assertEqual(len(rows), 2785)
        # N, hits, events, false alarms, model right, persistence right
        main = score(rows)
        self.assertEqual(summary(main, False), (1339, 47, 112, 59, 1215, 1227))
        self.assertEqual(summary(main, True), (757, 606, 643, 84, 636, 643))
        complete = score(rows, complete=True)
        self.assertEqual(summary(complete, False), (842, 32, 67, 29, 778, 775))
        self.assertEqual(summary(complete, True), (427, 342, 364, 47, 358, 364))

    def test_documented_city_tables(self):
        rows = list(issues())
        results = (LIBRARY.parents[2] / "docs/RESULTS.md").read_text(encoding="utf-8")
        for complete in (False, True):
            with redirect_stdout(StringIO()) as output:
                table(rows, complete)
            self.assertIn(output.getvalue(), results)

    def test_site_agrees_by_city_and_issue_date(self):
        site = {}
        for year in range(2021, 2026):
            archive = json.loads((LIBRARY.parent / f"archive-{year}.json").read_text(encoding="utf-8"))
            for city, horizons in archive["chance"].items():
                for date, record in horizons["24"].items():
                    site[city, date] = record
        for city, row in issues():
            p, event, mean, source = site.pop((city, row["date"]))
            self.assertEqual(source, "paper")
            self.assertEqual(p, round(row["p"], 4))
            self.assertEqual(p >= .5, row["p"] >= .5)
            if row["estimated"] or row["mean"] is None:
                self.assertEqual((event, mean), (None, None))
            else:
                self.assertEqual((event, mean), (int(row["mean"] > 75), round(row["mean"], 1)))
        self.assertFalse(site)
