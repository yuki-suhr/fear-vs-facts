"""Runs sql/analysis.sql in DuckDB on the site data and saves results to data/sql_results.md."""
import json, os, duckdb, pandas as pd
ROOT = os.path.join(os.path.dirname(__file__), "..")
d = json.load(open(os.path.join(ROOT, "data", "site_data.json")))
yearly, crashes = pd.DataFrame(d["yearly"]), pd.DataFrame(d["airline_events"])
con = duckdb.connect()
con.register("yearly", yearly); con.register("crashes", crashes)
sql = open(os.path.join(ROOT, "sql", "analysis.sql")).read()
out = ["# SQL results\n", f"_Auto-generated {d['updated']} by scripts/run_sql.py_\n"]
for block in [b.strip() for b in sql.split(";") if "SELECT" in b]:
    block = block[block.index("-- Q"):] if "-- Q" in block else block
    title = next((l[3:] for l in block.splitlines() if l.startswith("-- Q")), "Query")
    res = con.execute("\n".join(l for l in block.splitlines() if not l.startswith("--"))).df()
    out += [f"\n## {title}\n", "```sql", block, "```\n", res.to_markdown(index=False), ""]
open(os.path.join(ROOT, "data", "sql_results.md"), "w").write("\n".join(out))
print("wrote data/sql_results.md")
