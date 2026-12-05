"""Builds the website's data files from official NTSB data + public attention + news.
Run weekly by GitHub Actions (.github/workflows/update.yml)."""
import io, json, os, subprocess, sys, urllib.request, zipfile, datetime as dt
import pandas as pd

DATA = os.path.join(os.path.dirname(__file__), "..", "data")
START = 1996
UA = {"User-Agent": "fear-vs-facts-portfolio/1.0"}

def get(url, timeout=120):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()

def is_airline(far):
    return any(x.strip().lstrip("0").upper() == "121" for x in str(far).split(","))

# ---------- 1. NTSB accidents ----------
def ntsb_from_mdb():
    """Official NTSB database (2008-today). Needs mdbtools (apt-get install mdbtools)."""
    zipfile.ZipFile(io.BytesIO(get("https://data.ntsb.gov/avdata/FileDirectory/DownloadFile?fileID=avall.zip", 600))).extractall("/tmp/ntsb")
    def table(name):
        out = subprocess.run(["mdb-export", "-D", "%Y-%m-%d", "/tmp/ntsb/avall.mdb", name], capture_output=True, text=True, check=True).stdout
        t = pd.read_csv(io.StringIO(out), dtype=str); t.columns = t.columns.str.lower(); return t
    ev, ac = table("events"), table("aircraft")
    far = ac.groupby("ev_id")["far_part"].apply(lambda s: ",".join(s.dropna().astype(str)))
    ev = ev[ev["ev_country"].fillna("USA").str.upper().isin(["USA", "US"])]
    return pd.DataFrame({
        "date": pd.to_datetime(ev["ev_date"], errors="coerce"),
        "type": ev["ev_type"].str.upper(),
        "fatal": pd.to_numeric(ev["inj_tot_f"], errors="coerce").fillna(0),
        "airline": ev["ev_id"].map(far).fillna("").map(is_airline),
    })

def ntsb_from_csv(path):
    """History file (1962-2026 snapshot of NTSB data) kept in the repo for pre-2008 years."""
    d = pd.read_csv(path, dtype=str)
    d = d[d["Country"] == "United States"]
    return pd.DataFrame({
        "date": pd.to_datetime(d["EventDate"], errors="coerce", utc=True).dt.tz_localize(None),
        "type": d["EventType"].str.upper(),
        "fatal": pd.to_numeric(d["FatalInjuryCount"], errors="coerce").fillna(0),
        "airline": d["FAR"].fillna("").map(is_airline),
    })

def build_ntsb():
    hist = ntsb_from_csv(os.path.join(DATA, "ntsb_history.csv"))
    try:
        new = ntsb_from_mdb()
        cut = new["date"].min()
        df = pd.concat([hist[hist["date"] < cut], new])
        print("NTSB: official database loaded, rows", len(new))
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
    al = df[df["airline"]]
    monthly = al.groupby(al["date"].dt.strftime("%Y-%m")).size().rename("airline_events").reset_index().rename(columns={"date": "month"})
    return yearly, monthly, df["date"].max().strftime("%Y-%m-%d")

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
    yearly, monthly, last = build_ntsb()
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
