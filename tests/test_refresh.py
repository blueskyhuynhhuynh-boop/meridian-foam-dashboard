from contextlib import closing
import hashlib
import json
from decimal import Decimal
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from generate_data import PRODUCTS, generate
from refresh_price_desk import refresh, summarize


class RefreshTests(unittest.TestCase):
    def test_refresh_and_failed_input_preserve_active_output(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            source=root/"test.csv"
            generate(4336,source)
            original=hashlib.sha256(source.read_bytes()).digest()
            run=refresh(source,root)
            active=root/"docs/data.json"
            before=active.read_bytes()
            data=json.loads(before)
            self.assertEqual(data["runId"],run.name)
            self.assertEqual(data["forecast"]["start"],"2025-07")
            self.assertEqual(data["forecast"]["end"],"2025-12")
            self.assertEqual(len(data["products"]),3)
            f=data["forecast"]
            self.assertEqual(f["selected"]=="Seasonal regression",f["regressionMae"]<=f["baselineMae"])
            with closing(sqlite3.connect(run/"price-desk.sqlite")) as db, db:
                self.assertEqual(db.execute("select count(*) from sales").fetchone()[0],864)
            self.assertEqual(json.loads((run/"run.json").read_text())["rejected"],3)
            broken=root/"broken.csv"
            broken.write_text("invalid header\n")
            with self.assertRaises(ValueError):
                refresh(broken,root)
            self.assertEqual(active.read_bytes(),before)
            self.assertEqual(hashlib.sha256(source.read_bytes()).digest(),original)

    def test_generator_preserves_existing_raw(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/"raw.csv"
            generate(11,path)
            before=path.read_bytes()
            with self.assertRaises(FileExistsError):
                generate(12,path)
            self.assertEqual(path.read_bytes(),before)

    def test_seeded_generator_reproduces_both_source_files(self):
        root=Path(__file__).resolve().parents[1]
        for seed, filename in ((4336,"sales.csv"),(4337,"sales-alternate.csv")):
            with self.subTest(seed=seed), TemporaryDirectory() as temp:
                path=Path(temp)/filename
                generate(seed,path)
                self.assertEqual(path.read_bytes(),(root/"data/raw"/filename).read_bytes())

    def test_forecast_uses_seasonal_baseline_when_regression_loses(self):
        rows=[]
        for i in range(36):
            month=f"{2023+i//12}-{i%12+1:02d}"
            # Strong training drift ends immediately before the unchanged seasonal holdout.
            mass=100+i if i<30 else 100+i-12
            for product in PRODUCTS:
                rows.append((f"{month}-{product}",month,product,"C001",
                             Decimal(mass),Decimal("5"),Decimal("3"),Decimal("100")))
        data=summarize(rows)
        self.assertEqual(data["forecast"]["baselineMae"],0)
        self.assertGreater(data["forecast"]["regressionMae"],0)
        self.assertEqual(data["forecast"]["selected"],"Seasonal baseline")
        self.assertEqual(data["forecastMonth"],"2026-01")
        self.assertEqual([p["volume"] for p in data["products"]],[124,124,124])
