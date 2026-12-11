"""Run this first if the app can not reach SQL Server:  python check_connection.py
It lists the installed ODBC drivers, tries the server from config.ini, and then tries common server names."""
import sys
try:
    import pyodbc
except ImportError:
    print("pyodbc is not installed. Run:  python -m pip install -r requirements.txt"); sys.exit(1)
import db

print("Installed ODBC drivers:")
for d in pyodbc.drivers(): print("   -", d)
if not any(d.startswith("ODBC Driver") for d in pyodbc.drivers()):
    print("\n!! No 'ODBC Driver 17/18 for SQL Server' found. Install 'ODBC Driver 18 for SQL Server' from Microsoft:")
    print("   https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server")

def try_server(server):
    old = db.CFG.get("database", "server")
    db.CFG.set("database", "server", server)
    try:
        con = pyodbc.connect(db.mssql_connection_string(), timeout=5)
        n = con.cursor().execute("SELECT COUNT(*) FROM Users").fetchone()[0]
        con.close(); return True, f"connected, Users table has {n} rows"
    except Exception as e:
        return False, str(e).replace("\n", " ")[:220]
    finally:
        db.CFG.set("database", "server", old)

configured = db.cfg("database", "server", "localhost")
print(f"\nTrying the server from config.ini: {configured}")
okc, msg = try_server(configured); print("  ", "OK -" if okc else "FAILED -", msg)
if okc:
    print("\nAll good. Start the app with run.bat (or: python app.py)."); sys.exit(0)
print("\nTrying other common server names:")
for s in ["localhost", ".", "(local)", r".\SQLEXPRESS", r"localhost\SQLEXPRESS", r"(localdb)\MSSQLLocalDB"]:
    if s == configured: continue
    good, m = try_server(s); print(f"   {s:28s}", "OK -" if good else "no  -", m[:90])
    if good:
        print(f"\n>> Put   server = {s}   in config.ini and run again."); sys.exit(0)
print("""
No server answered. Check:
  1. SQL Server is running (open SSMS and connect).
  2. In SSMS, look at the 'Server name' you connect with and copy it into config.ini (server = ...).
  3. The database ExperimentLogbook exists: run 01_create_schema.sql and 02_seed_data.sql in SSMS.
  4. If you use SQL Server Authentication, set authentication = sql, username and password in config.ini.""")
