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

# ---------- 4. FAA registry history: US-registered aircraft at each year end ----------
# One aircraft = one serial number. Start = airworthiness date; end = cancel date in DEREG (if not valid today).
def rd(f, **kw):
    t = pd.read_csv(f"{faa_dir}/{f}", dtype=str, encoding="utf-8-sig", encoding_errors="replace", index_col=False, **kw)
    t.columns = [c.strip().replace("-", " ") for c in t.columns]; return t
ref = r.copy(); ref.columns = [c.replace("-", " ") for c in ref.columns]
ref["htype"] = ref.MODEL.astype(str).str.strip().map(lambda mo: "CRJ-200" if mo.startswith("CL-600-2B19") else "CRJ-700/550" if mo.startswith("CL-600-2C1") else "CRJ-900" if mo.startswith("CL-600-2D24") else "E170" if mo.startswith("ERJ 170-1") else "E175" if mo.startswith("ERJ 170-2") else "ERJ-145" if re.match(r"(EMB|ERJ)-1[34]5", mo) else None)
ref = ref[ref.htype.notna()][["CODE", "htype"]]
def span(t, cancel):
    t = t.merge(ref, left_on="MFR MDL CODE", right_on="CODE")
    return pd.DataFrame({"sn": t["SERIAL NUMBER"].str.strip(), "type": t.htype,
        "start": pd.to_datetime(t["AIR WORTH DATE"].str.strip(), format="%Y%m%d", errors="coerce"),
        "end": pd.to_datetime(t["CANCEL DATE"].str.strip(), format="%Y%m%d", errors="coerce") if cancel else pd.NaT,
        "valid": (t["STATUS CODE"].str.strip() == "V") if not cancel else False})
mm = m.copy(); mm.columns = [c.replace("-", " ") for c in mm.columns]
a = pd.concat([span(mm, False), span(rd("DEREG.txt", on_bad_lines="skip", engine="python"), True)])
sp = a.groupby(["type", "sn"]).agg(start=("start", "min"), end=("end", "max"), active=("valid", "max"))
sp.loc[sp.active.astype(bool), "end"] = pd.NaT
hist = {}
for y in range(2005, 2026):
    t = pd.Timestamp(f"{y}-12-31"); on = sp[(sp.start <= t) & (sp.end.isna() | (sp.end > t))]
    hist[y] = {k: int(v) for k, v in on.groupby(level="type").size().items()}
OUT["faa_history"] = hist

# ---------- 5. Regional fleets flown for American, Delta, United (10-K "Regional" fleet tables) ----------
# Transcribed by hand from each 10-K (Item 2, Properties), as of Dec 31. ERJ-145 includes ERJ-140 (American 2019: 46). CRJ-550 = CRJ-700 rebuilt with 50 seats.
OUT["big3_regional"] = {
 "2019": {"American Eagle": {"CRJ-200": 19, "CRJ-700": 121, "CRJ-900": 126, "E175": 175, "ERJ-145": 164},
          "Delta Connection": {"CRJ-200": 117, "CRJ-700": 34, "CRJ-900": 161, "E170": 22, "E175": 108},
          "United Express": {"CRJ-200": 133, "CRJ-700": 47, "CRJ-550": 18, "E170": 38, "E175": 170, "ERJ-145": 175}},
 "2025": {"American Eagle": {"CRJ-700": 122, "CRJ-900": 86, "E170": 56, "E175": 232, "ERJ-145": 71},
          "Delta Connection": {"CRJ-700": 24, "CRJ-900": 157, "E170": 11, "E175": 133},
          "United Express": {"CRJ-200": 30, "CRJ-700": 10, "CRJ-550": 80, "E170": 4, "E175": 241, "ERJ-145": 59}}}
OUT["big3_operators_2025"] = {  # aircraft by operating company and brand, Dec 31 2025
 "Envoy": {"American Eagle": 179}, "PSA": {"American Eagle": 146}, "Piedmont": {"American Eagle": 71},
 "Endeavor": {"Delta Connection": 144},
 "Republic": {"American Eagle": 89, "Delta Connection": 57, "United Express": 66},
 "SkyWest": {"American Eagle": 82, "Delta Connection": 124, "United Express": 185},
 "Mesa": {"United Express": 60}, "CommuteAir": {"United Express": 59}, "GoJet": {"United Express": 54}}
OUT["big3_owned_by_brand_2025"] = {"American Eagle": [396, 567], "Delta Connection": [205, 325], "United Express": [196, 424]}
OUT["big3_note"] = "American, Delta and United 10-K filings (FY2019 filed Feb 2020; FY2025 filed Feb 2026), regional fleet tables."

json.dump(OUT, open("data/airline_data.json", "w"), indent=1)
print(json.dumps({k: (list(v) if isinstance(v, dict) else v) for k, v in OUT.items()}, indent=0)[:1500])
for y, rws in sky.items(): print(y, {k: (v.get("CRJ200"), v.get("E175")) for k, v in rws.items()})
