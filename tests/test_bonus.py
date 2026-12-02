"""Local pricing parity, Streamlit AppTest, and mocked MySQL checks."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import ssl
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch
from bonus import mysql_store
from bonus.pricing import project

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import ask_advisor

SAMPLE = json.loads((ROOT/"docs/data.json").read_text())


class BonusTests(unittest.TestCase):
    def test_pricing_agrees_with_browser_engine(self):
        cases = [{},{"BLK":3.82},{"SHT":5.13},{"BLK":3.82,"SHT":5.13},{"PKG":6.3}]
        js = (
            'import {project} from "./docs/pricing.mjs"; import fs from "node:fs";'
            'const d=JSON.parse(fs.readFileSync("docs/data.json"));'
            'console.log(JSON.stringify(JSON.parse(process.argv[1]).map(x=>project(d.products,d.fixedCost,x))));'
        )
        run = subprocess.run(["node","--input-type=module","-e",js,json.dumps(cases)],
                             cwd=ROOT, text=True,capture_output=True,check=True)
        for changes, expected in zip(cases,json.loads(run.stdout)):
            result = project(SAMPLE["products"],SAMPLE["fixedCost"],changes)
            for key in ("volume","revenue","profit"):
                self.assertAlmostEqual(float(result[key]),expected[key],places=6)
            for observed, reference in zip(result["lines"], expected["lines"]):
                self.assertAlmostEqual(float(observed["quantity"]),reference["quantity"],places=6)
                if reference["lossLimit"] is None:
                    self.assertIsNone(observed["lossLimit"])
                else:
                    self.assertAlmostEqual(float(observed["lossLimit"]),reference["lossLimit"],places=6)

    def test_connection_verifies_the_class_server_with_the_recorded_certificate(self):
        try:
            import dotenv
        except ImportError:
            self.skipTest("Install requirements.txt to test the connection settings")
        made_up = dict.fromkeys(mysql_store.FIELDS, "made-up") | {"DB_PORT": "3306"}
        with patch.object(dotenv, "dotenv_values", return_value={}):     # never read the real settings
            settings = mysql_store.config(made_up)
        self.assertEqual([settings[key] for key in ("ssl_disabled", "ssl_verify_cert", "ssl_verify_identity", "use_pure")],
                         [False, True, True, True])
        self.assertEqual(Path(settings["ssl_ca"]), ROOT/"bonus/class-db-ca.pem")
        pem = Path(settings["ssl_ca"]).read_text(encoding="ascii")
        # One certificate and nothing else: OpenSSL would also read blocks with other names.
        self.assertEqual(pem.split(), ssl.DER_cert_to_PEM_cert(ssl.PEM_cert_to_DER_cert(pem)).split())
        # The fingerprint the owner chose to trust on November 30, 2026. A changed file must be a decision, not an accident.
        self.assertEqual(hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest(),
                         "ecd496441cb3ef2ece007b2ec7fd6a8063bbb81abd0d8d1e721fac0a9caf6a1e")

    def test_mysql_read_requires_exact_snapshot_and_matching_count(self):
        _, payload=mysql_store.active_export()
        db, cursor = Mock(), Mock()
        @contextmanager
        def connected(_):
            yield db,cursor
        with patch.object(mysql_store,"connected",connected):
            cursor.fetchone.side_effect=[(payload,864),(864,)]
            self.assertEqual(mysql_store.load_dashboard({}),(SAMPLE,864))
            cursor.fetchone.side_effect=[(payload,864),(863,)]
            with self.assertRaises(ValueError):
                mysql_store.load_dashboard({})
            cursor.fetchone.side_effect=[("corrupt",864)]
            with self.assertRaises(ValueError):
                mysql_store.load_dashboard({})

    def test_mysql_loader_retry_leaves_snapshot_intact_and_detects_mismatch(self):
        _, payload=mysql_store.active_export()
        rows=[("x","2025-12","BLK","C001",1,2,3,4)]
        db,cursor=Mock(),Mock()
        @contextmanager
        def connected(_):
            yield db,cursor
        with patch.object(mysql_store,"connected",connected), patch.object(mysql_store,"source_sales",return_value=rows), patch.object(mysql_store,"inspect_project",return_value=set(mysql_store.SCHEMA)):
            cursor.fetchone.side_effect=[(1,),None,(1,)]
            cursor.fetchall.return_value=rows
            self.assertEqual(mysql_store.seed({"database":"generated_fixture"}),1)
            self.assertEqual(cursor.executemany.call_count,1)
            db.commit.assert_called_once()
            cursor.reset_mock()
            db.reset_mock()
            cursor.fetchone.side_effect=[(1,),(payload,1),(1,)]
            self.assertEqual(mysql_store.seed({"database":"generated_fixture"}),1)
            cursor.executemany.assert_not_called()
            db.commit.assert_called_once()
            cursor.fetchone.side_effect=[(1,),(payload,2),(1,)]
            with self.assertRaises(ValueError):
                mysql_store.seed({"database":"generated_fixture"})
            db.rollback.assert_called_once()

    def test_streamlit_with_mock_mysql(self):
        try:
            import streamlit
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest("Install requirements.txt to run the Streamlit AppTest")
        streamlit.cache_data.clear()                             # every test loads its own data
        with patch.object(mysql_store,"config",return_value={}), patch.object(mysql_store,"load_dashboard",return_value=(SAMPLE,864)):
            app=AppTest.from_file(str(ROOT/"bonus/app.py"),default_timeout=45).run()
            self.assertFalse(app.exception)
            self.assertFalse(app.warning)
            self.assertIn("MySQL synthetic rows: 864",app.caption[0].value)
            self.assertEqual(app.metric[2].value,"10,195.50 CAD")
            app.checkbox(key="on-BLK").check().run()
            app.number_input(key="price-BLK").set_value(3.82).run()
            self.assertEqual(app.metric[2].value,"11,103.87 CAD")
            app.checkbox(key="on-SHT").check().run()
            app.number_input(key="price-SHT").set_value(5.13).run()
            self.assertEqual(app.metric[2].value,"11,646.95 CAD")
            app.checkbox(key="on-BLK").uncheck().run()
            self.assertEqual(app.metric[2].value,"10,738.58 CAD")
            app.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertFalse(app.checkbox(key="on-BLK").value)
            self.assertFalse(app.checkbox(key="on-SHT").value)
            self.assertEqual(app.number_input(key="price-BLK").value,3.57)
            self.assertEqual(app.metric[2].value,"10,195.50 CAD")

    def test_streamlit_emptied_price_box_keeps_the_baseline_price(self):
        # A ticked price box that the user empties returns None. The page must not crash.
        try:
            import streamlit
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest("Install requirements.txt to run the Streamlit AppTest")
        streamlit.cache_data.clear()                             # every test loads its own data
        with patch.object(mysql_store,"config",return_value={}), patch.object(mysql_store,"load_dashboard",return_value=(SAMPLE,864)):
            app=AppTest.from_file(str(ROOT/"bonus/app.py"),default_timeout=45).run()
            app.checkbox(key="on-BLK").check().run()
            app.number_input(key="price-BLK").set_value(None).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[2].value,"10,195.50 CAD")
            app.number_input(key="price-BLK").set_value(3.82).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[2].value,"11,103.87 CAD")

    def test_streamlit_without_the_database_says_so_and_shows_the_verified_file(self):
        try:
            import streamlit
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest("Install requirements.txt to run the Streamlit AppTest")
        with patch.object(mysql_store,"config",side_effect=ValueError("The five database settings are required.")):
            streamlit.cache_data.clear()                         # every test loads its own data
            app=AppTest.from_file(str(ROOT/"bonus/app.py"),default_timeout=45).run()
            self.assertFalse(app.exception)
            self.assertEqual([item.value for item in app.warning],
                             ["Showing the local file. The class database is not connected."])
            self.assertIn("Sales through 2025-12 | Synthetic data from the local file",app.caption[0].value)
            self.assertEqual(app.metric[2].value,"10,195.50 CAD")
            app.checkbox(key="on-BLK").check().run()
            app.number_input(key="price-BLK").set_value(3.82).run()
            self.assertEqual(app.metric[2].value,"11,103.87 CAD")
            # A local file that fails its checks shows no figures at all.
            streamlit.cache_data.clear()
            with patch.object(ask_advisor,"load_local",side_effect=ValueError("sales.csv does not match the run log.")):
                app=AppTest.from_file(str(ROOT/"bonus/app.py"),default_timeout=45).run()
            self.assertFalse(app.exception)
            self.assertIn("could not be verified",app.error[0].value)
            self.assertEqual((len(app.metric),len(app.warning),len(app.caption)),(0,0,0))

    def test_snapshot_id_is_the_same_for_windows_and_unix_line_endings(self):
        # Git gives a Windows checkout CRLF and the Linux deployment LF. Both must name one MySQL snapshot.
        unix = (ROOT/"docs/data.json").read_bytes().replace(b"\r\n", b"\n")
        for raw in (unix, unix.replace(b"\n", b"\r\n")):
            with patch.object(Path, "read_bytes", return_value=raw):
                digest, payload = mysql_store.active_export()
            self.assertEqual(digest, hashlib.sha256(unix).hexdigest())
            self.assertNotIn("\r", payload)
            self.assertEqual(json.loads(payload), SAMPLE)
