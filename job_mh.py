# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Munim, Inc. (MV2, mv2@munimtech.com)
"""Job for AMENDMENT-2026-11-29-mh-candidates.md: do Gaia DR4 orbits confirm the 389 dormant black hole
candidates that Mueller-Horn et al. (2026, A&A 709, A62) inferred from Gaia DR3 summary statistics?

python job_mh.py --out-dir out [--endpoint https://gea.esac.esa.int/tap-server/tap] [--release gaiadr4]

Standard library only. Phase A (any time): download the authors' Zenodo catalogue, apply the frozen selection
(must give exactly 389), check that none of the 389 has a DR3 Thiele-Innes orbit, and run the Gaia BH2 positive
control on its DR3 orbit. Phase B (only after 2026-12-02 11:30 UTC): map the 389 to DR4 source_ids, fetch every
DR4 orbit with Thiele-Innes constants, and grade P1/P2 with mh_grade.grade. Made with AI agents working in MV2's
name.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import os
import time
import urllib.parse
import urllib.request

import mh_grade as g

ZENODO = ("https://zenodo.org/api/records/19181131/files/"
          "RGB+BH_candidates_from_GaiaDR3_summary_diagnostics.csv/content")
ZENODO_BYTES = 9952764
ENDPOINTS = ["https://gea.esac.esa.int/tap-server/tap", "https://gaia.aip.de/tap"]
NOT_BEFORE_UNIX = 1796211000  # 2026-12-02T11:30:00Z
BH2 = ("Gaia BH2", "5870569352746779008", 1.07)  # M1 from El-Badry et al. 2023 if not in the catalogue
TI = ["a_thiele_innes", "b_thiele_innes", "f_thiele_innes", "g_thiele_innes"]
WANTED = ["source_id", "nss_solution_type", "period", "eccentricity", "parallax", "parallax_error",
          "significance", "goodness_of_fit"] + TI
LOG = []
BATCH = 100


def tap(endpoint, adql, timeout=900):
    data = urllib.parse.urlencode({"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": adql}).encode()
    req = urllib.request.Request(endpoint.rstrip("/") + "/sync", data=data,
                                 headers={"User-Agent": "mv2-dr4mh/0.1 (research; Munim, Inc.)"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = r.read().decode("utf-8", "replace")
    LOG.append({"endpoint": endpoint, "adql": adql[:500], "seconds": round(time.time() - t0, 1),
                "bytes": len(text), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    if text.lstrip().startswith("<"):
        raise RuntimeError("TAP error: " + text[:800])
    time.sleep(0.5)
    return list(csv.DictReader(io.StringIO(text)))


def batched_in(endpoint, table, cols, idcol, ids):
    out = []
    ids = sorted(set(ids))
    for i in range(0, len(ids), BATCH):
        chunk = ids[i:i + BATCH]
        out += tap(endpoint, "SELECT " + ",".join(cols) + " FROM " + table + " WHERE " + idcol + " IN (" +
                   ",".join(chunk) + ")")
    return out


def download(data_dir):
    path = os.path.join(data_dir or ".", "mh_rgb.csv")
    if not (os.path.exists(path) and os.path.getsize(path) == ZENODO_BYTES):
        req = urllib.request.Request(ZENODO, headers={"User-Agent": "mv2-dr4mh/0.1 (research; Munim, Inc.)"})
        with urllib.request.urlopen(req, timeout=600) as r, open(path, "wb") as fh:
            fh.write(r.read())
    raw = open(path, "rb").read()
    return raw, list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))


def schema(endpoint, release):
    rows = tap(endpoint, "SELECT table_name, column_name FROM TAP_SCHEMA.columns WHERE table_name LIKE '"
               + release + ".%'")
    tabs = {}
    for r in rows:
        tabs.setdefault(r["table_name"].strip(), set()).add(r["column_name"].strip().lower())
    return tabs


def map_to_dr4(endpoint, tabs, release, sel, cone=True):
    """DR3 source_id -> DR4 source_id: neighbourhood table if any, else identical id in gaia_source,
    else 1-arcsec cone at the DR3 position moved to J2017.5 with DR3 proper motion."""
    dr3ids = [str(r["source_id"]).strip() for r in sel]
    mapping, how = {}, {}
    nb = [t for t, c in sorted(tabs.items()) if "dr3_source_id" in c]
    if nb:
        t = nb[0]
        other = "dr4_source_id" if "dr4_source_id" in tabs[t] else "source_id"
        cols = ["dr3_source_id", other] + (["angular_distance"] if "angular_distance" in tabs[t] else [])
        best = {}
        for r in batched_in(endpoint, t, cols, "dr3_source_id", dr3ids):
            k = str(r["dr3_source_id"]).strip()
            d = g._f(r.get("angular_distance")) or 0.0
            if k not in best or d < best[k][1]:
                best[k] = (str(r[other]).strip(), d)
        for k, (v, _) in best.items():
            mapping[k], how[k] = v, "neighbourhood:" + t
    src = release + ".gaia_source"
    if src in tabs:
        rest = [i for i in dr3ids if i not in mapping]
        for r in batched_in(endpoint, src, ["source_id"], "source_id", rest):
            k = str(r["source_id"]).strip()
            mapping[k], how[k] = k, "same_id"
        for r in (sel if cone else []):
            k = str(r["source_id"]).strip()
            if k in mapping:
                continue
            ra, dec = float(r["ra"]), float(r["dec"])
            pmra, pmdec = g._f(r.get("pmra")) or 0.0, g._f(r.get("pmdec")) or 0.0
            dec2 = dec + 1.5 * pmdec / 3.6e6
            ra2 = ra + 1.5 * pmra / 3.6e6 / max(math.cos(math.radians(dec)), 1e-6)
            try:
                rows = tap(endpoint, "SELECT source_id, DISTANCE(POINT('ICRS',ra,dec),POINT('ICRS'," + repr(ra2) +
                           "," + repr(dec2) + ")) AS d FROM " + src + " WHERE 1=CONTAINS(POINT('ICRS',ra,dec),"
                           "CIRCLE('ICRS'," + repr(ra2) + "," + repr(dec2) + ",0.000277778)) ORDER BY d")
            except Exception as e:
                LOG.append({"cone_error": k, "error": str(e)[:200]})
                continue
            if rows:
                mapping[k], how[k] = str(rows[0]["source_id"]).strip(), "cone"
    return mapping, how


def orbits(endpoint, tabs, ids):
    found = {}
    for t, cols in sorted(tabs.items()):
        if "a_thiele_innes" not in cols:
            continue
        want = [c for c in WANTED if c in cols]
        for r in batched_in(endpoint, t, want, "source_id", ids):
            r["table"] = t
            found.setdefault(str(r["source_id"]).strip(), []).append(r)
    return found


def best_orbit(rows, m1):
    """The orbit row used for grading: among rows passing the frozen cuts, the highest significance;
    else the first row (reported, not counted as a black hole)."""
    ev = [(r, g.evaluate_orbit(r, m1)) for r in rows]
    ok = [x for x in ev if x[1]["ok"]]
    pool = ok or ev
    return max(pool, key=lambda x: g._f(x[0].get("significance")) or 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="out")
    ap.add_argument("--data-dir", default="")
    ap.add_argument("--endpoint", default="")
    ap.add_argument("--release", default="gaiadr4")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    res = {"rules": "AMENDMENT-2026-11-29-mh-candidates.md", "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                                                       time.gmtime())}
    raw, rows = download(a.data_dir)
    res["catalogue"] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "rows": len(rows),
                        "bytes_as_frozen": len(raw) == ZENODO_BYTES}
    variant, sel, high = g.select(rows)
    res["selection"] = {"variant": variant, "n": len(sel), "n_highmass_same_quality": len(high),
                        "all_variants": {n: [len(s), len(h)] for n, s, h in g.select_variants(rows)}}
    with open(os.path.join(a.out_dir, "selected.csv"), "w", newline="") as fh:
        keys = ["source_id", "ra", "dec", "pmra", "pmdec", "parallax", "phot_g_mean_mag", "mass", "radius",
                "fit_period", "fit_companion_mass", "fit_companion_mass_errlow", "mass_significance"]
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for r in sorted(sel, key=lambda r: int(r["source_id"])):
            w.writerow({k: r.get(k, "") for k in keys})
    if variant is None:
        res["status"] = "SELECTION_MISMATCH"
        return finish(a.out_dir, res)
    m1 = {str(r["source_id"]).strip(): g._f(r.get("mass")) or 1.2 for r in rows}
    ids = [str(r["source_id"]).strip() for r in sel]
    endpoints = [a.endpoint] if a.endpoint else ENDPOINTS
    # Phase A on DR3: C0 none of the 389 has a DR3 Thiele-Innes orbit; C1 Gaia BH2 recovered with M2 >= 3.
    for ep in endpoints:
        try:
            dr3 = orbits(ep, {"gaiadr3.nss_two_body_orbit": set(WANTED)}, ids + [BH2[1]])
            res["dr3_endpoint"] = ep
            break
        except Exception as e:
            LOG.append({"endpoint_error": ep, "error": str(e)[:300]})
            dr3 = None
    if dr3 is None:
        res["status"] = "NO_TAP"
        return finish(a.out_dir, res)
    res["C0_dr3_orbits_among_selected"] = sorted(k for k in dr3 if k in set(ids))
    bh2_m1 = m1.get(BH2[1], BH2[2])
    c1 = best_orbit(dr3.get(BH2[1], []), bh2_m1)[1] if dr3.get(BH2[1]) else {"m2": None, "ok": False}
    res["C1_dr3"] = {"m1": bh2_m1, "m2": c1["m2"], "ok": c1["ok"], "pass": bool(c1["ok"] and c1["m2"]
                                                                                   and c1["m2"] >= g.M2_MIN)}
    if a.release == "gaiadr4" and time.time() < NOT_BEFORE_UNIX:
        res["status"] = "PHASE_A_ONLY_TOO_EARLY"
        return finish(a.out_dir, res)
    # Phase B: DR4.
    endpoint, tabs = None, {}
    for ep in endpoints:
        try:
            tabs = schema(ep, a.release)
            if tabs:
                endpoint = ep
                break
        except Exception as e:
            LOG.append({"endpoint_error": ep, "error": str(e)[:300]})
    if endpoint is None:
        res["status"] = "NO_RELEASE_TABLES"
        return finish(a.out_dir, res)
    res["endpoint"] = endpoint
    json.dump({k: sorted(v) for k, v in tabs.items()}, open(os.path.join(a.out_dir, "schema.json"), "w"), indent=1)
    mapping, how = map_to_dr4(endpoint, tabs, a.release, sel)
    bmap, _ = map_to_dr4(endpoint, tabs, a.release, [{"source_id": BH2[1], "ra": "207.56971494177265",
                                                    "dec": "-59.23900523844159", "pmra": "-7.755380383954656",
                                                    "pmdec": "-5.509830181525644"}])
    dr4 = orbits(endpoint, tabs, list(mapping.values()) + list(bmap.values()))
    b2 = dr4.get(bmap.get(BH2[1], ""), [])
    c1b = best_orbit(b2, bh2_m1)[1] if b2 else {"m2": None, "ok": False}
    control_ok = bool(c1b["ok"] and c1b["m2"] and c1b["m2"] >= g.M2_MIN)
    res["C1_dr4"] = {"dr4_id": bmap.get(BH2[1]), "m2": c1b["m2"], "ok": c1b["ok"], "pass": control_ok}
    per = []
    n_orbit = n_bh = 0
    for r in sel:
        k = str(r["source_id"]).strip()
        d4 = mapping.get(k)
        o = dr4.get(d4, []) if d4 else []
        row = {"dr3_source_id": k, "dr4_source_id": d4 or "", "match": how.get(k, "none"),
               "m1": m1[k], "fit_period": r.get("fit_period"), "fit_companion_mass": r.get("fit_companion_mass"),
               "has_orbit": bool(o), "table": "", "nss_solution_type": "", "period": "", "eccentricity": "",
               "significance": "", "a0": "", "f_m": "", "m2_dark": "", "passes_cuts": False, "black_hole": False}
        if o:
            n_orbit += 1
            br, ev = best_orbit(o, m1[k])
            bh = bool(ev["ok"] and ev["m2"] is not None and ev["m2"] >= g.M2_MIN)
            n_bh += bh
            row.update(table=br["table"], nss_solution_type=br.get("nss_solution_type", ""),
                       period=br.get("period"), eccentricity=br.get("eccentricity", ""),
                       significance=br.get("significance", ""), a0=ev["a0"], f_m=ev["f_m"], m2_dark=ev["m2"],
                       passes_cuts=ev["ok"], black_hole=bh)
        per.append(row)
    n_matched = sum(1 for r in per if r["dr4_source_id"])
    res.update(g.grade(n_matched, n_orbit, n_bh, control_ok))
    ratios = sorted(float(r["fit_companion_mass"]) / r["m2_dark"] for r in per
                    if r["has_orbit"] and r["passes_cuts"] and r["m2_dark"])
    res["P3_mass_ratio_median_report_only"] = ratios[len(ratios) // 2] if ratios else None
    # Report-only comparison sample (companion mass 1-3, 1 in 10 by source_id).
    comp = g.comparison_sample(rows, variant)
    cmap, _ = map_to_dr4(endpoint, tabs, a.release, comp, cone=False)
    corb = orbits(endpoint, tabs, list(cmap.values()))
    res["comparison_report_only"] = {"n": len(comp), "n_matched": len(cmap),
                                     "n_orbit": sum(1 for v in cmap.values() if v in corb)}
    res["status"] = "GRADED"
    with open(os.path.join(a.out_dir, "per_candidate.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(per[0].keys()))
        w.writeheader()
        w.writerows(per)
    return finish(a.out_dir, res)


def finish(out_dir, res):
    json.dump(res, open(os.path.join(out_dir, "results.json"), "w"), indent=1, default=str)
    json.dump(LOG, open(os.path.join(out_dir, "queries.json"), "w"), indent=1)
    print(json.dumps({k: res.get(k) for k in ("status", "selection", "C0_dr3_orbits_among_selected", "C1_dr3",
                                               "P1", "P2", "n_bh")}, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
