"""Regression checks for the local paired import and the two comparison designs."""
import csv
import json
import subprocess
import sys
import unittest
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from pipeline.onset import ARCHIVE_SPLIT, blocks, evaluate, split_rows, thresholds
from pipeline.paired import HEADER, read_pairs, timestamp

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples/paired.csv"


def cli(*args):
    return subprocess.run([sys.executable, "-B", "-E", "-S", "-m", "pipeline.onset", *map(str, args)],
                          cwd=ROOT, capture_output=True, text=True, timeout=15)


class OnsetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.audit = read_pairs(allow_filled=True)
        cls.report = evaluate(cls.rows, 75, ARCHIVE_SPLIT)

    def test_chronology_vs_direct_raw_file_oracle(self):
        # Bypass both archive adapters and reconstruct the development negative order statistics.
        early, late = [], []
        for f in (ROOT / "public/full/alert-library").glob("*-24.json"):
            for r in json.loads(f.read_text()):
                if r["estimated"] or r["mean"] is None or r["past"] > 75:
                    continue
                if r["date"] < "2023-12-31":
                    early.append(r)
                elif r["date"] >= "2024-01-01":
                    late.append(r)
        self.assertEqual((len(early), len(late)), (808, 531))
        negatives = [r for r in early if r["mean"] <= 75]
        for k in [1, 5, 10]:
            pair = self.report["frozen"]["budgets"][f"{k}%"]
            cap = len(negatives)*k//100
            for field, key in [("p", "probability"), ("past", "prior")]:
                boundary = sorted((r[field] for r in negatives), reverse=True)[cap]
                self.assertAlmostEqual(pair["cuts"][key], boundary)
                for part, rows in [("development", early), ("later", late)]:
                    calls = [r for r in rows if r[field] > boundary]
                    counts = pair[part][key]
                    self.assertEqual(counts["hits"], sum(r["mean"] > 75 for r in calls))
                    self.assertEqual(counts["false"], sum(r["mean"] <= 75 for r in calls))
        self.assertEqual(self.audit["eligible"], 2096)

    def test_later_changes_cannot_change_a_frozen_cutoff(self):
        changed = [replace(r, target=0, probability=1, prior=0) if r.issued >= ARCHIVE_SPLIT else r
                   for r in self.rows]
        altered = evaluate(changed, 75, ARCHIVE_SPLIT)
        for k, v in self.report["frozen"]["budgets"].items():
            self.assertEqual(v["cuts"], altered["frozen"]["budgets"][k]["cuts"])
            self.assertEqual(v["development"], altered["frozen"]["budgets"][k]["development"])
            self.assertNotEqual(v["later"], altered["frozen"]["budgets"][k]["later"])

    def test_ties_and_complete_input_sensitivity(self):
        d = self.report["descriptive_only"]
        self.assertEqual((d["10%"]["cuts"]["cap"], d["10%"]["cuts"]["used"]), (122, 121))
        for entry in d.values():
            for key in ("prior", "probability"):
                self.assertEqual(entry["scores"][key]["false"], entry["cuts"]["used"])
        r = self.rows[0]
        negatives = [replace(r, prior=20, target=50, probability=p) for p in (.5, .6)]
        self.assertEqual(thresholds(negatives, 75, count=1)["used"], 0)
        self.assertIsNone(thresholds([], 75))
        complete, audit = read_pairs()
        self.assertEqual(audit["excluded_filled_input"], 827)
        later = evaluate(complete, 75, ARCHIVE_SPLIT)["frozen"]["budgets"]["5%"]["later"]
        self.assertEqual([(later[k]["hits"], later[k]["false"]) for k in ("probability", "prior")],
                         [(9, 9), (8, 17)])

    def test_paired_blocks_keep_sites_and_time_together(self):
        frozen = self.report["frozen"]
        self.assertEqual(sum(r["prior"]["n"] for r in frozen["by_site"].values()), 531)
        self.assertEqual(frozen["blocks"]["28"]["occupied"], 26)
        self.assertEqual(frozen["blocks"]["7"]["blocks"], 104)
        r = self.rows[0]
        # Two sites with equal and opposite contributions in each period.
        pairs = [replace(r, site=str(site), issued=ARCHIVE_SPLIT + timedelta(days=d),
                         prior=20 if site else 70, probability=site, target=y)
                 for d in (1, 15) for site in (0, 1) for y in (30, 80)]
        cuts = dict(probability=.5, prior=50)
        item = blocks(pairs, 75, cuts, ARCHIVE_SPLIT, 7, draws=100)
        self.assertEqual((item["blocks"], item["occupied"]), (3, 2))
        for k in ("recall_pp", "false_positive_pp"):
            self.assertEqual((item[k]["low"], item[k]["high"]), (0, 0))
        self.assertIsNone(blocks(pairs, 75, cuts, ARCHIVE_SPLIT, 28))

    def test_example_and_immature_label(self):
        result = cli("--csv", SAMPLE, "--limit", 35, "--split", "2024-02-01T08:00Z", "--cases", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["audit"]["eligible"], 35)
        self.assertEqual(report["cases"][30]["period"], "immature")
        self.assertEqual(report["cases"][35]["default"], "false_alarm")  # equality at both limits
        self.assertEqual(report["frozen"]["budgets"]["5%"]["cuts"],
                         dict(non_events=20, cap=1, used=1, probability=.58, prior=32))
        self.assertEqual(len([c for c in report["cases"] if "excluded" in c]), 5)
        self.assertEqual(read_pairs(SAMPLE, allow_filled=True)[1]["eligible"], 36)
        early, _, expired = split_rows(read_pairs(SAMPLE)[0], timestamp("2024-02-01T09:00Z"))
        self.assertEqual(expired, 1)  # 31 Jan now available, 1 Feb now immature
        self.assertEqual(early[-1].record, 31)

    def test_external_csv_rejects_leakage_and_recovers(self):
        with TemporaryDirectory(dir=ROOT) as tmp:
            path = Path(tmp) / "input.csv"
            row = ["independent", "2025-06-07T07:30+02:00", "2025-06-07T05:00Z", "2025-06-07T05:10Z",
                   "2025-06-07T05:30Z", "2025-06-08T05:30Z", "18", ".5", "21", "0", "0"]

            def write(*records):
                with path.open("w", encoding="utf-8-sig", newline="") as stream:
                    csv.writer(stream).writerows([HEADER, *records])

            for index, bad in [(1, "2025-06-07T05:30"), (2, "2025-06-07T05:31Z"),
                               (3, "2025-06-07T06:00Z"), (4, "2025-06-07T05:29Z"),
                               (5, "2025-06-08T05:29Z"), (5, ""), (6, "-1"), (7, "1.1"),
                               (7, "nan"), (8, "inf"), (9, ""), (10, "maybe")]:
                broken = list(row)
                broken[index] = bad
                write(broken)
                with self.subTest(index=index, bad=bad), self.assertRaisesRegex(ValueError, "line 2"):
                    read_pairs(path)
            write(row, [row[0], "2025-06-07T05:30Z", *row[2:]])
            failure = cli("--csv", path)
            self.assertEqual(failure.returncode, 2)
            self.assertIn("duplicate", failure.stderr)
            self.assertNotIn("independent", failure.stderr)
            write(row)
            ok = cli("--csv", path, "--json", "--limit", "20")
            self.assertEqual(ok.returncode, 0)
            self.assertEqual(json.loads(ok.stdout)["onset_at_50"]["hits"], 1)
            self.assertEqual(cli("--csv", path, "--split", "2025-06-07T00:00Z").returncode, 2)
            write(row[:-1]+["1"])
            self.assertEqual(cli("--csv", path).returncode, 2)
            path.write_text("site,other\n", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "header"):
                read_pairs(path)
        with self.assertRaisesRegex(ValueError, "local CSV"):
            read_pairs("https://example.invalid/never-fetch")
