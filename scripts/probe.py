"""Abiskript: VIG14 vigastuse tõttu ravi vajanud vanuserühmiti, Pärnu maakond ja Eesti (data/probe.json)."""
import json, sys
sys.path.insert(0, "scripts")
from pxweb import meta, _req
cat = {t["id"].split(".")[0].upper(): t["url"] for t in json.load(open("data/catalog.json"))["tai"]}
url = cat["VIG14"]
m = meta(url)
q = []
for v in m["variables"]:
    vals, texts = v["values"], v.get("valueTexts", v["values"])
    t = v["text"].lower()
    if v.get("time") or t.startswith("aasta"):
        sel = vals[-2:]
    elif "elukoht" in t or "maakond" in t:
        sel = [x for x, tx in zip(vals, texts) if "Pärnu" in tx or "Eesti" in tx or "EESTI" in tx]
    elif "välispõhjus" in t:
        sel = [x for x, tx in zip(vals, texts) if "kokku" in tx.lower()][:1]
    else:
        sel = vals
    q.append({"code": v["code"], "selection": {"filter": "item", "values": sel}})
js = _req(url, {"query": q, "response": {"format": "json-stat2"}})
dims = js["id"]; size = js["size"]; vals = js["value"]
labels = [list(js["dimension"][d]["category"]["label"].values()) for d in dims]
import itertools
rows = []
for idx, combo in enumerate(itertools.product(*labels)):
    rows.append(dict(zip(dims, combo), value=vals[idx]))
json.dump({"title": m["title"], "dims": dims, "rows": rows}, open("data/probe.json", "w"), ensure_ascii=False, indent=0)
print("ok", len(rows))
