"""Ingest a scrape of the RMIS FMD vaccination dashboard (session 127).

Usage, from the project root:
  python3 scripts/ingest_rmis_dashboard.py <scrape.json> <session> [--dry-run] [--master PATH] [--dash PATH]

<scrape.json> is the output of scripts/rmis_scrape.js run in the built-in browser.
If RMIS has not published anything new (same release, same last delivery, same cards,
no new outbreak lines) it prints "RMIS unchanged" and writes nothing.
Otherwise it backs up the master and rmis_dashboard.json (.bak_<session>), asserts the
cross-checks, appends RMIS rows dated at the last delivery date (cases at the last case
date) and refreshes rmis_dashboard.json. Exit code 2 means a cross-check failed; nothing
is written in that case.
"""
import csv, json, os, re, shutil, sys, collections

args = [a for a in sys.argv[1:] if not a.startswith("--")]
opts = sys.argv[1:]
def opt(name, default):
    return opts[opts.index(name) + 1] if name in opts else default
SCRAPE, SESSION = args[0], args[1]
DRY = "--dry-run" in opts
M = opt("--master", "master_data.csv"); DASH = opt("--dash", "rmis_dashboard.json")
for v in (opt("--master", None), opt("--dash", None)):
    if v in args: args.remove(v)

PC = {'Eastern Cape':'EC','Free State':'FS','Gauteng':'GP','KwaZulu-Natal':'KZN','Limpopo':'LP','Mpumalanga':'MP',
      'North West':'NW','Northern Cape':'NC','Western Cape':'WC'}
MF = {'Biogenesis (Argentina)':'bioaftogen','Dollvet (Turkey)':'dolvet'}
SEC = {'Commercial farms':'commercial','Feedlot':'feedlot','Stud':'stud','Dairy':'dairy','Pigs':'pigs','Wool':'wool','NA':'unspecified'}
S = json.load(open(SCRAPE, encoding="utf-8"))
if "error" in S: print("Scrape not usable:", S["error"]); sys.exit(2)
H = json.load(open(DASH, encoding="utf-8"))
K = S["kpis"]

# ---------- change detection ----------
held_log = {tuple([r["date"], r["province"], r["municipality"], r["serotype"].replace("SAT ", ""), r["cases"], r["cumulative"]]) for r in H["case_log"]}
new_lines = [tuple([x[0], x[1], x[2], str(x[3]), int(x[4]), int(x[5])]) for x in S.get("case_log_new", [])]
new_lines = [x for x in new_lines if x not in held_log]
last_date, last_total = S["cumdose_last"]
hk = H["kpis"]
same = (S["released"] <= H["released"] and last_date == H["vaccine_as_at"] and not new_lines
        and K["distributed_by_industry"] == hk["distributed"] and K["allocated_to_industry"] == hk["allocated"]
        and K["reported_cases"] == hk["reported_cases"] and K["vet_practices"] == hk["vet_practices"]
        and K["vaccination_sites_gln"] == hk["vaccination_sites"])
if same:
    print(f"RMIS unchanged: release {H['released']}, deliveries to {H['vaccine_as_at']}, {hk['distributed']:,} distributed. Nothing written.")
    sys.exit(0)

# ---------- cross-checks ----------
fail = []
def check(cond, msg):
    if not cond: fail.append(msg)
prov = {}
for p in S["prov"]:
    if p["p"] == "Total": continue
    m = {MF.get(k, k): v for k, v in p["m"]}
    prov[PC[p["p"]]] = dict(total=p["d"], bioaftogen=m.get("bioaftogen", 0), dolvet=m.get("dolvet", 0))
    check(sum(v for k, v in p["m"]) == p["d"], f"{p['p']}: manufacturers do not sum to the province total")
ptot = sum(v["total"] for v in prov.values())
tot_row = [p["d"] for p in S["prov"] if p["p"] == "Total"]
check(tot_row and tot_row[0] == ptot, "province table total row does not equal the province sum")
check(last_total == ptot, f"cumulative chart end ({last_total:,}) does not equal province tables ({ptot:,})")
dist, secsum, provsum = [], collections.Counter(), collections.Counter()
for p in S["ind"]:
    c = PC[p["p"]]
    for d, s, v in p["k"]:
        if s not in SEC: fail.append(f"unknown sector '{s}' (add it to SEC)"); continue
        dist.append((c, d, SEC[s], v)); secsum[SEC[s]] += v; provsum[c] += v
    check(provsum[c] == p["d"], f"{p['p']}: district rows do not sum to the province total")
for k in ("stud", "commercial", "feedlot"):
    check(K[k] == secsum[k], f"sector card {k} ({K[k]:,}) differs from district rows ({secsum[k]:,})")
alloc = [r for r in S["proc"] if r[0] != "Total"]
check(sum(r[3] for r in alloc) == K["allocated_to_industry"], "allocation log does not sum to the allocated card")
cp = {}
for p in S["cprov"]:
    if p["p"] == "Total": continue
    cp[PC[p["p"]]] = dict(p["s"]); check(sum(dict(p["s"]).values()) == p["t"], f"{p['p']}: serotypes do not sum")
check(sum(sum(v.values()) for v in cp.values()) == K["reported_cases"], "case table does not sum to the reported cases card")
check(K["sat1"] + K["sat2"] + K["sat3"] == K["reported_cases"], "serotype cards do not sum to reported cases")
log_all = sorted(held_log | set(new_lines), key=lambda x: (x[0], x[5]), reverse=True)
check(sum(x[4] for x in log_all) == K["reported_cases"], f"outbreak log ({sum(x[4] for x in log_all):,}) does not sum to reported cases ({K['reported_cases']:,}); RMIS may have revised older lines, re-read the full log")
check(len(log_all) == S.get("case_log_lines", len(log_all)), f"held plus new log lines ({len(log_all)}) differ from RMIS ({S.get('case_log_lines')}); re-read the full log")
if fail:
    print("CROSS-CHECKS FAILED, nothing written:"); [print(" -", f) for f in fail]; sys.exit(2)
kpi_gap = K["distributed_by_industry"] - ptot
ED = last_date
CED = max(x[0] for x in log_all)
print(f"RMIS changed: release {S['released']} (held {H['released']}), deliveries to {ED} (held {H['vaccine_as_at']}), {len(new_lines)} new outbreak lines.")

# ---------- master rows ----------
with open(M, encoding="utf-8", newline="") as f:
    rd = csv.DictReader(f); fields = rd.fieldnames; existing = list(rd)
rm = [r for r in existing if r["source_org"] == "RMIS" and r["superseded_by"] == ""]
def prev(metric, prov_, vt="all", vc="private"):
    xs = sorted([r for r in rm if r["metric"] == metric and r["province"] == prov_ and r["vaccine_type"] == vt and r["vet_channel"] == vc and r["effective_date"] < ED],
                key=lambda r: r["effective_date"])
    return (int(float(xs[-1]["value"])), xs[-1]["effective_date"]) if xs else (None, None)
def chg(v, metric, prov_, vt="all", vc="private"):
    pv, pd = prev(metric, prov_, vt, vc)
    if pv is None: return ""
    return " Unchanged." if pv == v else f" {'Up' if v > pv else 'Down'} {abs(v-pv):,} from {pv:,} ({pd})."
SRC = f"RMIS Industry Allocated FMD Vaccine Distribution Dashboard (rmis.co.za/fmd-vaccination-dashboard), released {S['released']}, read by scheduled run"
PRE = f"RMIS dashboard released {S['released']}; vaccine timeline to {ED}. Industry-allocated vaccine distributed through the RMIS portal only, excludes state vaccinations. "
def row(p_, cat, metric, value, unit, note, vt="all", vc="private", ed=None):
    return dict(effective_date=ed or ED, province=p_, metric_category=cat, metric=metric, vaccine_type=vt, vet_channel=vc,
                value=str(value), unit=unit, source_file=SRC, source_org="RMIS", submitted_date=S["released"],
                ingested_date=__import__("datetime").date.today().isoformat(), version="1", superseded_by="", notes=PRE + note)
R = []
R.append(row("national", "vaccine_receipt", "doses_allocated_industry", K["allocated_to_industry"], "doses", "Vaccine doses allocated to industry, all manufacturers." + chg(K["allocated_to_industry"], "doses_allocated_industry", "national")))
R.append(row("national", "vaccine_admin", "doses_distributed_industry", K["distributed_by_industry"], "doses",
    f"Headline card. Province tables and cumulative chart sum to {ptot:,} (gap {kpi_gap:,})." + chg(K["distributed_by_industry"], "doses_distributed_industry", "national")))
bio = sum(v["bioaftogen"] for v in prov.values()); dol = sum(v["dolvet"] for v in prov.values())
R.append(row("national", "vaccine_admin", "doses_distributed_industry", bio, "doses", "Sum of province rows, Biogenesis (Argentina)." + chg(bio, "doses_distributed_industry", "national", "bioaftogen"), vt="bioaftogen"))
R.append(row("national", "vaccine_admin", "doses_distributed_industry", dol, "doses", "Sum of province rows, Dollvet (Turkey)." + chg(dol, "doses_distributed_industry", "national", "dolvet"), vt="dolvet"))
for k in ("stud", "commercial", "feedlot", "dairy"):
    R.append(row("national", "vaccine_admin", "doses_distributed_industry", K[k], "doses", f"National sector card ({k}). District rows sum {secsum[k]:,}." + chg(K[k], "doses_distributed_industry", "national", vc=k), vc=k))
for k in sorted(set(secsum) - {"stud", "commercial", "feedlot", "dairy"}):
    R.append(row("national", "vaccine_admin", "doses_distributed_industry", secsum[k], "doses", f"Derived: sum of district rows for sector {k}.", vc=k))
for c, v in prov.items():
    R.append(row(c, "vaccine_admin", "doses_distributed_industry", v["total"], "doses", "Province total, all manufacturers." + chg(v["total"], "doses_distributed_industry", c)))
    R.append(row(c, "vaccine_admin", "doses_distributed_industry", v["bioaftogen"], "doses", "Biogenesis (Argentina).", vt="bioaftogen"))
    R.append(row(c, "vaccine_admin", "doses_distributed_industry", v["dolvet"], "doses", "Dollvet (Turkey).", vt="dolvet"))
for c, d, s, v in dist:
    dn = "Not stated" if d == "NA" else d
    R.append(row(c, "vaccine_admin", "doses_distributed_industry", v, "doses", f"Municipality: {dn} (district). Sector {s}.", vc=s))
R.append(row("national", "operations", "vet_practices_ordering", K["vet_practices"], "count", "Veterinary practices ordering vaccines." + chg(K["vet_practices"], "vet_practices_ordering", "national")))
R.append(row("national", "operations", "vaccination_sites", K["vaccination_sites_gln"], "count",
    "Vaccination sites (GLN locations). Map layer: " + "; ".join(f"{x['name']} {x['sites']:,} sites ({x['deliveries']:,} deliveries)" for x in S["sites"]) + "." + chg(K["vaccination_sites_gln"], "vaccination_sites", "national")))
MON = {m: f"{i:02d}" for i, m in enumerate(["January","February","March","April","May","June","July","August","September","October","November","December"], 1)}
for a, m, s, v in alloc:
    mo, yr = a.split()
    vc = {"Commercial":"commercial","Stud":"stud","Feedlot":"feedlot","All industries":"all"}.get(s, s.lower())
    R.append(row("national", "vaccine_receipt", "industry_allocation_consignment", v, "doses", f"Industry allocation log: arrival {a}, {m}, sector {s}. Held on the first of the month.", vt=MF.get(m, m), vc=vc, ed=f"{yr}-{MON[mo]}-01"))
CN = f"Reported FMD outbreaks from WOAH as shown on the RMIS dashboard (case timeline to {CED}). Reference only; differs from Department and provincial counts. "
for c, v in cp.items():
    R.append(row(c, "disease", "woah_cases_rmis", sum(v.values()), "cases", CN + "Serotypes: " + ", ".join(f"{k} {n}" for k, n in v.items()) + ".", vc="all", ed=CED))
    for s_, n in v.items():
        R.append(row(c, "disease", "woah_cases_rmis_" + s_.replace(" ", "").lower(), n, "cases", CN, vc="all", ed=CED))
R.append(row("national", "disease", "woah_cases_rmis", K["reported_cases"], "cases", CN + f"SAT 1 {K['sat1']:,}, SAT 2 {K['sat2']:,}, SAT 3 {K['sat3']:,}.", vc="all", ed=CED))
for k in ("sat1", "sat2", "sat3"):
    R.append(row("national", "disease", "woah_cases_rmis_" + k, K[k], "cases", CN, vc="all", ed=CED))

# dedupe: the standard composite key, plus the district name for district rows, so two districts
# with the same province, sector and value are both kept (session 127 trap).
munic = lambda r: (re.search(r"Municipality: ([^.]+)", r["notes"]) or [None, ""])[1]
key = lambda r: (r["effective_date"], r["province"], r["metric"], r["vaccine_type"], r["vet_channel"], r["source_org"], r["value"], munic(r))
seen = {key(r) for r in existing}
new = []
for r in R:
    if key(r) not in seen: new.append(r); seen.add(key(r))
print(f"Master: prepared {len(R)}, new {len(new)}, duplicates {len(R)-len(new)}, rows after {len(existing)+len(new)}")

# ---------- rmis_dashboard.json ----------
cum = {x["date"]: x["doses"] for x in H["cumulative_doses"]}
for d, v in S["cumdose"]: cum[d] = v
D = dict(H)
D.update({
 "released": S["released"], "vaccine_as_at": ED, "cases_as_at": CED, "read_on": __import__("datetime").date.today().isoformat(),
 "kpis": {"allocated": K["allocated_to_industry"], "distributed": K["distributed_by_industry"], "distributed_tables": ptot,
          "vet_practices": K["vet_practices"], "vaccination_sites": K["vaccination_sites_gln"],
          "by_sector": {k: K[k] for k in ("feedlot","commercial","stud","dairy")}, "reported_cases": K["reported_cases"],
          "by_serotype": {"SAT 1": K["sat1"], "SAT 2": K["sat2"], "SAT 3": K["sat3"]}},
 "allocation_log": [{"arrival": a, "manufacturer": m, "sector": s, "doses": v} for a, m, s, v in alloc],
 "by_province": [{"province": c, "total": v["total"], "biogenesis": v["bioaftogen"], "dollvet": v["dolvet"]} for c, v in prov.items()],
 "districts": [{"province": c, "district": ("Not stated" if d == "NA" else d), "sector": s, "doses": v} for c, d, s, v in dist],
 "sites_by_manufacturer": [{"manufacturer": x["name"], "sites": x["sites"], "deliveries": x["deliveries"]} for x in S["sites"]],
 "cumulative_doses": [{"date": d, "doses": cum[d]} for d in sorted(cum)],
 "cases_by_province": [{"province": c, "total": sum(v.values()), **{k: v.get(k, 0) for k in ("SAT 1","SAT 2","SAT 3")}} for c, v in cp.items()],
 "case_log": [{"date": x[0], "province": x[1], "municipality": x[2], "serotype": "SAT " + x[3], "cases": x[4], "cumulative": x[5]} for x in log_all],
})
print(f"rmis_dashboard.json: {len(D['case_log'])} outbreak lines, {len(D['districts'])} district rows, {len(D['cumulative_doses'])} series points")
if DRY:
    print("Dry run: nothing written."); sys.exit(0)
shutil.copy(M, M + f".bak_{SESSION}"); shutil.copy(DASH, DASH + f".bak_{SESSION}")
with open(M, "a", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields); [w.writerow(r) for r in new]
json.dump(D, open(DASH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.load(open(DASH, encoding="utf-8"))
print("Written.")
