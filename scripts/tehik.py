"""TEHIK avaandmed (PostgREST): gripi ja laste vaktsineerimise hõlmatus maakonniti.
Arvutus vastab TEHIK-u juhendile: hõlmatus = 100 * SUM(vaktsineeritud) / SUM(rahvaarv)."""
import json
import re
import urllib.parse
import urllib.request

FLU = "https://rest-avaandmed.tehik.ee/flu/opendata_flu_vaccination_location_agegroup"
COV = "https://rest-avaandmed.tehik.ee/vaccination/opendata_vaccination_vaccine_abbr_population_location_coverage"


def _get(base, params):
    # NB: "+" peab olema kodeeritud (%2B), muidu loeb server selle tühikuks
    url = base + "?" + urllib.parse.urlencode(params, safe="(),.*")
    req = urllib.request.Request(url, headers={"User-Agent": "maakondade-naitajad/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode("utf-8"))


def _all(base, params, step=10000):
    rows, off = [], 0
    while True:
        part = _get(base, {**params, "limit": step, "offset": off})
        rows += part
        if len(part) < step:
            return rows
        off += step


def flu_coverage(age_regex=r"^(60-79|80.*)$", age_filter="AgeGroup2"):
    """{hooaeg: {"date", "values": {maakond: %}, "eesti": %, "num": {..}, "den": {..}}}"""
    rows = _all(FLU, {"select": "Id,VaccinationSeason,StatisticsDate,PatientCounty,AgeGroup,TotalCount,LocationPopulation", "order": "Id.asc",
                      "Valid": "eq.true", "LocationLevel": "eq.County", "AgeGroupFilter": f"eq.{age_filter}"})
    ages = sorted({r["AgeGroup"] for r in rows})
    rx = re.compile(age_regex)
    best = {}
    for r in rows:
        if not rx.match(str(r["AgeGroup"])):
            continue
        k = (r["VaccinationSeason"], r["PatientCounty"], r["AgeGroup"])
        b = best.get(k)
        # hooaja viimane seis: suurim kumulatiivne arv; rahvaarv viimaselt kuupäevalt
        if b is None or (r["StatisticsDate"] or "") >= (b["StatisticsDate"] or ""):
            if b is not None:
                r = {**r, "TotalCount": max(r["TotalCount"] or 0, b["TotalCount"] or 0)}
            best[k] = r
        else:
            b["TotalCount"] = max(b["TotalCount"] or 0, r["TotalCount"] or 0)
    res = {}
    for (season, county, _a), r in best.items():
        o = res.setdefault(season, {"num": {}, "den": {}, "unknown": 0, "date": ""})
        o["date"] = max(o["date"], (r["StatisticsDate"] or "")[:10])
        if not county:
            o["unknown"] += r["TotalCount"] or 0
            continue
        o["num"][county] = o["num"].get(county, 0) + (r["TotalCount"] or 0)
        o["den"][county] = o["den"].get(county, 0) + (r["LocationPopulation"] or 0)
    for season, o in res.items():
        o["values"] = {c: round(o["num"][c] / o["den"][c] * 100, 1) for c in o["num"] if o["den"].get(c)}
        den = sum(o["den"].values())
        o["eesti"] = round(sum(o["num"].values()) / den * 100, 1) if den else None  # nagu Power BI tabeli KOKKU
        o["eesti_ilma_teadmata"] = round((sum(o["num"].values()) + o["unknown"]) / den * 100, 1) if den else None  # siin: koos teadmata elukohaga
        o["ages_used"] = sorted({a for (s, c, a) in best if s == season})
        o["totals"] = [sum(o["num"].values()), o["unknown"], den]
    res["_ages_available"] = ages
    return res


def child_coverage(abbr, age, gender="Total"):
    """{aasta: {"values": {maakond: %}, "eesti": %, "num", "den"}} – ainult kehtivad (Valid=true) maakonnaread."""
    rows = _all(COV, {"select": "Id,VaccineAbbreviation,AgeGroup,Gender,PatientCounty,TotalVaccinationCount,LocationPopulation,CoverageYear,ModifiedAt", "order": "Id.asc",
                      "Valid": "eq.true", "LocationLevel": "eq.County", "VaccineAbbreviation": f"eq.{abbr}",
                      "AgeGroup": f"eq.{age}", "Gender": f"eq.{gender}"})
    latest = {}
    for r in rows:
        k = (r["CoverageYear"], r["PatientCounty"])
        # mitme kehtiva rea korral võetakse suurim vaktsineeritute arv (nagu TEHIK-u Power BI töölaual)
        if k not in latest or (r["TotalVaccinationCount"] or 0) > (latest[k]["TotalVaccinationCount"] or 0):
            latest[k] = r
    res = {}
    for (y, c), r in latest.items():
        o = res.setdefault(str(y), {"num": {}, "den": {}, "unknown": 0})
        if not c or c == "Unknown":
            o["unknown"] += r["TotalVaccinationCount"] or 0
            continue
        o["num"][c] = r["TotalVaccinationCount"] or 0
        o["den"][c] = r["LocationPopulation"] or 0
    for y, o in res.items():
        o["values"] = {c: round(o["num"][c] / o["den"][c] * 100, 1) for c in o["num"] if o["den"].get(c)}
        den = sum(o["den"].values())
        o["eesti"] = round((sum(o["num"].values()) + o["unknown"]) / den * 100, 1) if den else None
        o["eesti_ilma_teadmata"] = round(sum(o["num"].values()) / den * 100, 1) if den else None
        o["totals"] = [sum(o["num"].values()), o["unknown"], den]
    return res
