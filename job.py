# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Munim, Inc. (MV2, mv2@munimtech.com)
"""Release-day job for the Gaia DR4 dormant black hole yield scorecard (PREREGISTRATION.md).

python job.py --out-dir out [--endpoint https://gea.esac.esa.int/tap-server/tap] [--release gaiadr4]

Standard library only. Steps: (1) repeat the frozen DR3 dry run and check it returns the 5 frozen source_ids;
(2) find every DR4 table that has Thiele-Innes constants; (3) select candidates with the frozen cuts
(server-side superset prefilter, exact cuts applied here by dr4bh.evaluate); (4) check the Gaia BH1-3
positive controls; (5) grade every forecast in forecasts.csv; (6) write results.json and CSVs.

v0.2 (2026-11-29, before DR4; notes/2026-11-29-release-day-robustness.md): engineering only, the rules and
the selection ADQL are unchanged. Queries go through tapclient (sync, then async if sync fails or may hit a row
cap, then the next endpoint); full-table scans run in 64 source_id ranges, because ESA's archive cuts anonymous
queries that run longer than about a minute; a failed table no longer stops the job; the controls also use a DR3->DR4 neighbourhood
table when DR4 has one, because ESA warns that DR3 and DR4 source_ids need not be equal.
Made with AI agents working in MV2's name.
"""
import argparse
import csv
import json
import os
import time

import dr4bh
import tapclient

JOB_VERSION = "0.2"
ENDPOINTS = ["https://gea.esac.esa.int/tap-server/tap", "https://gaia.aip.de/tap"]
WANTED = ["source_id", "nss_solution_type", "period", "eccentricity", "parallax", "parallax_error",
          "significance", "goodness_of_fit", "a_thiele_innes", "b_thiele_innes", "f_thiele_innes",
          "g_thiele_innes"]
REQUIRED = ["source_id", "period", "eccentricity", "parallax", "parallax_error", "significance",
            "a_thiele_innes", "b_thiele_innes", "f_thiele_innes", "g_thiele_innes"]
NOT_BEFORE_UNIX = 1796211000  # 2026-12-02T11:30:00Z = (MJD 61376 - 40587) * 86400 + 41400
CHUNKS = 64                   # source_id ranges per full-table scan (each a short query; see tapclient)
WAIT_MAX_S = 8 * 3600        # if started at most 8 h before NOT_BEFORE_UNIX, sleep until then instead of exiting


def prefilter_sql(table, cols, period_max):
    s = "(a_thiele_innes*a_thiele_innes+b_thiele_innes*b_thiele_innes+f_thiele_innes*f_thiele_innes+g_thiele_innes*g_thiele_innes)"
    # a0 <= sqrt(A^2+B^2+F^2+G^2), so this keeps a superset of f_M >= 3; exact cuts are applied in Python.
    return ("SELECT " + ",".join(cols) + " FROM " + table +
            " WHERE a_thiele_innes IS NOT NULL AND parallax > 0 AND parallax_error > 0"
            " AND parallax/parallax_error > 5 AND significance > 5"
            " AND parallax/parallax_error > 20000/period AND period < " + repr(period_max) +
            " AND POWER(SQRT(" + s + ")/parallax, 3) >= 3*POWER(period/365.25, 2)")


def evaluate_rows(rows, table, period_max):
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
    return out


def select(endpoints, table, cols, period_max, q=tapclient.query_any, n=CHUNKS):
    """The prefilter in n source_id ranges (tapclient.query_chunked), then the exact cuts in Python."""
    base = prefilter_sql(table, cols, period_max)
    used, rows, _ = tapclient.query_chunked(
        endpoints, lambda lo, hi: base + " AND source_id >= " + str(lo) + " AND source_id < " + str(hi), n=n, q=q)
    return ",".join(used), rows, evaluate_rows(rows, table, period_max)


def find_source_table(tabs, release):
    for name in sorted(tabs):
        if name.lower() == release + ".gaia_source":
            return name
    for name in sorted(tabs):
        if name.lower().endswith("gaia_source") and {"ra", "dec", "source_id"} <= tabs[name]:
            return name
    return None


def find_neighbourhood(tabs):
    for name, cols in sorted(tabs.items()):
        if "dr3_source_id" in cols:
            other = "dr4_source_id" if "dr4_source_id" in cols else ("source_id" if "source_id" in cols else None)
            if other:
                return name, other
    return None, None


def controls(endpoints, tabs, src_table, cand_ids, q=tapclient.query_any):
    """C1: a known black hole counts as selected if any DR4 id it maps to is a candidate. Ids checked: the DR3 id,
    the DR3->DR4 neighbourhood table's ids (if DR4 has one), and every DR4 source within 1 arcsecond of the DR3
    position (PREREGISTRATION.md section 6)."""
    nb, other = find_neighbourhood(tabs)
    found = []
    for name, dr3id, ra, dec in dr4bh.KNOWN_BH:
        ids = {dr3id}
        how = ["dr3_id"]
        if nb:
            try:
                _, rows = q(endpoints, "SELECT " + other + " FROM " + nb + " WHERE dr3_source_id = " + dr3id)
                new = {str(r[other]).strip() for r in rows}
                if new:
                    ids |= new
                    how.append("neighbourhood:" + nb)
            except Exception as e:  # recorded, not fatal
                tapclient.LOG.append({"control_error": name, "step": "neighbourhood", "error": str(e)[:300]})
        if src_table:
            try:
                _, rows = q(endpoints, "SELECT source_id FROM " + src_table + " WHERE 1=CONTAINS(POINT('ICRS',ra,dec),"
                            "CIRCLE('ICRS'," + repr(ra) + "," + repr(dec) + ",0.000277778))")
                new = {str(r["source_id"]).strip() for r in rows}
                if new:
                    ids |= new
                    how.append("cone_1arcsec")
            except Exception as e:  # recorded, not fatal
                tapclient.LOG.append({"control_error": name, "step": "cone", "error": str(e)[:300]})
        found.append({"name": name, "ids_checked": sorted(ids), "how": how, "selected": bool(ids & cand_ids)})
    return found


def main(argv=None, q=tapclient.query_any, get_schema=tapclient.schema, now=time.time, sleep=time.sleep):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="out")
    ap.add_argument("--data-dir", default="")
    ap.add_argument("--endpoint", default="")
    ap.add_argument("--release", default="gaiadr4")
    a = ap.parse_args(argv)
    os.makedirs(a.out_dir, exist_ok=True)
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "forecasts.csv"), newline="") as fh:
        forecasts = [r for r in csv.DictReader(line for line in fh if not line.startswith("#"))]
    res = {"rules": "PREREGISTRATION.md v0.1.0", "job_version": JOB_VERSION, "release": a.release,
           "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if a.release == "gaiadr4" and now() < NOT_BEFORE_UNIX:
        wait = NOT_BEFORE_UNIX - now()
        if wait > WAIT_MAX_S:
            res["status"] = "TOO_EARLY"  # DR4 opens 2026-12-02 11:00 UTC; queue a new version after that
            return finish(a.out_dir, res, [])
        res["waited_s"] = round(wait)  # started less than WAIT_MAX_S before opening: wait for it
        sleep(wait)
    endpoints = [a.endpoint] if a.endpoint else list(ENDPOINTS)
    tabs, schema_ep = {}, None
    for ep in endpoints:
        try:
            tabs = get_schema(ep, a.release)
            if tabs:
                schema_ep = ep
                break
        except Exception as e:
            tapclient.LOG.append({"endpoint_error": ep, "error": str(e)[:300]})
    if schema_ep is None:
        res["status"] = "NO_RELEASE_TABLES"
        return finish(a.out_dir, res, [])
    # Prefer the endpoint that served the schema, but let any query fall back to the others.
    order = [schema_ep] + [e for e in endpoints if e != schema_ep]
    res["endpoint"] = schema_ep
    json.dump({k: sorted(v) for k, v in tabs.items()}, open(os.path.join(a.out_dir, "schema.json"), "w"), indent=1)
    # C2: the frozen DR3 dry run must be reproduced at the endpoint used.
    try:
        ep3, _, dr3 = select(order, "gaiadr3.nss_two_body_orbit", WANTED, dr4bh.PERIOD_MAX_DR3, q)
        got = sorted(c["source_id"] for c in dr3)
        res["dr3_dryrun"] = {"endpoint": ep3, "ids": got, "reproduced": got == sorted(dr4bh.DR3_DRYRUN_IDS)}
    except Exception as e:
        res["dr3_dryrun"] = {"error": str(e)[:300], "reproduced": False}
    orbit_tables = [t for t, cols in tabs.items() if "a_thiele_innes" in cols]
    res["orbit_tables"] = sorted(orbit_tables)
    cands, mismatch, failed, per_table = {}, {}, {}, {}
    for t in sorted(orbit_tables):
        missing = [c for c in REQUIRED if c not in tabs[t]]
        if missing:
            mismatch[t] = missing
            continue
        cols = [c for c in WANTED if c in tabs[t]]
        try:
            ep, rows, sel = select(order, t, cols, dr4bh.PERIOD_MAX_DR4, q)
        except Exception as e:
            failed[t] = str(e)[:300]
            continue
        per_table[t] = {"endpoint": ep, "prefilter_rows": len(rows), "selected": len(sel)}
        for c in sel:
            cands.setdefault(c["source_id"], c)
    res["schema_mismatch"] = mismatch
    res["query_failed"] = failed
    res["per_table"] = per_table
    cand_list = sorted(cands.values(), key=lambda c: c["period"])
    src_table = find_source_table(tabs, a.release)
    ctrl = controls(order, tabs, src_table, set(cands), q)
    res["controls"] = ctrl
    n_ctrl = sum(1 for c in ctrl if c["selected"])
    if not orbit_tables or (mismatch and not cand_list and not failed):
        res["status"] = "SCHEMA_MISMATCH"
    elif failed:
        res["status"] = "INCOMPLETE_QUERY_FAILED"  # never grade a partial count
        res["grades_if_complete"] = dr4bh.grade_all(cand_list, n_ctrl, forecasts)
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
    json.dump(tapclient.LOG, open(os.path.join(out_dir, "queries.json"), "w"), indent=1)
    print(json.dumps({k: res.get(k) for k in ("status", "n_all", "n_clean", "controls_found")}, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
