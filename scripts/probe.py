"""Abiskript: THT014 tervishoiutöötajad maakonniti (data/probe.json)."""
import json, sys, itertools
sys.path.insert(0, "scripts")
from pxweb import meta, _req
cat = {t["id"].split(".")[0].upper(): t["url"] for t in json.load(open("data/catalog.json"))["tai"]}
url = cat["THT014"]
m = meta(url)
info = [{"code": v["code"], "text": v["text"], "values": v.get("valueTexts", v["values"])} for v in m["variables"]]
json.dump({"title": m["title"], "vars": info}, open("data/probe.json", "w"), ensure_ascii=False, indent=0)
q = []
for v in m["variables"]:
    vals, texts = v["values"], v.get("valueTexts", v["values"])
    t = v["text"].lower()
    if v.get("time") or t.startswith("aasta"):
        sel = vals[-1:]
    elif "ameti" in t:
        sel = [x for x, tx in zip(vals, texts) if any(k in tx.lower() for k in ["arst", "õde", "õed", "kokku"])] or vals
    else:
        sel = vals
    q.append({"code": v["code"], "selection": {"filter": "item", "values": sel}})
try:
    js = _req(url, {"query": q, "response": {"format": "json-stat2"}})
except Exception as e:
    print(e); sys.exit(0)
dims = js["id"]; vals = js["value"]
labels = [list(js["dimension"][d]["category"]["label"].values()) for d in dims]
rows = [dict(zip(dims, c), value=vals[i]) for i, c in enumerate(itertools.product(*labels))]
json.dump({"title": m["title"], "vars": info, "dims": dims, "rows": rows}, open("data/probe.json", "w"), ensure_ascii=False, indent=0)
print("ok", len(rows))
