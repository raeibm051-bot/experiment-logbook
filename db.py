"""Database layer: one function set for SQL Server (pyodbc) and, for demos only, a SQLite copy.
All SQL in the application uses '?' placeholders (never string formatting), so user input can not inject SQL."""
import os, math, sqlite3, configparser, datetime, decimal
from flask import g

BASE = os.path.dirname(os.path.abspath(__file__))
CFG = configparser.ConfigParser()
CFG.read(os.path.join(BASE, "config.ini"), encoding="utf-8")

def cfg(section, key, default=""):
    env = os.environ.get(f"LOGBOOK_{section}_{key}".upper())
    if env is not None: return env
    return CFG.get(section, key, fallback=default).strip()

MODE = cfg("database", "mode", "sqlserver").lower()
try:
    import pyodbc
    IntegrityError = (pyodbc.IntegrityError, sqlite3.IntegrityError)
except ImportError:                                   # demo mode works without pyodbc
    pyodbc = None
    IntegrityError = (sqlite3.IntegrityError,)

DRIVER_ORDER = ["ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server", "ODBC Driver 13 for SQL Server",
                "SQL Server Native Client 11.0", "SQL Server"]

def mssql_connection_string():
    drivers = pyodbc.drivers()
    driver = cfg("database", "driver") or next((d for d in DRIVER_ORDER if d in drivers), None)
    if not driver:
        raise RuntimeError("No SQL Server ODBC driver found. Install 'ODBC Driver 18 for SQL Server' from Microsoft "
                           "(installed drivers: %s)." % (", ".join(drivers) or "none"))
    parts = [f"DRIVER={{{driver}}}", f"SERVER={cfg('database', 'server', 'localhost')}", f"DATABASE={cfg('database', 'database', 'ExperimentLogbook')}"]
    if cfg("database", "authentication", "windows").lower() == "sql":
        parts += [f"UID={cfg('database', 'username')}", f"PWD={cfg('database', 'password')}"]
    else:
        parts.append("Trusted_Connection=yes")
    if driver.startswith("ODBC Driver"):
        parts.append("TrustServerCertificate=yes")
    return ";".join(parts) + ";"

class _Stdev:                                          # SQLite has no STDEV(); SQL Server does
    def __init__(s): s.v = []
    def step(s, x):
        if x is not None: s.v.append(float(x))
    def finalize(s):
        n = len(s.v)
        if n < 2: return None
        m = sum(s.v) / n
        return math.sqrt(sum((x - m) ** 2 for x in s.v) / (n - 1))

def _open():
    if MODE == "demo":
        path = os.environ.get("LOGBOOK_DEMO_DB") or os.path.join(BASE, "demo", "logbook_demo.db")
        con = sqlite3.connect(path)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        con.create_function("SQRT", 1, lambda x: None if x is None else math.sqrt(x))
        con.create_aggregate("STDEV", 1, _Stdev)
        return con
    return pyodbc.connect(mssql_connection_string(), timeout=10)

def conn():
    if "db" not in g:
        g.db = _open()
    return g.db

def close(exc=None):
    con = g.pop("db", None)
    if con is None: return
    try:
        (con.rollback if exc else con.commit)()
    finally:
        con.close()

def rollback():
    conn().rollback()

def _clean(v):
    if isinstance(v, decimal.Decimal): return float(v)
    return v

def q(sql, params=()):
    """Run a SELECT and return a list of dicts."""
    cur = conn().cursor()
    cur.execute(sql, tuple(params))
    cols = [c[0] for c in cur.description]
    return [{c: _clean(v) for c, v in zip(cols, row)} for row in cur.fetchall()]

def q1(sql, params=()):
    rows = q(sql, params)
    return rows[0] if rows else None

def scalar(sql, params=()):
    r = q1(sql, params)
    return None if r is None else next(iter(r.values()))

def x(sql, params=()):
    """Run INSERT/UPDATE/DELETE and return the number of rows changed."""
    cur = conn().cursor()
    cur.execute(sql, tuple(params))
    return cur.rowcount

def insert(table, pk, **cols):
    """Insert one row and return its new identity value."""
    names = ", ".join(cols)
    marks = ", ".join("?" for _ in cols)
    cur = conn().cursor()
    if MODE == "demo":
        cur.execute(f"INSERT INTO {table} ({names}) VALUES ({marks})", tuple(cols.values()))
        return cur.lastrowid
    cur.execute(f"INSERT INTO {table} ({names}) OUTPUT INSERTED.{pk} VALUES ({marks})", tuple(cols.values()))
    return int(cur.fetchone()[0])

def now_str(): return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
def today(): return datetime.date.today()
