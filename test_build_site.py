"""Exercise the site builder in isolation so tests cannot replace published data."""
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent


class BuildSiteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "progress").mkdir()
        (self.root / "docs").mkdir()
        for path in (ROOT / "progress").iterdir():
            if path.suffix in (".py", ".csv"):
                shutil.copyfile(path, self.root / "progress" / path.name)

    def run_row(self, **changes):
        row = dict(gpu="NVIDIA H100 80GB HBM3", who="TEST", model="openbind0",
                   tokens=400, recycles=10, steps=200, samples=5, warm=True,
                   commit="candidate", flags="", ts="2026-12-28T10:00:00Z",
                   total_ms=1000, trunk_ms=500, diffusion_ms=300, confidence_ms=200)
        row.update(changes)
        return row

    def build(self, rows):
        log = self.root / "runs.jsonl"
        log.write_text("".join(json.dumps(row) + "\n" for row in rows))
        subprocess.run([sys.executable, str(self.root / "progress/build_site.py"),
                        "--from", str(log)], check=True, capture_output=True, text=True)
        return json.loads((self.root / "docs/data.json").read_text())["timings"]

    def test_invalid_selected_duration_preserves_site(self):
        base = self.run_row(commit="28175e1d", total_ms=2000)
        self.build([base, self.run_row()])
        dest = self.root / "docs/data.json"
        saved = dest.read_bytes()
        estimate = dict(base, model="ef2", samples=1)
        for stock, row in [
            (base, self.run_row(total_ms=True)),
            (dict(base, total_ms=0), self.run_row()),
            (dict(base, total_ms=-2000), self.run_row(total_ms=-1000)),
            (dict(estimate, total_ms=-1), self.run_row(model="ef2")),
            (dict(estimate, confidence_ms=True), self.run_row(model="ef2")),
            (dict(estimate, diffusion_ms=None), self.run_row(model="ef2")),
            (dict(estimate, diffusion_ms=4e307), self.run_row(model="ef2")),
            (base, self.run_row(total_ms=0.1)),
            (base, self.run_row(total_ms=10_000_000)),
        ]:
            with self.subTest(stock=stock, row=row):
                with self.assertRaises(subprocess.CalledProcessError) as err:
                    self.build([stock, row])
                self.assertIn("400 tokens", err.exception.stderr)
                self.assertEqual(dest.read_bytes(), saved)

    def test_only_selected_durations_are_checked(self):
        base = self.run_row(commit="28175e1d", total_ms=2000)
        old = self.run_row(total_ms=False, ts="2026-12-28T09:00:00Z")
        valid = self.run_row(trunk_ms=None, confidence_ms=0)
        for runs in ([base, old, valid], [valid, old, base]):
            self.assertEqual(self.build(runs)[0]["stages"], [None, 0.3, 0.0])

    def test_history_check_needs_no_log_and_preserves_the_page(self):
        self.build([self.run_row(commit="28175e1d"), self.run_row()])
        (self.root / "runs.jsonl").unlink()
        dest = self.root / "docs/data.json"
        data = json.loads(dest.read_text())

        def check(page, error=None, extra=()):
            dest.write_text(json.dumps(page, sort_keys=True))
            before = dest.read_bytes()
            proc = subprocess.run([sys.executable, str(self.root / "progress/build_site.py"),
                                   "--check-history", *extra], capture_output=True, text=True)
            self.assertEqual(dest.read_bytes(), before)
            if error:
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn(error, proc.stderr)
            else:
                self.assertEqual(proc.returncode, 0, proc.stderr)

        check(data)
        check(data, "--check-history", ["--from", "missing.jsonl"])
        check(dict(data, history=data["history"][1:]), "history differs")
        changed = [dict(data["warp"][0], source="edited"), *data["warp"][1:]]
        check(dict(data, warp=changed), "warp differs at row 1")
        if data.get("warp_merged"):
            check(dict(data, warp_merged=data["warp_merged"][:-1]), "warp_merged differs")
            (self.root / "progress/af3-ob0-speedup-toma.csv").unlink()
            check(data, "warp_merged differs")
            del data["warp_merged"]
            check(data)

    def test_preserves_sample_counts_with_matching_baselines(self):
        runs = [self.run_row(commit="28175e1d", samples=1, total_ms=2000),
                self.run_row(commit="28175e1d", samples=5, total_ms=6000),
                self.run_row(samples=1, total_ms=1000),
                self.run_row(samples=5, total_ms=2000)]
        for ordered in (runs, runs[::-1]):
            with self.subTest(reversed=ordered != runs):
                rows = self.build(ordered)
                self.assertEqual([r["samples"] for r in rows], [1, 5])
                self.assertEqual({r["samples"]: r["speedup"] for r in rows}, {1: 2, 5: 3})

    def test_toma_does_not_replace_a_regular_timing(self):
        stock = self.run_row(commit="28175e1d", total_ms=2000)
        regular = self.run_row(flags="--fp8 --approx=2")
        merged = self.run_row(flags="--fp8 --approx=2 --toma", total_ms=250, ts="2026-12-28T10:01:00Z")
        rows = self.build([stock, regular, merged])
        self.assertEqual([(r["flags"], r["speedup"]) for r in rows], [(regular["flags"], 2)])

    def test_latest_row_within_a_display_minute(self):
        stock = [self.run_row(commit="28175e1d", samples=s) for s in (1, 5)]
        older = self.run_row(commit="bbbbbbbb", samples=5, ts="2026-12-28T10:00:03Z")
        for commit, when in [("bbbbbbbb", "10:00:51"), ("aaaaaaaa", "10:00:51"),
                             ("bbbbbbbb", "10:00:03.5"), ("aaaaaaaa", "10:01:00")]:
            newer = self.run_row(commit=commit, samples=1, ts=f"2026-12-28T{when}Z")
            runs = stock + [older, newer]
            for ordered in (runs, runs[::-1]):
                with self.subTest(commit=commit, when=when, reversed=ordered != runs):
                    rows = self.build(ordered)
                    self.assertEqual([(r["samples"], r["time"]) for r in rows],
                                     [(5, "2026-12-28T10:00Z"), (1, f"2026-12-28T{when[:5]}Z")])

    def test_fractional_update_in_one_group(self):
        early = self.run_row(ts="2026-12-28T10:00:03Z", total_ms=1500)
        late = self.run_row(ts="2026-12-28T10:00:03.5Z", total_ms=1000)
        runs = [self.run_row(commit="28175e1d"), early, late]
        for ordered in (runs, runs[::-1]):
            self.assertEqual([r["seconds"] for r in self.build(ordered)], [1.0])

    def test_same_session_stock_precedes_newer_stock(self):
        same_session = self.run_row(commit="28175e1d", total_ms=2000)
        newer = self.run_row(commit="28175e1d", total_ms=3000, ts="2026-12-28T11:00:00Z")
        rows = self.build([same_session, newer, self.run_row()])
        self.assertEqual(rows[0]["stock"], 2)
        rows = self.build([newer, self.run_row()])
        self.assertEqual(rows[0]["stock"], 3)
        latest = dict(newer, ts="2026-12-28T11:00:00.5Z", total_ms=4000)
        self.assertEqual(self.build([newer, latest, self.run_row()])[0]["stock"], 4)

    def test_esmfold_estimate_keeps_actual_and_estimated_workloads(self):
        rows = self.build([
            self.run_row(model="ef2", commit="28175e1d", samples=1, total_ms=2000),
            self.run_row(model="ef2", samples=1),
            self.run_row(model="ef2", samples=5, total_ms=2000),
        ])
        self.assertEqual(len(rows), 2)
        by_samples = {r["samples"]: r for r in rows}
        self.assertFalse(by_samples[1]["estimated"])
        self.assertTrue(by_samples[5]["estimated"])
        self.assertEqual(by_samples[5]["stock"], 4)
        self.assertEqual(by_samples[5]["stock_stages"], [0.5, 1.5, 1])

    def test_checked_in_logs_reproduce_published_rows(self):
        published = json.loads((ROOT / "docs/data.json").read_text())["timings"]
        for path in sorted((ROOT / "benchmarks").glob("*-runs.jsonl")):
            with self.subTest(log=path.name):
                rows = self.build([json.loads(line) for line in path.read_text().splitlines()])
                self.assertTrue(rows)
                for row in rows:
                    self.assertIn(row, published)

    def test_published_ratios_allow_for_rounding(self):
        published = json.loads((ROOT / "docs/data.json").read_text())["timings"]
        with (ROOT / "progress/gpu-timings.csv").open() as src:
            csv_rows = list(csv.DictReader(src))
        values = [(r["stock"], r["seconds"], r["speedup"], 3) for r in published]
        values += [(float(r["stock_seconds"]), float(r["seconds"]), float(r["speedup"]), 2)
                   for r in csv_rows]
        for i, (stock, candidate, speedup, digits) in enumerate(values):
            with self.subTest(row=i):
                error = 0.5 * 10 ** -digits
                self.assertGreater(stock, error)
                self.assertGreater(candidate, error)
                # Both the times and their ratio are rounded independently.
                self.assertGreaterEqual(speedup + error + 1e-9,
                                        (stock - error) / (candidate + error))
                self.assertLessEqual(speedup - error - 1e-9,
                                     (stock + error) / (candidate - error))


if __name__ == "__main__":
    unittest.main()
