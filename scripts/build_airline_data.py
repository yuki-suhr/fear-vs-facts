"""Build data/airline_data.json for the Airline Intelligence page.

Sources (all public, primary):
  - FAA Aircraft Registry (registry.faa.gov ReleasableAircraft.zip): MASTER + ACFTREF
  - SEC EDGAR XBRL company facts (data.sec.gov): 10-K annual income statement items
  - SkyWest Inc. 10-K filings (sec.gov): fleet-by-partner tables, Dec 31 each year
Usage: python scripts/build_airline_data.py <faa_dir> <sec_json_dir> <skywest_10k_dir>
"""
import glob, html, json, os, re, sys
import pandas as pd

faa_dir, sec_dir, tenk_dir = sys.argv[1:4]
OUT = {"built": pd.Timestamp.utcnow().strftime("%Y-%m-%d")}

# ---------- 1. FAA registry: fleet size, age, owner type by aircraft type ----------
m = pd.read_csv(f"{faa_dir}/MASTER.txt", dtype=str, encoding="utf-8-sig", encoding_errors="replace")
r = pd.read_csv(f"{faa_dir}/ACFTREF.txt", dtype=str, encoding="utf-8-sig", encoding_errors="replace")
m.columns = [c.strip() for c in m.columns]; r.columns = [c.strip() for c in r.columns]
x = m.merge(r[["CODE", "MODEL"]], left_on="MFR MDL CODE", right_on="CODE")
for c in ["MODEL", "NAME", "STATUS CODE", "YEAR MFR"]:
    x[c] = x[c].astype(str).str.strip()

def type_of(mo):
    rules = [("CL-600-2B19", "CRJ-200"), ("CL-600-2C11", "CRJ-550"), ("CL-600-2C10", "CRJ-700"),
             ("CL-600-2D24", "CRJ-900"), ("ERJ 170-1", "E170"), ("ERJ 170-2", "E175"),
             ("BD-500", "A220")]
    for p, t in rules:
        if mo.startswith(p): return t
    if re.match(r"(EMB|ERJ)-1[34]5", mo): return "ERJ-145"
    if re.match(r"737-[789]$|737-8200", mo): return "737 MAX"
    if re.match(r"737-[89][0-9A-Z]{2}", mo) or mo in ("737-800", "737-900ER"): return "737NG -800/900"
    if re.match(r"A32[01]-2[5-7]\dN", mo): return "A320neo fam."
    return None

x["type"] = x.MODEL.map(type_of)
x = x[x.type.notna() & (x["STATUS CODE"] == "V")].copy()   # V = valid registration
x["year"] = pd.to_numeric(x["YEAR MFR"], errors="coerce")
MAIN = r"^(AMERICAN AIRLINES|DELTA AIR LINES|UNITED AIRLINES|SOUTHWEST AIRLINES|ALASKA AIRLINES|JETBLUE|SPIRIT|FRONTIER|HAWAIIAN|ALLEGIANT|SUN COUNTRY|BREEZE)"
REG = r"^(SKYWEST|REPUBLIC|ENVOY|PSA|PIEDMONT|ENDEAVOR|MESA|AIR WISCONSIN|HORIZON|GOJET|COMMUTEAIR|EXPRESSJET|COMPASS)"
FIN = r"TRUST|BANK|WELLS FARGO|WILMINGTON|UMB |LEASING|AIRCASTLE|AERCAP|FINANCE|CREDIT|CAPITAL"
def owner_kind(n):
    if re.search(FIN, n) and not n.startswith("SKYWEST"): return "Bank / trust / lessor"
    if re.match(MAIN, n): return "Mainline airline"
    if re.match(REG, n): return "Regional airline"
    return "Other (charter, private)"
x["owner"] = x.NAME.map(owner_kind)
fleet = {}
for t, g in x.groupby("type"):
    fleet[t] = {"registered": int(len(g)), "avg_age": round(float((2026 - g.year).mean()), 1),
                "median_build_year": int(g.year.median()),
                "owners": {k: int(v) for k, v in g.owner.value_counts().items()}}
OUT["faa_fleet"] = fleet
OUT["faa_note"] = "FAA registry download " + OUT["built"] + "; valid registrations only. Registered owner is not always the operator (banks/trusts hold title for financiers)."

# ---------- 2. SEC XBRL: annual income statement items ----------
NAMES = {"0000027904": "Delta", "0000100517": "United", "0000006201": "American", "0000092380": "Southwest",
         "0000766421": "Alaska", "0001158463": "JetBlue", "0000793733": "SkyWest"}
KIND = {"SkyWest": "Regional"}
REV = ["RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "Revenues"]
def annual(g, tag):
    o = {}
    for u in g.get(tag, {}).get("units", {}).get("USD", []):
        f = u.get("frame", "")
        if u.get("form") == "10-K" and re.fullmatch(r"CY\d{4}", f): o[int(f[2:])] = u["val"]
    return o
fin = {}
for f in glob.glob(f"{sec_dir}/*.json"):
    cik = os.path.basename(f)[:10]
    if cik not in NAMES: continue
    g = json.load(open(f))["facts"].get("us-gaap", {})
    rev = {}
    for t in REV:
        for y, v in annual(g, t).items(): rev.setdefault(y, v)
    op = annual(g, "OperatingIncomeLoss"); fuel = annual(g, "FuelCosts")
    lab = annual(g, "LaborAndRelatedExpense"); mx = annual(g, "AircraftMaintenanceMaterialsAndRepairs")
    rows = {}
    for y in range(2019, 2026):
        if y in rev and y in op:
            rows[y] = {"revenue_bn": round(rev[y] / 1e9, 2), "op_income_bn": round(op[y] / 1e9, 3),
                       "op_margin_pct": round(100 * op[y] / rev[y], 1),
                       "fuel_pct_rev": round(100 * fuel[y] / rev[y], 1) if y in fuel else None,
                       "labor_pct_rev": round(100 * lab[y] / rev[y], 1) if y in lab else None,
                       "maint_pct_rev": round(100 * mx[y] / rev[y], 1) if y in mx else None}
    fin[NAMES[cik]] = {"kind": KIND.get(NAMES[cik], "Mainline"), "years": rows}
OUT["sec_financials"] = fin

# ---------- 3. SkyWest 10-K fleet tables (aircraft in scheduled service, Dec 31) ----------
sky = {}
for f in sorted(glob.glob(f"{tenk_dir}/skyw_*.htm")):
    filed = int(re.search(r"(\d{4})", os.path.basename(f)).group(1)); ye = filed - 1
    t = html.unescape(re.sub(r"<[^>]+>", " ", open(f, errors="ignore").read())).replace("​", " ")
    t = re.sub(r"\s+", " ", t)
    m1 = re.search(r"E175 CRJ900 CRJ700(?:/CRJ550)? CRJ200 Total (.{0,700}?Total Fleet[ \d—]+)", t)
    m2 = re.search(r"CRJ200 CRJ700 CRJ900 E175 Total (.{0,600}?)(?: \*| We conduct| SkyWest Airlines conducts)", t)
    if m1:
        cols = ["E175", "CRJ900", "CRJ700/550", "CRJ200", "Total"]; body = m1.group(1)
    elif m2:
        cols = ["CRJ200", "CRJ700/550", "CRJ900", "E175", "Total"]; body = m2.group(1)
    else:
        continue
    rows = {}
    for lab, nums in re.findall(r"([A-Za-z][A-Za-z \-\(\)\d]*?) ((?:[\d—]+ ){4}[\d—]+)", body + " "):
        lab = re.sub(r"\(\d\)|\*+", "", lab).strip()
        vals = [0 if v == "—" else int(v) for v in nums.split()]
        rows[lab] = dict(zip(cols, vals))
    sky[ye] = rows
OUT["skywest_fleet"] = sky
OUT["skywest_note"] = "SkyWest Inc. 10-K fleet tables, as of Dec 31. 2016-2018 tables list in-service aircraft only."
json.dump(OUT, open("data/airline_data.json", "w"), indent=1)
print(json.dumps({k: (list(v) if isinstance(v, dict) else v) for k, v in OUT.items()}, indent=0)[:1500])
for y, rws in sky.items(): print(y, {k: (v.get("CRJ200"), v.get("E175")) for k, v in rws.items()})
