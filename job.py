# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Munim, Inc. (MV2, mv2@munimtech.com)
"""Release-day job for the Gaia DR4 dormant black hole yield scorecard (PREREGISTRATION.md).

python job.py --out-dir out [--endpoint https://gea.esac.esa.int/tap-server/tap] [--release gaiadr4]

Standard library only. Steps: (1) repeat the frozen DR3 dry run and check it returns the 5 frozen source_ids;
(2) find every DR4 table that has Thiele-Innes constants; (3) select candidates with the frozen cuts
(server-side superset prefilter, exact cuts applied here by dr4bh.evaluate); (4) check the Gaia BH1-3
positive controls; (5) grade every forecast in forecasts.csv; (6) write results.json and CSVs.
Made with AI agents working in MV2's name.
"""
import argparse
import csv
import io
import json
import os
import time
import urllib.parse
import urllib.request

import dr4bh

ENDPOINTS = ["https://gea.esac.esa.int/tap-server/tap", "https://gaia.aip.de/tap"]
WANTED = ["source_id", "nss_solution_type", "period", "eccentricity", "parallax", "parallax_error",
          "significance", "goodness_of_fit", "a_thiele_innes", "b_thiele_innes", "f_thiele_innes",
          "g_thiele_innes"]
REQUIRED = ["source_id", "period", "eccentricity", "parallax", "parallax_error", "significance",
            "a_thiele_innes", "b_thiele_innes", "f_thiele_innes", "g_thiele_innes"]
QUERY_LOG = []
NOT_BEFORE_UNIX = 1796211000  # 2026-12-02T11:30:00Z = (MJD 61376 - 40587) * 86400 + 41400


def tap(endpoint, adql, timeout=900):
    data = urllib.parse.urlencode({"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv",
                                   "QUERY": adql}).encode()
    req = urllib.request.Request(endpoint.rstrip("/") + "/sync", data=data,
                                 headers={"User-Agent": "mv2-dr4bh/0.1 (research; Munim, Inc.)"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = r.read().decode("utf-8", "replace")
    QUERY_LOG.append({"endpoint": endpoint, "adql": adql, "seconds": round(time.time() - t0, 1),
                      "bytes": len(text), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    if text.lstrip().startswith("<"):
        raise RuntimeError("TAP error: " + text[:800])
    return list(csv.DictReader(io.StringIO(text)))


def prefilter_sql(table, cols, period_max):
    s = "(a_thiele_innes*a_thiele_innes+b_thiele_innes*b_thiele_innes+f_thiele_innes*f_thiele_innes+g_thiele_innes*g_thiele_innes)"
    # a0 <= sqrt(A^2+B^2+F^2+G^2), so this keeps a superset of f_M >= 3; exact cuts are applied in Python.
    return ("SELECT " + ",".join(cols) + " FROM " + table +
            " WHERE a_thiele_innes IS NOT NULL AND parallax > 0 AND parallax_error > 0"
            " AND parallax/parallax_error > 5 AND significance > 5"
            " AND parallax/parallax_error > 20000/period AND period < " + repr(period_max) +
            " AND POWER(SQRT(" + s + ")/parallax, 3) >= 3*POWER(period/365.25, 2)")


def select(endpoint, table, cols, period_max):
    rows = tap(endpoint, prefilter_sql(table, cols, period_max))
    out = []
    for r in rows:
        ok, a0, fm = dr4bh.evaluate(r, period_max)
        if ok:
            out.append({"table": table, "source_id": str(r["source_id"]).strip(),
                        "nss_solution_type": r.get("nss_solution_type", ""),
                        "period": float(r["period"]), "eccentricity": dr4bh._num(r.get("eccentricity")),
                        "parallax": float(r["parallax"]), "parallax_error": float(r["parallax_error"]),
                        "significance": float(r["significance"]),
                        "goodness_of_fit": r.get("goodness_of_fit", ""), "a0": a0, "f_m": fm,
                        "m2_if_m1_1": dr4bh.companion_mass(fm, 1.0)})
    return rows, out


def table_columns(endpoint, release):
    rows = tap(endpoint, "SELECT table_name, column_name FROM TAP_SCHEMA.columns WHERE table_name LIKE '"
               + release + ".%'")
    tabs = {}
    for r in rows:
        tabs.setdefault(r["table_name"].strip(), set()).add(r["column_name"].strip().lower())
    return tabs


def find_source_table(tabs, release):
    for name in sorted(tabs):
        if name.lower() == release + ".gaia_source":
            return name
    for name in sorted(tabs):
        if name.lower().endswith("gaia_source") and {"ra", "dec", "source_id"} <= tabs[name]:
            return name
    return None


def controls(endpoint, src_table, cand_ids):
    found = []
    for name, dr3id, ra, dec in dr4bh.KNOWN_BH:
        ids = {dr3id}
        if src_table:
            try:
                rows = tap(endpoint, "SELECT source_id FROM " + src_table + " WHERE 1=CONTAINS(POINT('ICRS',ra,dec),"
                           "CIRCLE('ICRS'," + repr(ra) + "," + repr(dec) + ",0.000277778))")
                ids |= {str(r["source_id"]).strip() for r in rows}
            except Exception as e:  # recorded, not fatal
                QUERY_LOG.append({"control_error": name, "error": str(e)[:300]})
        found.append({"name": name, "ids_checked": sorted(ids), "selected": bool(ids & cand_ids)})
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="out")
    ap.add_argument("--data-dir", default="")
    ap.add_argument("--endpoint", default="")
    ap.add_argument("--release", default="gaiadr4")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "forecasts.csv"), newline="") as fh:
        forecasts = [r for r in csv.DictReader(line for line in fh if not line.startswith("#"))]
    res = {"rules": "PREREGISTRATION.md v0.1.0", "release": a.release,
           "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if a.release == "gaiadr4" and time.time() < NOT_BEFORE_UNIX:
        res["status"] = "TOO_EARLY"  # DR4 opens 2026-12-02 11:00 UTC; queue a new version after that
        return finish(a.out_dir, res, [])
    endpoints = [a.endpoint] if a.endpoint else ENDPOINTS
    endpoint = None
    for ep in endpoints:
        try:
            tabs = table_columns(ep, a.release)
            if tabs:
                endpoint = ep
                break
        except Exception as e:
            QUERY_LOG.append({"endpoint_error": ep, "error": str(e)[:300]})
    if endpoint is None:
        res["status"] = "NO_RELEASE_TABLES"
        return finish(a.out_dir, res, [])
    res["endpoint"] = endpoint
    json.dump({k: sorted(v) for k, v in tabs.items()}, open(os.path.join(a.out_dir, "schema.json"), "w"), indent=1)
    # C2: the frozen DR3 dry run must be reproduced at this endpoint.
    try:
        _, dr3 = select(endpoint, "gaiadr3.nss_two_body_orbit", WANTED, dr4bh.PERIOD_MAX_DR3)
        got = sorted(c["source_id"] for c in dr3)
        res["dr3_dryrun"] = {"ids": got, "reproduced": got == sorted(dr4bh.DR3_DRYRUN_IDS)}
    except Exception as e:
        res["dr3_dryrun"] = {"error": str(e)[:300], "reproduced": False}
    orbit_tables = [t for t, cols in tabs.items() if "a_thiele_innes" in cols]
    res["orbit_tables"] = sorted(orbit_tables)
    cands = {}
    mismatch = {}
    for t in sorted(orbit_tables):
        missing = [c for c in REQUIRED if c not in tabs[t]]
        if missing:
            mismatch[t] = missing
            continue
        cols = [c for c in WANTED if c in tabs[t]]
        _, sel = select(endpoint, t, cols, dr4bh.PERIOD_MAX_DR4)
        for c in sel:
            cands.setdefault(c["source_id"], c)
    res["schema_mismatch"] = mismatch
    cand_list = sorted(cands.values(), key=lambda c: c["period"])
    src_table = find_source_table(tabs, a.release)
    ctrl = controls(endpoint, src_table, set(cands))
    res["controls"] = ctrl
    n_ctrl = sum(1 for c in ctrl if c["selected"])
    if not orbit_tables or (mismatch and not cand_list):
        res["status"] = "SCHEMA_MISMATCH"
    elif not res["dr3_dryrun"].get("reproduced"):
        res["status"] = "DRYRUN_NOT_REPRODUCED"
        res["grades_if_reproduced"] = dr4bh.grade_all(cand_list, n_ctrl, forecasts)
    else:
        res.update(dr4bh.grade_all(cand_list, n_ctrl, forecasts))
    return finish(a.out_dir, res, cand_list)


def finish(out_dir, res, cand_list):
    keys = ["table", "source_id", "nss_solution_type", "period", "eccentricity", "parallax", "parallax_error",
            "significance", "goodness_of_fit", "a0", "f_m", "m2_if_m1_1"]
    with open(os.path.join(out_dir, "candidates.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for c in cand_list:
            w.writerow({k: c.get(k, "") for k in keys})
    json.dump(res, open(os.path.join(out_dir, "results.json"), "w"), indent=1, default=str)
    json.dump(QUERY_LOG, open(os.path.join(out_dir, "queries.json"), "w"), indent=1)
    print(json.dumps({k: res.get(k) for k in ("status", "n_all", "n_clean", "controls_found")}, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
