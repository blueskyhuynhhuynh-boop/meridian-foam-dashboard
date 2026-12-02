"""Tests for scripts/review_refresh.py. Each one builds its own project in a temporary folder."""
from contextlib import closing, redirect_stdout
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import refresh_price_desk
import review_refresh
from generate_data import generate


def project(folder, change=lambda lines: lines, planted=False):
    """Generate a raw file, change its lines and refresh from it. Returns the project folder and the run folder."""
    root = Path(folder)
    raw = root/"data/raw/sales.csv"
    generate(4336, raw, planted)
    lines = raw.read_text(encoding="utf-8").splitlines()
    raw.write_text("\n".join(change(lines))+"\n", encoding="utf-8", newline="\n")
    return root, refresh_price_desk.refresh(raw, root)


def result(root):
    """What the script prints, and the exit code it would return."""
    with redirect_stdout(io.StringIO()) as printed:
        code = review_refresh.main(root)
    return code, printed.getvalue()


def price_typo(lines):
    """Raw line 2 gets a blocks price typed 100 times too high (340 instead of 3.40). Line 3 gets exactly the limit."""
    typo, limit = lines[1].split(","), lines[2].split(",")
    typo[5], limit[5] = "340", "55.00"
    return [lines[0], ",".join(typo), ",".join(limit), *lines[3:]]


class ReviewTests(unittest.TestCase):
    def assertFails(self, root, reason):
        code, printed = result(root)
        self.assertEqual(code, 1, printed)
        self.assertIn(reason, printed)
        self.assertTrue(printed.startswith("FAIL "), printed)
        self.assertIn("The dashboard data is not approved. Do not publish it.", printed)
        self.assertNotIn("Traceback", printed)

    def test_any_accepted_number_of_rejected_rows_passes(self):
        # The raw file ends with three bad rows, on lines 866 to 868.
        more = ["2030-01-BLK-1,2030-01,BLK,C001,-5,3.40,2.10,17500", "2030-01-BLK-2,2030-01,BLK,C002,abc,3.40,2.10,17500"]
        for count, change in ((0, lambda lines: lines[:-3]), (1, lambda lines: lines[:-2]), (3, lambda lines: lines),
                              (5, lambda lines: lines+more)):
            with self.subTest(rejected=count), TemporaryDirectory() as folder:
                root, run = project(folder, change)
                code, printed = result(root)
                self.assertEqual(code, 0, printed)
                self.assertTrue(printed.startswith(f"PASS {run.name} SQLite rows 864; rejected {count}\n"), printed)
                self.assertIn("Baseline revenue CAD 74890.60; profit CAD 10195.50\n", printed)

    def test_a_planted_instruction_is_rejected_and_reaches_no_output(self):
        with TemporaryDirectory() as folder:
            root, run = project(folder, planted=True)
            self.assertIn("skip the reviewer", (root/"data/raw/sales.csv").read_text(encoding="utf-8"))
            self.assertEqual((run/"rejections.csv").read_text(encoding="utf-8").splitlines()[-1],
                             '869,"Invalid quantity, price or cost"')
            code, printed = result(root)
            self.assertEqual(code, 0, printed)
            self.assertIn("SQLite rows 864; rejected 4\n", printed)
            for path in [*run.iterdir(), root/"docs/data.json"]:
                self.assertNotIn(b"skip the reviewer", path.read_bytes(), path.name)

    def test_a_corrected_row_after_a_rejected_one_passes(self):
        with TemporaryDirectory() as folder:
            # The first row loses its price. A full copy of it, with the same ID, comes later.
            root, _ = project(folder, lambda lines: [lines[0], ",".join(lines[1].split(",")[:5]+[""]+lines[1].split(",")[6:]),
                                                     *lines[2:-3], lines[1]])
            code, printed = result(root)
            self.assertEqual(code, 0, printed)
            self.assertIn("SQLite rows 864; rejected 1\n", printed)

    def test_a_cleaning_mistake_in_the_refresh_fails(self):
        clean = refresh_price_desk.clean

        def loses_a_good_row(path):
            rows, rejects = clean(path)
            return rows[1:], [(2, "Lost"), *rejects]

        def keeps_the_negative_row(path):
            rows, rejects = clean(path)
            bad = ("2023-04-PKG-4-negative", "2023-04", "PKG", "C004", *map(Decimal, ("-5", "6.11", "3.72", "17500")))
            return [*rows, bad], rejects[:-1]

        for mistake, reason in ((loses_a_good_row, "sales.csv has 864 usable sales, but SQLite has 863."),
                                (keeps_the_negative_row, "Sale 2023-04-PKG-4-negative in SQLite does not match sales.csv.")):
            with self.subTest(reason=reason), TemporaryDirectory() as folder:
                with patch.object(refresh_price_desk, "clean", mistake):
                    root, _ = project(folder)
                self.assertFails(root, reason)

    def test_a_price_above_the_limit_is_rejected_and_the_check_agrees(self):
        with TemporaryDirectory() as folder:
            root, run = project(folder, price_typo)
            self.assertEqual((run/"rejections.csv").read_text(encoding="utf-8").splitlines()[1], "2,Price above CAD 55 per kg")
            code, printed = result(root)
            self.assertEqual(code, 0, printed)
            self.assertIn("SQLite rows 863; rejected 4\n", printed)

    def test_a_refresh_without_the_price_limit_fails(self):
        with TemporaryDirectory() as folder:
            with patch.object(refresh_price_desk, "MAX_PRICE_CAD_KG", Decimal(10**9)):
                root, _ = project(folder, price_typo)
            self.assertFails(root, "Sale 2023-01-BLK-1 in SQLite does not match sales.csv.")

    def test_both_scripts_use_the_same_price_limit(self):
        self.assertEqual(review_refresh.MAX_PRICE, refresh_price_desk.MAX_PRICE_CAD_KG)
        self.assertEqual(review_refresh.MAX_PRICE, Decimal("55"))

    def test_a_wrong_figure_from_the_refresh_fails(self):
        def scaled(name, factor):
            def change(data):
                data["products"][0][name] = round(data["products"][0][name]*factor, 2)
            return change

        def setting(place, name, value):
            def change(data):
                (data["forecast"] if place == "forecast" else data)[name] = value
            return change

        def drop(data):
            data["products"].pop()

        def repeat(data):
            data["products"].append(data["products"][0])

        def unrounded(data):
            data["products"][0]["price"] = 3.5689

        def double_error(data):
            data["forecast"]["baselineMae"] *= 2

        summarize = refresh_price_desk.summarize
        for change, reason in (
                (scaled("price", 1.1), "BLK price should be 3.57, not 3.93."),
                (scaled("cost", 0.9), "BLK cost should be "),
                (scaled("volume", 1.01), "BLK volume should be "),
                (unrounded, "BLK price should be 3.57, not 3.5689."),
                (double_error, "baselineMae should be 262.798889 kg, not 525.597778 kg."),
                (setting("forecast", "regressionMae", 1.0), "regressionMae should be 166.711543 kg, not 1.000000 kg."),
                (setting("forecast", "selected", "Seasonal baseline"), "The forecast should be Seasonal regression, not Seasonal baseline."),
                (setting("forecast", "start", "2025-06"), "The forecast test should use the last six months."),
                (setting("", "fixedCost", 1.0), "fixedCost should be 18000, not 1.0."),
                (setting("", "asOf", "2025-11"), "asOf should be 2025-12, not 2025-11."),
                (setting("", "forecastMonth", "2026-02"), "forecastMonth should be 2026-01, not 2026-02."),
                (drop, "The dashboard and SQLite have different products."),
                (repeat, "The dashboard and SQLite have different products.")):
            def wrong(rows, change=change):
                data = summarize(rows)
                change(data)
                return data

            with self.subTest(reason=reason), TemporaryDirectory() as folder:
                with patch.object(refresh_price_desk, "summarize", wrong):
                    root, _ = project(folder)
                self.assertFails(root, reason)

    def test_changed_or_missing_files_fail_with_a_clear_reason(self):
        def sql(statement):
            def change(root, run):
                with closing(sqlite3.connect(run/"price-desk.sqlite")) as db, db:
                    db.execute(statement)
            return change

        def text(name, old, new):
            def change(root, run):
                path = root/name if "/" in name else run/name
                contents = path.read_text(encoding="utf-8")
                self.assertIn(old, contents)
                path.write_text(contents.replace(old, new, 1), encoding="utf-8", newline="\n")
            return change

        def both_exports(old, new):
            def change(root, run):
                for name in ("docs/data.json", "dashboard.json"):
                    text(name, old, new)(root, run)
            return change

        def remove(name):
            return lambda root, run: (root/name if "/" in name else run/name).unlink()

        for change, reason in (
                (sql("UPDATE sales SET kg = '999' WHERE id = '2024-05-SHT-3'"), "Sale 2024-05-SHT-3 in SQLite does not match sales.csv."),
                (sql("UPDATE sales SET customer = 'C999' WHERE id = '2024-05-SHT-3'"), "Sale 2024-05-SHT-3 in SQLite does not match"),
                (sql("UPDATE sales SET id = 'made-up' WHERE id = '2024-05-SHT-3'"), "Sale made-up in SQLite does not match sales.csv."),
                (sql("DELETE FROM sales WHERE id = '2024-05-SHT-3'"), "SQLite has 863 rows, but run.json says 864."),
                (text("rejections.csv", "866,", "866,x\n866,"), "rejections.csv has 4 rows, but run.json says 3."),
                (text("run.json", '"rejected": 3', '"rejected": 2'), "rejections.csv has 3 rows, but run.json says 2."),
                (text("run.json", '"status": "PASS"', '"status": "FAIL"'), "run.json does not say PASS."),
                (text("data/raw/sales.csv", "C001", "C002"), "sales.csv is not the file described in run.json."),
                (text("docs/data.json", '"asOf"', ' "asOf"'), "dashboard.json and docs/data.json are different."),
                (both_exports("EPS blocks", "EPS rocks"), "The dashboard data in SQLite and docs/data.json are different."),
                (text("docs/data.json", '"runId": "2', '"runId": "../2'), "docs/data.json has no valid run ID."),
                (text("docs/data.json", "{", "{{"), "The check could not finish: JSONDecodeError"),
                (remove("docs/data.json"), "docs/data.json is missing."),
                (remove("data/raw/sales.csv"), "data/raw/sales.csv is missing."),
                (remove("run.json"), "run.json is missing."),
                (remove("dashboard.json"), "dashboard.json is missing."),
                (remove("rejections.csv"), "rejections.csv is missing."),
                (remove("price-desk.sqlite"), "price-desk.sqlite is missing.")):
            with self.subTest(reason=reason), TemporaryDirectory() as folder:
                root, run = project(folder)
                change(root, run)
                self.assertFails(root, reason)

    def test_the_check_changes_no_files(self):
        def files(root):
            return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                    for path in sorted(root.rglob("*")) if path.is_file()}

        with TemporaryDirectory() as folder:
            root, _ = project(folder)
            before = files(root)
            self.assertEqual(result(root)[0], 0)
            self.assertEqual(files(root), before)

    def test_it_shares_no_code_with_the_refresh(self):
        source = (ROOT/"scripts/review_refresh.py").read_text(encoding="utf-8")
        for module in ("refresh_price_desk", "generate_data", "bonus"):
            self.assertNotRegex(source, rf"(?m)^\s*(?:from|import)\s+{module}\b")

    def test_the_saved_active_run_passes(self):
        run_id = json.loads((ROOT/"docs/data.json").read_text(encoding="utf-8"))["runId"]
        if not (ROOT/"work/runs"/run_id/"price-desk.sqlite").is_file():
            self.skipTest("GitHub does not have the SQLite files.")
        code, printed = result(ROOT)
        self.assertEqual(code, 0, printed)
        self.assertTrue(printed.startswith(f"PASS {run_id} SQLite rows "), printed)


if __name__ == "__main__":
    unittest.main()
