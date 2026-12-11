Physics and Neuroscience Experiment Logbook - CSAI 202 Project Phase 2
Raghad Ibrahim Mahmoud Younes - 202400751 - Fall 2026

SETUP (SQL Server mode)
1. Install Python 3.10+ and "ODBC Driver 18 for SQL Server".
2. In SSMS run database/01_create_schema.sql, then database/02_seed_data.sql.
   (03_queries.sql holds the 57 labelled queries; optional.)
   Optional backup: right-click ExperimentLogbook > Tasks > Back Up > Full.
3. Edit config.ini: set server = the name you use in SSMS (localhost, .\SQLEXPRESS ...).
4. Double-click run.bat (or: pip install -r requirements.txt ; python app.py)
   Open http://127.0.0.1:5000
   Trouble connecting? run: python check_connection.py

DEMO MODE (no SQL Server needed): double-click run_demo.bat

ACCOUNTS
 admin / Admin@123
 hana.mostafa (instructor) / Pass@1234
 mostafa.ibrahim (student) / Pass@1234
