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
from refresh_price_desk import MAX_PRICE_CAD_KG, clean, refresh, summarize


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
            log=json.loads((run/"run.json").read_text())
            self.assertEqual(log["rejected"],3)
            self.assertEqual([x["step"] for x in log["steps"]],
                ["Read the raw file","Clean the rows","Save the rejected rows","Compare the forecasts",
                 "Save the rows in SQLite","Check the raw file again","Save the dashboard data","Update the dashboard"])
            self.assertEqual(log["steps"][1]["result"],"864 accepted, 3 rejected")
            times=[x["finishedUtc"] for x in log["steps"]]
            self.assertEqual(times,sorted(times))
            broken=root/"broken.csv"
            broken.write_text("invalid header\n")
            with self.assertRaises(ValueError):
                refresh(broken,root)
            stopped=next(json.loads(p.read_text()) for p in (root/"work/runs").glob("*/run.json") if p.parent!=run)
            self.assertEqual((stopped["status"],stopped["error"]),("FAIL","Unrecognized sales columns"))
            self.assertEqual([x["step"] for x in stopped["steps"]],["Read the raw file"])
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

    def test_a_quote_that_is_not_closed_stops_the_refresh(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            source=root/"test.csv"
            generate(4336,source)
            text=source.read_text(encoding="utf-8")
            row=next(line for line in text.splitlines() if line.startswith("2025-12-PKG-5,"))
            cells=row.split(",")
            cells[4]='"'+cells[4]
            source.write_text(text.replace(row,",".join(cells)),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"a quote is not closed"):
                refresh(source,root)
            self.assertFalse((root/"docs/data.json").exists())

    def test_a_price_above_cad_55_per_kg_is_rejected(self):
        with TemporaryDirectory() as temp:
            source=Path(temp)/"test.csv"
            generate(4336,source)
            lines=source.read_text(encoding="utf-8").splitlines()
            # Raw lines 2 to 4: exactly the limit stays, one cent more goes, and so does 3.37 typed 100 times too high.
            for number,price in ((1,"55.00"),(2,"55.01"),(3,"337")):
                cells=lines[number].split(",")
                cells[5]=price
                lines[number]=",".join(cells)
            source.write_text("\n".join(lines)+"\n",encoding="utf-8")
            rows,rejects=clean(source)
            self.assertEqual(MAX_PRICE_CAD_KG,Decimal("55"))
            self.assertEqual(rejects[:2],[(3,"Price above CAD 55 per kg"),(4,"Price above CAD 55 per kg")])
            self.assertEqual((len(rows),len(rejects)),(862,5))
            self.assertEqual(rows[0][5],Decimal("55.00"))

    def test_seeded_generator_reproduces_every_generated_file(self):
        root=Path(__file__).resolve().parents[1]
        for seed, filename, planted in ((4336,"sales.csv",False),(4337,"sales-alternate.csv",False),
                                        (4338,"planted-instruction.csv",True)):
            with self.subTest(seed=seed), TemporaryDirectory() as temp:
                path=Path(temp)/filename
                generate(seed,path,planted)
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
