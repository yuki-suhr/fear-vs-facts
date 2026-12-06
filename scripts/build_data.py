"""Builds the website's data files from official NTSB data + public attention + news.
Run weekly by GitHub Actions (.github/workflows/update.yml)."""
import io, json, os, re, subprocess, sys, urllib.request, zipfile, datetime as dt
import pandas as pd

DATA = os.path.join(os.path.dirname(__file__), "..", "data")
START = 1996
UA = {"User-Agent": "fear-vs-facts-portfolio/1.0"}

def get(url, timeout=120):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()

def is_charter(far):
    return any(x.strip().lstrip("0").upper() == "135" for x in str(far).split(","))

REGIONAL = r"envoy|psa air|skywest|republic|endeavor|piedmont|air wisconsin|mesa air|horizon air|gojet|expressjet|compass air|colgan|pinnacle|comair|american eagle|atlantic southeast|trans states|chautauqua|shuttle america|mesaba|express ?jet|continental express|delta connection|united express|us airways express|air midwest|corporate airlines|cape air"
CARGO = r"fedex|federal express|\bups\b|atlas air|kalitta|polar air|abx|air transport int|southern air|amerijet|western global|emery|airborne express|evergreen int|national airlines|cargo|freight"

def carrier_type(airline, charter, oper):
    o = str(oper).lower()
    if airline:
        if re.search(CARGO, o): return "Cargo airline"
        if re.search(REGIONAL, o): return "Regional airline"
        return "Major airline (big jets)"
    return "Commuter / charter (Part 135)" if charter else ""

def is_airline(far):
    return any(x.strip().lstrip("0").upper() == "121" for x in str(far).split(","))

# ---------- 1. NTSB accidents ----------
def nice_name(x):
    """'AMERICAN AIRLINES INC' -> 'American Airlines'"""
    x = x.strip().rstrip(",. ")
    parts = re.split(r"\s+d/?b/?a\s+", x.strip(), flags=re.I)
    if len(parts) == 2: return nice_name(parts[0]) + " (as " + nice_name(parts[1]) + ")"
    x = re.sub(r"[,.]?\s+(INC|INCORPORATED|LLC|CO|CORP|CORPORATION|LTD|DBA)\.?$", "", x.strip(), flags=re.I)
    if x.isupper() or x.islower():
        x = " ".join(w if w in KEEP_UPPER else w.capitalize() for w in x.upper().split())
    return ALIASES.get(x, x)
ALIASES = {"United Air Lines": "United Airlines", "Federal Express": "FedEx", "United Parcel Service": "UPS", "UPS Airlines": "UPS", "Fedex": "FedEx", "Jetblue Airways": "JetBlue Airways", "Delta Airlines": "Delta Air Lines"}
# Older NTSB records with a blank operator field: filled from the NTSB case reports
KNOWN_OPERATORS = {"DCA02MA001": "American Airlines (flight 587)", "DCA96MA070": "Trans World Airlines (TWA flight 800)",
    "DCA96MA054": "ValuJet (flight 592)", "DCA99MA060": "American Airlines (flight 1420)", "DCA96MA068": "Delta Air Lines (flight 1288)",
    "DCA98MA015": "United Airlines (flight 826)", "DCA00MA026": "Emery Worldwide (flight 17)", "DCA06MA009": "Southwest Airlines (flight 1248)"}
KEEP_UPPER = {"UPS", "FedEx".upper(), "ATA", "USA", "US", "DHL", "ABX", "PSA", "ATI", "DOD", "II"}

def ntsb_from_mdb(zip_id):
    """Official NTSB database. avall.zip = 2008-today, Pre2008.zip = 1982-2007. Needs mdbtools."""
    folder = f"/tmp/ntsb_{zip_id}"
    zipfile.ZipFile(io.BytesIO(get(f"https://data.ntsb.gov/avdata/FileDirectory/DownloadFile?fileID={zip_id}.zip", 900))).extractall(folder)
    mdb = next(os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".mdb"))
    def table(name):
        out = subprocess.run(["mdb-export", "-D", "%Y-%m-%d", mdb, name], capture_output=True, text=True, check=True).stdout
        t = pd.read_csv(io.StringIO(out), dtype=str); t.columns = t.columns.str.lower(); return t
    ev, ac = table("events"), table("aircraft")
    print("events cols:", list(ev.columns)); print("aircraft cols:", list(ac.columns))
    def col(t, *names):
        for n in names:
            if n in t.columns: return t[n].fillna("").astype(str).str.strip()
        return pd.Series("", index=t.index)
    far = ac.groupby("ev_id")["far_part"].apply(lambda s: ",".join(s.dropna().astype(str)))
    name, dba = col(ac, "oper_name").map(nice_name), col(ac, "oper_dba").map(nice_name)
    ac["oper"] = name.where(~((dba != "") & (dba.str.lower() != name.str.lower())), name + " (as " + dba + ")").where(name != "", dba)
    ac["plane"] = (col(ac, "acft_make") + " " + col(ac, "acft_model")).str.strip()
    oper = ac.groupby("ev_id")["oper"].apply(lambda s: " / ".join(x for x in dict.fromkeys(s) if x))
    plane = ac.groupby("ev_id")["plane"].apply(lambda s: " / ".join(x for x in dict.fromkeys(s) if x))
    cause = pd.Series(dtype=str)
    try:
        nr = table("narratives")
        cause = nr.groupby("ev_id")["narr_cause"].apply(lambda s: " ".join(s.dropna().astype(str)))
    except Exception as e:
        print("narratives skipped:", e, file=sys.stderr)
    cats = pd.Series(dtype=str); top = pd.Series(dtype=str)
    try:
        fd = table("findings"); print("findings cols:", list(fd.columns))
        fd = fd[col(fd, "cause_factor").str.upper() == "C"]
        desc = col(fd, "finding_description")
        fd["cat"] = desc.map(cause_category); fd["spec"] = desc
        cats = fd.groupby("ev_id")["cat"].apply(lambda s: "|".join(sorted(set(s))))
        top = fd.groupby("ev_id")["spec"].apply(lambda s: "|".join(dict.fromkeys(s)))
    except Exception as e:
        print("findings skipped:", e, file=sys.stderr)
    phase = pd.Series(dtype=str); occ = pd.Series(dtype=str)
    try:
        sq = table("events_sequence")
        sq = sq[col(sq, "defining_ev") == "1"].copy()
        desc = col(sq, "occurrence_description")
        # phase label = longest common start of all descriptions with the same phase code
        import os.path as _p
        lab = desc.groupby(sq["phase_no"]).agg(lambda s: _p.commonprefix(list(s.unique())).strip())
        sq["phase"] = sq["phase_no"].map(lab).fillna("").map(phase_group)
        sq["event"] = [d[len(lab.get(pn, "")):].strip() if lab.get(pn, "") else d for d, pn in zip(desc, sq["phase_no"])]
        sq = sq.drop_duplicates("ev_id")
        phase = sq.set_index("ev_id")["phase"]; occ = sq.set_index("ev_id")["event"]
    except Exception as e:
        print("events_sequence skipped:", e, file=sys.stderr)
    destroyed = ac.groupby("ev_id")["damage"].apply(lambda s: (s.fillna("").str.upper() == "DEST").any()) if "damage" in ac.columns else pd.Series(dtype=bool)
    num = lambda c: pd.to_numeric(col(ev, c), errors="coerce").fillna(0)
    ev = ev[ev["ev_country"].fillna("USA").str.upper().isin(["USA", "US"])]
    t = col(ev, "ev_time").str.zfill(4)
    return pd.DataFrame({
        "date": pd.to_datetime(ev["ev_date"], errors="coerce"),
        "type": ev["ev_type"].str.upper(),
        # deaths aboard + deaths on the ground (e.g. UPS 2976 in Louisville)
        "fatal": pd.to_numeric(ev["inj_tot_f"], errors="coerce").fillna(0) + pd.to_numeric(col(ev, "inj_f_grnd"), errors="coerce").fillna(0),
        "airline": ev["ev_id"].map(far).fillna("").map(is_airline),
        "charter": ev["ev_id"].map(far).fillna("").map(is_charter),
        "ntsb_no": col(ev, "ntsb_no"),
        "time": ((t.str[:2] + ":" + t.str[2:]).where(t.str.match(r"^\d{4}$"), "") + " " + col(ev, "ev_tmzn")).str.strip(),
        "place": (col(ev, "ev_city") + ", " + col(ev, "ev_state")).str.strip(", "),
        "operator": ev["ev_id"].map(oper).fillna("").where(lambda o: o != "", col(ev, "ntsb_no").map(KNOWN_OPERATORS)).fillna(""),
        "aircraft": ev["ev_id"].map(plane).fillna(""),
        "cause": ev["ev_id"].map(cause).fillna("").str.slice(0, 600),
        "cause_cats": ev["ev_id"].map(cats).fillna(""),
        "cause_specs": ev["ev_id"].map(top).fillna(""),
        "phase": ev["ev_id"].map(phase).fillna(""),
        "occurrence": ev["ev_id"].map(occ).fillna(""),
        "aboard": num("inj_tot_f") + num("inj_tot_s") + num("inj_tot_m") + num("inj_tot_n"),
        "fatal_aboard": num("inj_tot_f"),
        "destroyed": ev["ev_id"].map(destroyed).fillna(False).astype(bool),
    })

def cause_category(desc):
    """Groups NTSB 'finding' text (e.g. 'Personnel issues-Action/decision-...') into plain categories."""
    d = desc.lower()
    if "atc" in d or "air traffic" in d or "controller" in d: return "Air traffic control"
    if d.startswith("personnel"): return "Pilot / crew / people"
    if d.startswith("aircraft"):
        # 'Aircraft oper/perf/capability' = control/speed not maintained (how the plane was flown), not a broken part
        return "Plane handling (control, speed)" if "oper/perf/capability" in d else "Aircraft / mechanical"
    if d.startswith("environmental"):
        return "Weather / turbulence" if any(w in d for w in ("weather", "turbulence", "wind", "icing", "convective", "precip", "visib", "thunder", "wind shear")) else "Environment (birds, terrain, other)"
    if d.startswith("organizational"): return "Organization (airline, FAA, maintenance shop)"
    return "Not determined / other"

PHASES = ["Standing / parked", "Taxi", "Takeoff", "Initial climb", "Cruise (enroute)", "Maneuvering", "Approach", "Landing", "Emergency / uncontrolled descent", "Other / unknown"]
def phase_group(label):
    l = label.lower()
    for key, name in [("standing", "Standing / parked"), ("prior to flight", "Standing / parked"), ("pushback", "Taxi"), ("taxi", "Taxi"),
                      ("takeoff", "Takeoff"), ("initial climb", "Initial climb"), ("enroute", "Cruise (enroute)"), ("maneuvering", "Maneuvering"),
                      ("approach", "Approach"), ("landing", "Landing"), ("descent", "Emergency / uncontrolled descent")]:
        if l.startswith(key): return name
    return "Other / unknown"

NINE_ELEVEN = {"DCA01MA060", "DCA01MA063", "DCA01MA064", "DCA01MA065"}

def ntsb_from_csv(path):
    """History file (1962-2026 snapshot of NTSB data) kept in the repo for pre-2008 years."""
    d = pd.read_csv(path, dtype=str)
    d = d[d["Country"] == "United States"]
    return pd.DataFrame({
        "date": pd.to_datetime(d["EventDate"], errors="coerce", utc=True).dt.tz_localize(None),
        "type": d["EventType"].str.upper(),
        "fatal": pd.to_numeric(d["FatalInjuryCount"], errors="coerce").fillna(0),
        "airline": d["FAR"].fillna("").map(is_airline),
        "charter": d["FAR"].fillna("").map(is_charter),
        "ntsb_no": d["NtsbNo"].fillna(""),
        "time": pd.to_datetime(d["EventDate"], errors="coerce", utc=True).dt.strftime("%H:%M UTC").fillna(""),
        "place": "", "operator": "", "cause": "", "cause_cats": "", "cause_specs": "", "phase": "", "occurrence": "",
        "aboard": 0, "fatal_aboard": 0, "destroyed": False,
        "aircraft": (d["Make"].fillna("") + " " + d["Model"].fillna("")).str.strip(),
    })

def build_ntsb():
    hist = ntsb_from_csv(os.path.join(DATA, "ntsb_history.csv"))
    try:
        new = ntsb_from_mdb("avall")
        print("NTSB: official 2008+ database loaded, rows", len(new))
        cut = new["date"].min()
        try:
            old = ntsb_from_mdb("Pre2008")
            print("NTSB: official pre-2008 database loaded, rows", len(old))
            old = old[old["date"] < cut]
        except Exception as e:
            print("Pre2008 failed, using history file:", e, file=sys.stderr)
            old = hist[hist["date"] < cut]
        df = pd.concat([old, new])
    except Exception as e:  # keep the site working if NTSB is down
        print("NTSB download failed, using history file only:", e, file=sys.stderr)
        df = hist
    df = df[df["date"].dt.year >= START]
    df["year"] = df["date"].dt.year
    acc = df[df["type"] == "ACC"]
    yearly = pd.DataFrame({
        "all_accidents": acc.groupby("year").size(),
        "fatal_accidents": acc[acc["fatal"] > 0].groupby("year").size(),
        "airline_accidents": acc[acc["airline"]].groupby("year").size(),
        "airline_deaths": acc[acc["airline"]].groupby("year")["fatal"].sum(),
    }).fillna(0).astype(int).reset_index()
    dep = us_departures()
    yearly["us_departures"] = yearly["year"].map(dep)
    yearly["departures_estimated"] = yearly["us_departures"].isna()
    yearly["us_departures"] = yearly["us_departures"].ffill()
    yearly["airline_accidents_per_m_flights"] = (yearly["airline_accidents"] / yearly["us_departures"] * 1e6).round(2)
    yearly["airline_deaths_per_m_flights"] = (yearly["airline_deaths"] / yearly["us_departures"] * 1e6).round(2)
    # ---- phase of flight (2008+, NTSB 'defining event') ----
    ph = acc[(acc["date"].dt.year >= 2008) & (acc["phase"] != "")]
    def shares(sub):
        c = sub["phase"].value_counts()
        return {k: round(c.get(k, 0) * 100 / max(len(sub), 1), 1) for k in PHASES}
    phases = {"airline": {"n": int(ph["airline"].sum()), "pct": shares(ph[ph["airline"]])},
              "all": {"n": int(len(ph)), "pct": shares(ph)},
              "airline_fatal_by_phase": ph[ph["airline"] & (ph["fatal"] > 0)]["phase"].value_counts().to_dict(),
              "airline_top_events": ph[ph["airline"]].groupby(["phase", "occurrence"]).size().sort_values(ascending=False).head(10).reset_index().rename(columns={0: "accidents"}).to_dict("records")}
    # runway incursions, midair / ground collisions, and ATC-caused accidents
    ri = acc[acc["airline"] & ((acc["occurrence"].str.contains("incursion|Midair|collision during takeoff/land|Ground collision", case=False, regex=True)) | acc["cause_cats"].str.contains("Air traffic control"))]
    phases["conflicts"] = [{"date": r.date.strftime("%Y-%m-%d"), "operator": r.operator, "place": r.place, "event": r.occurrence, "atc_cause": "Air traffic control" in r.cause_cats, "deaths": int(r.fatal), "ntsb_no": r.ntsb_no} for r in ri.sort_values("date", ascending=False).itertuples()]
    # ---- survivability: serious airline accidents (destroyed or fatal), excluding 9/11 hijackings ----
    sv = acc[acc["airline"] & (acc["destroyed"] | (acc["fatal"] > 0)) & (acc["aboard"] > 0) & ~acc["ntsb_no"].isin(NINE_ELEVEN)].copy()
    sv["period"] = (sv["date"].dt.year - START) // 5 * 5 + START
    g = sv.groupby("period").agg(accidents=("ntsb_no", "count"), aboard=("aboard", "sum"), died=("fatal_aboard", "sum"))
    g["survived_pct"] = (100 - g["died"] * 100 / g["aboard"]).round(1)
    survival = [{"period": f"{int(p)}–{int(p) + 4}", **{k: (float(v) if k == "survived_pct" else int(v)) for k, v in r.items()}} for p, r in g.iterrows()]
    # ---- big jets vs regional vs cargo vs commuter/charter ----
    ct = acc.assign(ctype=[carrier_type(a, c, o) for a, c, o in zip(acc["airline"], acc["charter"], acc["operator"])])
    ct = ct[(ct["ctype"] != "") & ~ct["ntsb_no"].isin(NINE_ELEVEN)].copy()
    ct["decade"] = ct["year"].map(lambda y: "1996–2005" if y <= 2005 else "2006–2015" if y <= 2015 else "2016–today")
    carriers = [{"type": t, "decade": dcd, "accidents": int(len(g)), "fatal_accidents": int((g["fatal"] > 0).sum()), "deaths": int(g["fatal"].sum())}
                for (t, dcd), g in ct.groupby(["ctype", "decade"])]
    print("phases:", json.dumps(phases)[:1500]); print("survival:", survival); print("carriers:", carriers)
    causes = {}
    has = acc[(acc["cause_cats"] != "") & (acc["date"].dt.year >= 2008)]
    for name, sub in [("airline", has[has["airline"]]), ("all", has)]:
        c = sub["cause_cats"].str.split("|").explode().value_counts()
        causes[name] = {"n": int(len(sub)), "pct": {k: round(v * 100 / len(sub), 1) for k, v in c.items()}}
    spec = has[has["airline"]]["cause_specs"].str.split("|").explode().value_counts().head(8)
    causes["airline_top_findings"] = [{"finding": k, "accidents": int(v)} for k, v in spec.items()]
    print("causes:", json.dumps(causes)[:1500])
    al = df[df["airline"]]
    monthly = al.groupby(al["date"].dt.strftime("%Y-%m")).size().rename("airline_events").reset_index().rename(columns={"date": "month"})
    ev = acc[acc["airline"]].sort_values("date", ascending=False)
    events = [{"ntsb_no": r.ntsb_no, "date": r.date.strftime("%Y-%m-%d"), "time": r.time, "place": r.place,
               "operator": r.operator, "aircraft": r.aircraft, "deaths": int(r.fatal), "cause": r.cause, "cause_type": r.cause_cats.replace("|", ", ")}
              for r in ev.itertuples()]
    return yearly, monthly, df["date"].max().strftime("%Y-%m-%d"), events, causes, phases, survival, carriers

# ---------- 1b. US airline flights per year (World Bank / ICAO) for rates ----------
FALLBACK_DEP = {1996: 8031800, 1997: 7942900, 1998: 7824400, 1999: 8511400, 2000: 8820878, 2001: 8535240, 2002: 8038761,
    2003: 7789108, 2004: 9566226, 2005: 9969599, 2006: 9738983, 2007: 9815504, 2008: 9054478, 2009: 9182363, 2010: 10095197,
    2011: 10057768, 2012: 9864360, 2013: 9745498, 2014: 9556324, 2015: 9498668, 2016: 9640591, 2017: 9639096, 2018: 9880509,
    2019: 10099031, 2020: 6175504, 2021: 8005775, 2022: 8843778, 2023: 9267193}
def us_departures():
    try:
        rows = json.loads(get("https://api.worldbank.org/v2/country/USA/indicator/IS.AIR.DPRT?format=json&per_page=100"))[1]
        dep = {int(r["date"]): r["value"] for r in rows if r["value"]}
        return {**FALLBACK_DEP, **dep}
    except Exception as e:
        print("World Bank failed, using saved departures:", e, file=sys.stderr); return FALLBACK_DEP

# ---------- 2. Public attention (Wikipedia page views, since mid-2015) ----------
def build_attention():
    end = dt.date.today().strftime("%Y%m01")
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
           f"List_of_accidents_and_incidents_involving_commercial_aircraft/monthly/20150701/{end}")
    items = json.loads(get(url))["items"]
    return [{"month": i["timestamp"][:4] + "-" + i["timestamp"][4:6], "views": i["views"]} for i in items]

# ---------- 2b. Worldwide rates (Our World in Data, from Aviation Safety Network + ICAO) ----------
def build_world():
    def owid(slug):
        t = pd.read_csv(io.BytesIO(get(f"https://ourworldindata.org/grapher/{slug}.csv?v=1&csvType=full&useColumnShortNames=false")))
        t = t[t["Entity"] == "World"]; return t.set_index("Year")[t.columns[-1]]
    a, b = owid("fatal-airliner-accidents-per-million-flights"), owid("aviation-fatalities-per-million-passengers")
    w = pd.DataFrame({"a": a, "b": b}).dropna(); w = w[w.index >= START]
    return [{"year": int(y), "fatal_accidents_per_m_flights": round(r.a, 3), "deaths_per_m_passengers": round(r.b, 3)} for y, r in w.iterrows()]

# ---------- 3. Latest news headlines ----------
def gdelt_news():
    """GDELT free news index. Rate-limited, so retry politely."""
    import time
    q = '(airline OR airliner OR FAA OR NTSB) (crash OR "emergency landing" OR "tire" OR "near miss" OR midair) sourcecountry:US sourcelang:english'
    url = "https://api.gdeltproject.org/api/v2/doc/doc?" + urllib.parse.urlencode({"query": q, "mode": "artlist", "format": "json", "maxrecords": 75, "timespan": "7d", "sort": "datedesc"})
    for wait in (0, 10, 30):
        time.sleep(wait)
        try:
            arts = json.loads(get(url)).get("articles", [])
            return [{"date": a["seendate"][:8], "title": a["title"], "url": a["url"], "source": a["domain"]} for a in arts]
        except Exception as e:
            print("gdelt retry:", e, file=sys.stderr)
    return []

def google_news():
    """Google News RSS search (free, no key) as a second source."""
    import xml.etree.ElementTree as ET, email.utils
    q = "(airline OR airliner OR FAA OR NTSB) (crash OR \"emergency landing\" OR \"blew tire\" OR \"near miss\") when:7d"
    xml = get("https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q, "hl": "en-US", "gl": "US", "ceid": "US:en"}))
    out = []
    for it in ET.fromstring(xml).iter("item"):
        d = email.utils.parsedate_to_datetime(it.findtext("pubDate"))
        src = it.find("source")
        out.append({"date": d.strftime("%Y%m%d"), "title": it.findtext("title"), "url": it.findtext("link"), "source": src.text if src is not None else ""})
    return out

def build_news(old):
    new = []
    for fn in (gdelt_news, google_news):
        try: new += fn()
        except Exception as e: print(fn.__name__, "failed:", e, file=sys.stderr)
    seen, out = set(), []
    for a in new + old:
        k = a["title"].lower()[:80]
        if k not in seen: seen.add(k); out.append(a)
    return sorted(out, key=lambda a: a["date"], reverse=True)[:300]

import urllib.parse
if __name__ == "__main__":
    out = {}
    yearly, monthly, last, events, causes, phases, survival, carriers = build_ntsb()
    out["causes"] = causes; out["phases"] = phases; out["survival"] = survival; out["carriers"] = carriers
    out["airline_events"] = events
    out["yearly"] = yearly.to_dict("records"); out["monthly"] = monthly.to_dict("records"); out["ntsb_last_event"] = last
    for name, fn in [("attention", build_attention), ("world", build_world)]:
        try: out[name] = fn()
        except Exception as e: print(name, "failed:", e, file=sys.stderr)
    old = {}
    p = os.path.join(DATA, "site_data.json")
    if os.path.exists(p): old = json.load(open(p))
    out.setdefault("attention", old.get("attention", [])); out.setdefault("world", old.get("world", []))
    try: out["news"] = build_news(old.get("news", []))
    except Exception as e: print("news failed:", e, file=sys.stderr); out["news"] = old.get("news", [])
    out["updated"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    json.dump(out, open(p, "w"), indent=1)
    print("wrote", p, len(out["yearly"]), "years,", len(out["news"]), "headlines")
