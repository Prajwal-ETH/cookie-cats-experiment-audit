"""Run sql/02_data_tests.sql. Each test starts with a line '-- test: <name>' followed by ONE query.
A test passes when its query returns zero rows. Nonempty failures and empty test blocks
both produce a failure and exit code 1."""
import sys, re, pathlib, duckdb

DB = "cookie_cats.duckdb"
text = pathlib.Path("sql/02_data_tests.sql").read_text(encoding="utf-8")
blocks = re.split(r"(?m)^--\s*test:\s*", text)[1:]
if not blocks:
    sys.exit("No tests found. Add blocks that start with '-- test: <name>'.")
con = duckdb.connect(DB)
failed = 0
for b in blocks:
    name, _, sql = b.partition("\n")
    sql = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--")).strip().rstrip(";")
    if not sql:
        failed += 1
        print(f"FAIL  {name.strip()} (empty test block)")
        continue
    rows = con.execute(sql).fetchall()
    if rows:
        failed += 1
        print(f"FAIL  {name.strip()}  ({len(rows)} rows, first 3: {rows[:3]})")
    else:
        print(f"PASS  {name.strip()}")
con.close()
sys.exit(1 if failed else 0)
