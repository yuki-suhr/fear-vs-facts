"""One-off: print NTSB table names/columns/samples to plan new charts."""
import io, os, subprocess, zipfile, urllib.request, pandas as pd
for zid in ["avall", "Pre2008"]:
    folder = f"/tmp/x_{zid}"
    data = urllib.request.urlopen(urllib.request.Request(f"https://data.ntsb.gov/avdata/FileDirectory/DownloadFile?fileID={zid}.zip", headers={"User-Agent": "x"}), timeout=900).read()
    zipfile.ZipFile(io.BytesIO(data)).extractall(folder)
    mdb = next(os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".mdb"))
    print("==", zid, subprocess.run(["mdb-tables", "-1", mdb], capture_output=True, text=True).stdout.split())
    for t in ["events_sequence", "Occurrences", "seq_of_events", "dt_aircraft", "dt_events", "eADMSPUB_DataDictionary", "ct_seqevt"]:
        out = subprocess.run(["mdb-export", mdb, t], capture_output=True, text=True).stdout
        if not out: continue
        df = pd.read_csv(io.StringIO(out), dtype=str)
        print("--", t, df.shape, list(df.columns)); print(df.head(8).to_string()[:2500])
        if t == "eADMSPUB_DataDictionary":
            m = df[df.apply(lambda r: r.astype(str).str.contains("phase|Phase|occurrence|Occurrence").any(), axis=1)]
            print(m.head(60).to_string()[:6000])
        if t in ("events_sequence",):
            for c in df.columns:
                if "desc" in c.lower() or "phase" in c.lower(): print(c, df[c].value_counts().head(40).to_string())
