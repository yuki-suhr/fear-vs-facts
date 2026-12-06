"""Stops bad data from going live. Exits with an error if site_data.json looks wrong."""
import json, os, sys
d = json.load(open(os.path.join(os.path.dirname(__file__), "..", "data", "site_data.json")))
errors = []
def check(ok, msg):
    if not ok: errors.append(msg)
y = {r["year"]: r for r in d.get("yearly", [])}
check(len(y) >= 25, f"expected 25+ years, got {len(y)}")
check(min(y, default=0) <= 1996, "data should start by 1996")
for yr, r in y.items():
    if yr < 2026:
        check(500 <= r["all_accidents"] <= 5000, f"{yr}: all_accidents {r['all_accidents']} out of range")
        check(r["fatal_accidents"] <= r["all_accidents"], f"{yr}: more fatal than total accidents")
    check(r["airline_deaths"] >= 0, f"{yr}: negative deaths")
check(y.get(2001, {}).get("airline_deaths", 0) >= 500, "2001 airline deaths missing (9/11)")
ev = d.get("airline_events", [])
check(len(ev) >= 500, f"expected 500+ airline events, got {len(ev)}")
check(all({"ntsb_no", "date", "deaths"} <= e.keys() for e in ev), "airline event missing fields")
check(len(d.get("attention", [])) >= 100, "attention data missing")
check(all(str(n.get("url", "")).startswith(("http://", "https://")) for n in d.get("news", [])), "news item with a non-web link")
if errors:
    print("DATA CHECK FAILED:\n- " + "\n- ".join(errors)); sys.exit(1)
print("data check passed")
