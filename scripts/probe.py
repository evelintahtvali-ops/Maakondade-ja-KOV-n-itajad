"""Abiskript: TEHIK vaktsineerimise andmete arvutusvariandid (data/probe.json)."""
import json, urllib.parse, urllib.request
from collections import defaultdict

def get(base, params):
    url = base + "?" + urllib.parse.urlencode(params, safe="(),.*")
    req = urllib.request.Request(url, headers={"User-Agent": "maakondade-naitajad/1.0", "Accept": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=180).read().decode("utf-8"))

def all_rows(base, params, step=10000):
    out, off = [], 0
    while True:
        part = get(base, {**params, "limit": step, "offset": off}); out += part
        if len(part) < step: return out
        off += step

out = {}
FLU = "https://rest-avaandmed.tehik.ee/flu/opendata_flu_vaccination_location_agegroup"
try:
    for season in ["2025/2026", "2022/2023"]:
        rows = all_rows(FLU, {"Valid": "eq.true", "LocationLevel": "eq.County", "VaccinationSeason": f"eq.{season}", "AgeGroupFilter": "eq.AgeGroup2", "AgeGroup": "in.(60-79,80+)",
                              "select": "StatisticsDate,StatisticsYear,PopulationYear,PatientCounty,AgeGroup,DailyCount,TotalCount,LocationPopulation"})
        daily = defaultdict(int); maxtot = {}; pops = defaultdict(dict)
        for r in rows:
            c = r["PatientCounty"] or "UNKNOWN"
            daily[c] += r["DailyCount"] or 0
            k = (c, r["AgeGroup"], r["PopulationYear"])
            maxtot[k] = max(maxtot.get(k, 0), r["TotalCount"] or 0)
            if r["LocationPopulation"]: pops[c][(r["AgeGroup"], r["PopulationYear"])] = r["LocationPopulation"]
        maxsum = defaultdict(int)
        for (c, a, py), v in maxtot.items(): maxsum[c] += v
        out.setdefault("maxtot_detail_" + season, {})
        for (c, a, py), v in maxtot.items():
            if c in ("Pärnu maakond", "Rapla maakond", "Harju maakond", "Ida-Viru maakond", "UNKNOWN"): out["maxtot_detail_" + season][f"{c}|{a}|{py}"] = v
        res = {}
        for c in sorted(daily):
            pyears = sorted({py for (a, py) in pops[c]})
            pop_by_year = {py: sum(v for (a, y), v in pops[c].items() if y == py) for py in pyears}
            res[c] = {"daily_sum": daily[c], "maxtot_sum": maxsum[c], "pop": pop_by_year}
        out["flu_" + season] = {"n_rows": len(rows), "years": sorted({(r["StatisticsYear"], r["PopulationYear"]) for r in rows}, key=str)[:10], "sample": rows[:3], "counties": res}
except Exception as e:
    out["flu_error"] = str(e)[:500]

VB = "https://rest-avaandmed.tehik.ee/vaccination/"
try:
    out["abbr"] = get(VB + "opendata_vaccination_vaccine_abbr_description", {"select": "VaccineAbbreviation,TargetDiseaseCode,AgeGroup,Gender,OpendataVaccinationVaccineAbbrPopulationLocationCoverage,VaccineAbbreviationsDescriptionEst", "Valid": "eq.true"})
except Exception as e:
    out["abbr_error"] = str(e)[:500]
try:
    out["cov_head"] = get(VB + "opendata_vaccination_vaccine_abbr_population_location_coverage", {"limit": 5})
    out["cov_head_parnu"] = get(VB + "opendata_vaccination_vaccine_abbr_population_location_coverage", {"limit": 400, "PatientCounty": "eq.Pärnu maakond", "order": "CoverageYear.desc"})
except Exception as e:
    out["cov_head_error"] = str(e)[:500]
try:
    rows = all_rows(VB + "opendata_vaccination_vaccine_abbr_population_location_coverage", {"Valid": "eq.true", "AgeGroup": "in.(2,14)", "CoverageYear": "in.(2022,2025)",
                    "select": "VaccineAbbreviation,TargetDiseaseCode,AgeGroup,Gender,InScheduler,PatientCounty,LocationLevel,PatientCommune,TotalVaccinationCount,LocationPopulation,CoverageYear"})
    out["cov_n"] = len(rows)
    out["cov_parnu"] = [r for r in rows if r["PatientCounty"] == "Pärnu maakond"]
    out["cov_abbrs"] = sorted({(r["VaccineAbbreviation"], r["AgeGroup"], r["Gender"], r["InScheduler"], r["TargetDiseaseCode"]) for r in rows})
    out["cov_counties"] = sorted({str(r["PatientCounty"]) for r in rows})
except Exception as e:
    out["cov_error"] = str(e)[:500]
json.dump(out, open("data/probe.json", "w"), ensure_ascii=False, indent=1)
print("ok")
