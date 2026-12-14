"""Run one .sql file against cookie_cats.duckdb and print every result.
Usage (from the repo root):  python py/run_sql.py sql/01_profile.sql
Plumbing only: it contains no analysis."""
import sys, pathlib, duckdb

DB = "cookie_cats.duckdb"

def run(path: str) -> None:
    text = pathlib.Path(path).read_text(encoding="utf-8")
    con = duckdb.connect(DB)
    for chunk in text.split(";"):
        lines = [l for l in chunk.splitlines() if l.strip() and not l.strip().startswith("--")]
        if not lines:
            continue
        cur = con.execute(chunk)
        if cur.description:
            print(cur.fetchdf().to_string(index=False))
            print()
    con.close()

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python py/run_sql.py sql/<file>.sql")
    run(sys.argv[1])
