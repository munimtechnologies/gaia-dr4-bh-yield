# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Munim, Inc. (MV2, mv2@munimtech.com)
"""Frozen grader for AMENDMENT-2026-11-29-mh-candidates.md (Gaia DR4 test of the Mueller-Horn et al. 2026
dormant black hole candidates). Standard library only. Made with AI agents working in MV2's name.

Pure functions: catalogue selection, Thiele-Innes -> a0, mass function, dark-companion mass, Wilson interval,
and the three frozen verdicts. job_mh.py does the network part; test_mh_grade.py checks this file by hand-traced
numbers.
"""
import math

EXPECTED_N = 389            # RGB+BH candidates, Mueller-Horn et al. 2026 (A&A 709, A62), Zenodo v2
EXPECTED_N_HIGHMASS = 1088  # companion mass >= 3 with good stellar parameters, before cleaning
P1_PREDICTED = 0.63         # "about 63% of our candidates could then receive astrometric binary orbits" (DR4)
M2_MIN = 3.0                # solar masses: their own candidate threshold
PERIOD_MAX = 7000.0         # same as gaia-dr4-bh-yield PREREGISTRATION.md (DR4)
Z95 = 1.959963984540054
FLAGS_CLEAN = ("flag_rv", "flag_parx", "flag_phot", "flag_nss")


def _b(x):
    return str(x).strip().lower() in ("true", "1", "t", "yes")


def _f(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def select_variants(rows):
    """Frozen selection variants, tried in this order; the first giving exactly EXPECTED_N is used.
    The flag polarity (True = removed) is fixed by the paper's arithmetic 1088 - 699 = 389; the two variants
    only cover the unknown polarity of flag_quality."""
    def hi(r):
        m = _f(r.get("fit_companion_mass"))
        return m is not None and m >= M2_MIN

    def clean(r):
        return not any(_b(r.get(k)) for k in FLAGS_CLEAN)

    return [
        ("V1 mass>=3, quality True, rv/parx/phot/nss False",
         [r for r in rows if hi(r) and _b(r.get("flag_quality")) and clean(r)],
         [r for r in rows if hi(r) and _b(r.get("flag_quality"))]),
        ("V2 mass>=3, quality False, rv/parx/phot/nss False",
         [r for r in rows if hi(r) and not _b(r.get("flag_quality")) and clean(r)],
         [r for r in rows if hi(r) and not _b(r.get("flag_quality"))]),
    ]


def select(rows):
    """Returns (variant_name, selected_rows, highmass_rows) or (None, [], []) if no variant gives EXPECTED_N."""
    for name, sel, high in select_variants(rows):
        if len(sel) == EXPECTED_N:
            return name, sel, high
    return None, [], []


def comparison_sample(rows, variant):
    """Report-only comparison: same clean flags and quality polarity, companion mass in [1, 3),
    deterministic 1-in-10 subsample by source_id."""
    want_q = variant.startswith("V1")
    out = []
    for r in rows:
        m = _f(r.get("fit_companion_mass"))
        if m is None or not (1.0 <= m < M2_MIN):
            continue
        if _b(r.get("flag_quality")) != want_q or any(_b(r.get(k)) for k in FLAGS_CLEAN):
            continue
        if int(str(r["source_id"]).strip()) % 10 == 0:
            out.append(r)
    return out


def a0_thiele_innes(A, B, F, G):
    """Semi-major axis of the photocentre orbit (same units as A..G)."""
    u = (A * A + B * B + F * F + G * G) / 2.0
    v = A * G - B * F
    return math.sqrt(u + math.sqrt(max((u + v) * (u - v), 0.0)))


def mass_function(a0_mas, parallax_mas, period_days):
    """Astrometric mass function (solar masses) assuming a dark companion: (a0/plx)^3 / P_yr^2."""
    a_au = a0_mas / parallax_mas
    p_yr = period_days / 365.25
    return a_au ** 3 / p_yr ** 2


def dark_companion_mass(f_m, m1):
    """Solve M2^3 / (M1 + M2)^2 = f_M for M2 by bisection (monotonic in M2)."""
    lo, hi = 0.0, 1000.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mid ** 3 - f_m * (m1 + mid) ** 2 > 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def evaluate_orbit(row, m1):
    """row: a DR4 orbit row (dict of strings). Returns dict with ok (passes the frozen quality cuts),
    a0, f_m, m2. Quality cuts as gaia-dr4-bh-yield: plx/err > 5, significance > 5 (if given),
    plx/err > 20000/P, P < 7000 d."""
    A, B, F, G = (_f(row.get(k)) for k in ("a_thiele_innes", "b_thiele_innes", "f_thiele_innes",
                                           "g_thiele_innes"))
    P, plx, err = _f(row.get("period")), _f(row.get("parallax")), _f(row.get("parallax_error"))
    sig = _f(row.get("significance"))
    out = {"ok": False, "a0": None, "f_m": None, "m2": None}
    if None in (A, B, F, G, P, plx) or plx <= 0 or P <= 0:
        return out
    a0 = a0_thiele_innes(A, B, F, G)
    fm = mass_function(a0, plx, P)
    m2 = dark_companion_mass(fm, m1)
    out.update(a0=a0, f_m=fm, m2=m2)
    snr = plx / err if err and err > 0 else 0.0
    out["ok"] = (snr > 5 and (sig is None or sig > 5) and snr > 20000.0 / P and P < PERIOD_MAX)
    return out


def wilson(k, n, z=Z95):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def grade(n_matched, n_orbit, n_bh, control_ok):
    """Frozen verdicts.
    P1: orbit fraction vs 0.63 -> AS_PREDICTED / FEWER / MORE (Wilson 95%).
    P2: 'a few' new black holes -> NONE (0) / A_FEW (1-9) / MANY (>=10); purity N_bh/N_orbit with
        MOSTLY_CONTAMINANTS if its Wilson upper bound < 0.5.
    Gate: control_ok (Gaia BH2 recovered with M2 >= 3 by the same code) else P2 is UNGRADABLE."""
    lo, hi = wilson(n_orbit, n_matched)
    if n_matched == 0:
        p1 = "UNGRADABLE"
    elif hi < P1_PREDICTED:
        p1 = "FEWER"
    elif lo > P1_PREDICTED:
        p1 = "MORE"
    else:
        p1 = "AS_PREDICTED"
    if not control_ok:
        p2 = "UNGRADABLE"
    elif n_bh == 0:
        p2 = "NONE"
    elif n_bh <= 9:
        p2 = "A_FEW"
    else:
        p2 = "MANY"
    plo, phi = wilson(n_bh, n_orbit)
    purity = ("UNGRADABLE" if (n_orbit == 0 or not control_ok)
              else ("MOSTLY_CONTAMINANTS" if phi < 0.5 else "NOT_MOSTLY_CONTAMINANTS"))
    return {"n_matched": n_matched, "n_orbit": n_orbit, "f_orbit": (n_orbit / n_matched if n_matched else None),
            "f_orbit_95": [lo, hi], "P1": p1, "n_bh": n_bh, "P2": p2,
            "purity": (n_bh / n_orbit if n_orbit else None), "purity_95": [plo, phi], "P2_purity": purity}
