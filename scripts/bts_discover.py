"""List BTS TranStats tables (id + name) so the fetcher can target them."""
import re, requests, json
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0"
B = "https://www.transtats.bts.gov/"
out = {}
idx = S.get(B + "DataIndex.asp", timeout=60).text
dbs = sorted(set(re.findall(r'QO_VQ=([A-Z]{3})', idx)))
for db in dbs:
    try:
        t = S.get(B + f"Tables.asp?QO_VQ={db}", timeout=60).text
    except Exception as e:
        continue
    for tid, name in re.findall(r'gnoyr_VQ=([A-Z]{3})[^>]*>([^<]+)<', t):
        out[tid] = f"{db} | {name.strip()}"
    for tid in re.findall(r'gnoyr_VQ=([A-Z]{3})', t):
        out.setdefault(tid, db)
open("data/bts/_tables.json", "w").write(json.dumps(out, indent=1))
# Also save one download form so we can see the field names
f = S.get(B + "DL_SelectFields.aspx?gnoyr_VQ=FIM&QO_fu146_anzr=Nv4%20Pn44vr45", timeout=60).text
open("data/bts/_form_FIM.html", "w").write(f)
print(len(out), "tables")
