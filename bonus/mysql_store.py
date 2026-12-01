"""Read and load only the class project's versioned MySQL tables."""
from contextlib import closing, contextmanager
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from threading import BoundedSemaphore

ROOT = Path(__file__).resolve().parents[1]
# The public certificate of the class server's private issuer. It is not a secret. Without this file no connection is made.
CA_FILE = ROOT/"bonus/class-db-ca.pem"
SNAPSHOT = "meridian_pd_v1_snapshot"
SALE = "meridian_pd_v1_sale"
CONNECTION_SLOT = BoundedSemaphore(1)
FIELDS = ("DB_HOST","DB_PORT","DB_USER","DB_PASSWORD","DB_NAME")
SCHEMA = {
    SNAPSHOT: (["snapshot_id","as_of","payload","sales_count"], ["snapshot_id"]),
    SALE: (["snapshot_id","sale_id","month","product","customer","kg","price","cost","fixed"], ["snapshot_id","sale_id"]),
}


def config(secrets=None):
    from dotenv import dotenv_values
    local = dotenv_values(ROOT/".env", interpolate=False) if (ROOT/".env").is_file() else {}
    values = {key: (secrets or {}).get(key) or os.getenv(key) or local.get(key) for key in FIELDS}
    if not all(values.values()):
        raise ValueError("The five database settings are required.")
    port = int(values["DB_PORT"])
    if not 1 <= port <= 65535:
        raise ValueError("The database port is invalid.")
    # use_pure: the Linux package also has a compiled driver. Both systems then run the same, tested driver code.
    return {"host":values["DB_HOST"],"port":port,"user":values["DB_USER"],
            "password":values["DB_PASSWORD"],"database":values["DB_NAME"],
            "connection_timeout":5,"use_pure":True,"ssl_ca":str(CA_FILE),
            "ssl_disabled":False,"ssl_verify_cert":True,"ssl_verify_identity":True}


@contextmanager
def connected(settings):
    import mysql.connector
    with CONNECTION_SLOT, closing(mysql.connector.connect(**settings)) as db, closing(db.cursor()) as cursor:
        cursor.execute("SELECT DATABASE(), @@session.autocommit")
        assigned, _ = cursor.fetchone()
        if assigned != settings["database"]:
            raise ValueError("Assigned database verification failed.")
        yield db, cursor


def table_state(cursor):
    cursor.execute("SELECT table_name, engine FROM information_schema.tables WHERE table_schema=DATABASE()")
    return dict(cursor.fetchall())


def inspect_project(cursor):
    tables = table_state(cursor)
    for name, (fields, primary) in SCHEMA.items():
        if name not in tables:
            continue
        cursor.execute("SELECT column_name, column_type, is_nullable FROM information_schema.columns WHERE table_schema=DATABASE() "
                       "AND table_name=%s ORDER BY ordinal_position",(name,))
        actual = cursor.fetchall()
        types = (
            ("char(64)","char(7)","longtext","int unsigned") if name == SNAPSHOT else
            ("char(64)","varchar(80)","char(7)","char(3)","char(4)",*("decimal(16,2)",)*4)
        )
        expected = list(zip(fields,types,("NO",)*len(fields)))
        cursor.execute("SELECT column_name FROM information_schema.key_column_usage "
                       "WHERE table_schema=DATABASE() AND table_name=%s AND constraint_name='PRIMARY' "
                       "ORDER BY ordinal_position",(name,))
        keys = [row[0] for row in cursor.fetchall()]
        if tables[name] != "InnoDB" or actual != expected or keys != primary:
            raise ValueError("Existing project table has an unexpected definition.")
        if name == SALE:
            cursor.execute("SELECT column_name, referenced_table_name, referenced_column_name "
                           "FROM information_schema.key_column_usage WHERE table_schema=DATABASE() "
                           "AND table_name=%s AND referenced_table_name IS NOT NULL",(name,))
            if cursor.fetchall() != [("snapshot_id",SNAPSHOT,"snapshot_id")]:
                raise ValueError("Existing sales table has an unexpected foreign key.")
        cursor.execute("SELECT COUNT(*) FROM information_schema.triggers "
                       "WHERE trigger_schema=DATABASE() AND event_object_table=%s",(name,))
        if cursor.fetchone()[0]:
            raise ValueError("Unexpected triggers exist on a project table.")
    return {name for name in SCHEMA if name in tables}


def active_export():
    # Unix line endings first, so a Windows checkout and the Linux deployment name the same snapshot.
    raw = (ROOT/"docs/data.json").read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest(), raw.decode("utf-8")


def source_sales(payload):
    run_id = json.loads(payload)["runId"]
    if not re.fullmatch(r"\d{8}T\d{6}-[a-f\d]{8}",run_id):
        raise ValueError("Invalid synthetic run identifier.")
    path = ROOT/"work/runs"/run_id/"price-desk.sqlite"
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as source:
        if json.loads(source.execute("SELECT payload FROM dashboard").fetchone()[0]) != json.loads(payload):
            raise ValueError("SQLite snapshot does not match the dashboard export.")
        rows = source.execute("SELECT id,month,product,customer,kg,price,cost,fixed FROM sales ORDER BY id").fetchall()
    return [(*row[:4], *(Decimal(value) for value in row[4:])) for row in rows]


def load_dashboard(settings):
    digest, _ = active_export()
    with connected(settings) as (_, cursor):
        cursor.execute(f"SELECT payload,sales_count FROM {SNAPSHOT} WHERE snapshot_id=%s",(digest,))
        row = cursor.fetchone()
        if not row or hashlib.sha256(row[0].encode("utf8")).hexdigest()!=digest:
            raise ValueError("The expected generated dashboard snapshot is unavailable.")
        cursor.execute(f"SELECT COUNT(*) FROM {SALE} WHERE snapshot_id=%s",(digest,))
        actual_count = cursor.fetchone()[0]
        if actual_count != row[1] or actual_count <= 0:
            raise ValueError("Generated row count does not match the snapshot.")
        return json.loads(row[0]), actual_count


def load_sales(settings):
    """Read the active snapshot's sales rows, shaped like source_sales(). It writes nothing."""
    digest, _ = active_export()
    with connected(settings) as (_, cursor):
        cursor.execute(f"SELECT sales_count FROM {SNAPSHOT} WHERE snapshot_id=%s",(digest,))
        expected = cursor.fetchone()
        cursor.execute(f"SELECT sale_id,month,product,customer,kg,price,cost,fixed FROM {SALE} "
                       "WHERE snapshot_id=%s ORDER BY sale_id",(digest,))
        rows = cursor.fetchall()
        if not expected or not rows or len(rows) != expected[0]:
            raise ValueError("Generated sales rows do not match the snapshot.")
        return rows


def seed(settings):
    digest, payload = active_export()
    rows = source_sales(payload)
    if not rows:
        raise ValueError("The source sales snapshot is empty.")
    with connected(settings) as (db, cursor):
        lock = hashlib.sha256(("meridian-price-desk:"+settings["database"]).encode()).hexdigest()
        cursor.execute("SELECT GET_LOCK(%s,5)",(lock,))
        if cursor.fetchone()[0] != 1:
            raise ValueError("Another load is active. Retry later.")
        try:
            existing = inspect_project(cursor)
            if existing != set(SCHEMA):
                for statement in (ROOT/"bonus/schema.sql").read_text().split(";"):
                    if statement.strip():
                        cursor.execute(statement)
            if inspect_project(cursor) != set(SCHEMA):
                raise ValueError("Required project schema could not be verified.")
            cursor.execute(f"SELECT payload,sales_count FROM {SNAPSHOT} WHERE snapshot_id=%s",(digest,))
            saved = cursor.fetchone()
            if saved is None:
                cursor.execute(f"INSERT INTO {SNAPSHOT} (snapshot_id,as_of,payload,sales_count) VALUES (%s,%s,%s,%s)",
                               (digest,json.loads(payload)["asOf"],payload,len(rows)))
                cursor.executemany(f"INSERT INTO {SALE} VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                                   [(digest,*row) for row in rows])
            elif saved != (payload,len(rows)):
                raise ValueError("Existing snapshot differs. It was left intact.")
            cursor.execute(f"SELECT sale_id,month,product,customer,kg,price,cost,fixed FROM {SALE} "
                           "WHERE snapshot_id=%s ORDER BY sale_id",(digest,))
            if cursor.fetchall() != rows:
                raise ValueError("MySQL rows differ from the local source.")
            db.commit()
            return len(rows)
        except BaseException:
            db.rollback()
            raise
        finally:
            cursor.execute("SELECT RELEASE_LOCK(%s)",(lock,))
            cursor.fetchone()
