"""Rewrites the Key findings table in README.md from data/site_data.json."""
import json, os, re
ROOT = os.path.join(os.path.dirname(__file__), "..")
d = json.load(open(os.path.join(ROOT, "data", "site_data.json")))
y = [r for r in d["yearly"] if r["year"] < int(d["updated"][:4])]
f, l = y[0], y[-1]
pct = lambda a, b: f"{round((b / a - 1) * 100):+d}%".replace("-", "−")
zero = sum(r["airline_deaths"] == 0 for r in y)
prev = [r["year"] for r in y[:-1] if r["airline_deaths"] >= l["airline_deaths"]]
table = "\n".join([
    f"_Data {f['year']}–{l['year']}, updated {d['updated']}_\n",
    "| Finding | Number |", "|---|---|",
    f"| All US aviation accidents | **{pct(f['all_accidents'], l['all_accidents'])}** ({f['all_accidents']:,} → {l['all_accidents']:,} a year) |",
    f"| Fatal accidents | **{pct(f['fatal_accidents'], l['fatal_accidents'])}** ({f['fatal_accidents']:,} → {l['fatal_accidents']:,}) |",
    f"| Years with zero US airline deaths | **{zero} of {len(y)}** |",
    f"| {l['year']} US airline deaths | **{l['airline_deaths']}**" + (f", the most since {prev[-1]}" if prev and l["airline_deaths"] else "") + " |",
    f"| {l['year']} airline accidents per million flights | **{l.get('airline_accidents_per_m_flights')}** ({f['year']}: {f.get('airline_accidents_per_m_flights')}) |",
])
p = os.path.join(ROOT, "README.md")
s = open(p).read()
s = re.sub(r"(<!-- FINDINGS:START.*?-->\n).*?(<!-- FINDINGS:END -->)", lambda m: m.group(1) + table + "\n" + m.group(2), s, flags=re.S)
open(p, "w").write(s)
print("README findings updated")
