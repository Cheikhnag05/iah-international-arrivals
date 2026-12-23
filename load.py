"""Load the CSV into SQL Server, run the SQL files, and export the views as CSV.

Connection settings come from MSSQL_HOST, MSSQL_USER, MSSQL_PASSWORD and MSSQL_DB.
"""
import csv
import os
import re
from pathlib import Path

import pymssql

ROOT = Path(__file__).parent
VIEWS = ["vw_hour_profile", "vw_monthly_trend", "vw_same_volume", "vw_hot_spots", "vw_missing_days"]


def connect():
    e = os.environ
    con = pymssql.connect(server=e.get("MSSQL_HOST", "localhost"), user=e["MSSQL_USER"],
                          password=e["MSSQL_PASSWORD"], database=e.get("MSSQL_DB", "tempdb"))
    con.autocommit(True)
    return con


def run_file(cur, path):
    for batch in re.split(r"(?im)^\s*GO\s*$", path.read_text()):
        if batch.strip():
            cur.execute(batch)


def main():
    with open(ROOT / "data/raw/iah_wait_times.csv", newline="") as f:
        rows = list(csv.reader(f))
    header, rows = rows[0], [tuple(r) for r in rows[1:]]
    if not all(re.fullmatch(r"\w+", c) for c in header):
        raise ValueError(f"unexpected column names: {header}")
    con = connect()
    cur = con.cursor()
    cur.execute("IF SCHEMA_ID('stg') IS NULL EXEC('CREATE SCHEMA stg')")
    cur.execute("DROP TABLE IF EXISTS stg.wait_times")
    cur.execute("CREATE TABLE stg.wait_times (" + ", ".join(f"[{c}] nvarchar(100)" for c in header) + ")")
    cur.executemany(f"INSERT INTO stg.wait_times VALUES ({', '.join(['%s'] * len(header))})", rows)
    for p in sorted((ROOT / "sql").glob("*.sql")):
        run_file(cur, p)
    out = ROOT / "data/powerbi"
    out.mkdir(parents=True, exist_ok=True)
    for name in VIEWS:
        cur.execute(f"SELECT * FROM dbo.{name} ORDER BY 1, 2" if name != "vw_missing_days" else f"SELECT * FROM dbo.{name}")
        with open(out / f"{name}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow([c[0] for c in cur.description])
            w.writerows(cur.fetchall())
    cur.execute("SELECT (SELECT COUNT(*) FROM stg.wait_times), (SELECT COUNT(*) FROM dbo.arrivals), (SELECT COUNT(*) FROM dbo.arrivals_rejects)")
    print("rows loaded, accepted, rejected:", cur.fetchone())


if __name__ == "__main__":
    main()
