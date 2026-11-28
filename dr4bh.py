# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Munim, Inc. (MV2, mv2@munimtech.com)
"""Gaia DR4 dormant black hole yield scorecard: the frozen rules of PREREGISTRATION.md.

Standard library only, so the grader can be tested anywhere. Made with AI agents working in MV2's name.

Selection (section 3 of PREREGISTRATION.md), applied to every orbital solution that has Thiele-Innes constants:
  parallax/parallax_error > 5, significance (a0/sigma_a0) > 5, parallax/parallax_error > 20000 d / P,
  P < PERIOD_MAX (7000 d for DR4, 4000 d for the DR3 dry run), and astrometric mass function f_M >= 3 Msun.
f_M = (a0/parallax)^3 / (P/yr)^2 is a strict lower limit on the companion mass if the companion is dark.
"""
import math

YEAR_D = 365.25
F_MIN = 3.0
PERIOD_MAX_DR4 = 7000.0
PERIOD_MAX_DR3 = 4000.0
CLEAN_E_MAX = 0.85
CLEAN_F_MAX = 60.0

# DR3 dry run (calibration/dr3_dryrun.csv, run by hand 2026-11-28 before any DR4 data existed):
# 5 sources pass the selection; 2 are confirmed black holes (Gaia BH1, BH2); 6281177228434199296 and
# 3640889032890567040 were shown spurious by RV follow-up (Simon et al. 2026, arXiv:2603.20371);
# 4467000291193143808 (e = 0.88, f_M = 112) is not a confirmed black hole. 3 pass the 'clean' cut, 2 of them real.
DR3_PURITY_ALL = 2.0 / 5.0
DR3_PURITY_CLEAN = 2.0 / 3.0
DR3_DRYRUN_IDS = (
    "6281177228434199296",
    "4373465352415301632",
    "3640889032890567040",
    "5870569352746779008",
    "4467000291193143808",
)

# Positive controls for DR4: the three known Gaia black holes (DR3 source_id, DR3 ra, dec in degrees).
KNOWN_BH = (
    ("Gaia BH1", "4373465352415301632", 262.17120727595824, -0.5810919626714084),
    ("Gaia BH2", "5870569352746779008", 207.56971494177265, -59.23900523844159),
    ("Gaia BH3", "4318465066420528000", 294.82786250815144, 14.930979608612361),
)
CONTROLS_NEEDED = 2


def a0_from_thiele_innes(A, B, F, G):
    """Photocentre semi-major axis (same unit as A..G) from the Thiele-Innes constants."""
    u = 0.5 * (A * A + B * B + F * F + G * G)
    v = A * G - B * F
    d = u * u - v * v
    if d < 0.0:
        d = 0.0
    return math.sqrt(u + math.sqrt(d))


def mass_function(a0_mas, parallax_mas, period_d):
    """Astrometric mass function in solar masses, assuming the companion is dark."""
    a_au = a0_mas / parallax_mas
    p_yr = period_d / YEAR_D
    return a_au ** 3 / p_yr ** 2


def companion_mass(f, m1):
    """Solve m2^3 / (m1 + m2)^2 = f for m2 (solar masses). Reported, not used by any graded rule."""
    if f <= 0.0:
        return 0.0
    lo = f
    hi = f + 3.0 * m1 + 1.0
    while hi ** 3 / (m1 + hi) ** 2 < f:
        hi *= 2.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mid ** 3 / (m1 + mid) ** 2 < f:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _num(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        v = float(x)
    else:
        s = str(x).strip()
        if s == "" or s.lower() in ("nan", "null", "none", "--"):
            return None
        try:
            v = float(s)
        except ValueError:
            return None
    if v != v:
        return None
    return v


def evaluate(row, period_max):
    """Return (passes, a0, f_M) for one solution row (dict with the archive's column names)."""
    keys = ("a_thiele_innes", "b_thiele_innes", "f_thiele_innes", "g_thiele_innes",
            "period", "parallax", "parallax_error", "significance")
    vals = [_num(row.get(k)) for k in keys]
    if any(v is None for v in vals):
        return False, None, None
    A, B, F, G, period, plx, plx_err, sig = vals
    if period <= 0.0 or plx <= 0.0 or plx_err <= 0.0:
        return False, None, None
    poe = plx / plx_err
    a0 = a0_from_thiele_innes(A, B, F, G)
    fm = mass_function(a0, plx, period)
    ok = (poe > 5.0 and sig > 5.0 and poe > 20000.0 / period and period < period_max and fm >= F_MIN)
    return ok, a0, fm


def is_clean(ecc, fm):
    return ecc is not None and fm is not None and ecc < CLEAN_E_MAX and fm < CLEAN_F_MAX


def poisson_cdf(k, lam):
    """P(X <= k) for X ~ Poisson(lam)."""
    if k < 0:
        return 0.0
    if lam <= 0.0:
        return 1.0
    s = 0.0
    ll = math.log(lam)
    for i in range(k + 1):
        s += math.exp(-lam + i * ll - math.lgamma(i + 1))
    return min(s, 1.0)


def poisson_ci(n, alpha=0.05):
    """Exact (Garwood) two-sided confidence interval for a Poisson mean given n observed counts."""
    tail = alpha / 2.0
    top = n + 20.0 * math.sqrt(n + 1.0) + 20.0
    lo, hi = 0.0, top
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if poisson_cdf(n, mid) > tail:
            lo = mid
        else:
            hi = mid
    upper = 0.5 * (lo + hi)
    if n == 0:
        return 0.0, upper
    lo, hi = 0.0, top
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if poisson_cdf(n - 1, mid) > 1.0 - tail:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi), upper


def binom_cdf(k, n, p):
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    if p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 0.0
    s = 0.0
    for i in range(k + 1):
        s += math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
                      + i * math.log(p) + (n - i) * math.log(1.0 - p))
    return min(s, 1.0)


def clopper_pearson(k, n, alpha=0.05):
    """Exact two-sided interval for a binomial fraction k/n."""
    tail = alpha / 2.0
    if n <= 0:
        return 0.0, 1.0
    if k >= n:
        upper = 1.0
    else:
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if binom_cdf(k, n, mid) > tail:
                lo = mid
            else:
                hi = mid
        upper = 0.5 * (lo + hi)
    if k <= 0:
        return 0.0, upper
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if binom_cdf(k - 1, n, mid) > 1.0 - tail:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi), upper


def grade_count(n_all, purity, L, U, n_sub=None, alpha=0.05):
    """Frozen yield rule (PREREGISTRATION.md section 4).

    The number of real black holes among the selected candidates lies, at 95%, between
    floor = purity * lower95(n_sub or n_all) and ceiling = upper95(n_all).
    A forecast range [L, U] is TOO_HIGH if L > ceiling, TOO_LOW if U < floor, else CONSISTENT.
    """
    _, ceiling = poisson_ci(n_all, alpha)
    base = n_all if n_sub is None else n_sub
    lo_b, _ = poisson_ci(base, alpha)
    floor = purity * lo_b
    if L > ceiling:
        verdict = "TOO_HIGH"
    elif U < floor:
        verdict = "TOO_LOW"
    else:
        verdict = "CONSISTENT"
    return verdict, floor, ceiling


def median(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return None
    if n % 2:
        return s[n // 2]
    return 0.5 * (s[n // 2 - 1] + s[n // 2])


def shape_tests(clean):
    """S1 and S2 of section 5 on the clean candidates (list of dicts with 'period', 'eccentricity')."""
    out = {}
    n = len(clean)
    k = sum(1 for c in clean if c["eccentricity"] is not None and c["eccentricity"] > 0.1)
    lo, hi = clopper_pearson(k, n)
    if n < 5:
        s1 = "TOO_FEW"
    elif hi < 0.9:
        s1 = "FEWER_ECCENTRIC_THAN_FORECAST"
    else:
        s1 = "CONSISTENT"
    out["S1"] = {"k_e_gt_0.1": k, "n": n, "ci95": [lo, hi], "verdict": s1}
    med = median([c["period"] for c in clean])
    if n < 5:
        s2 = "TOO_FEW"
    elif 10 ** 2.5 <= med <= 10 ** 3.5:
        s2 = "CONSISTENT"
    else:
        s2 = "OUTSIDE"
    out["S2"] = {"median_period_d": med, "n": n, "verdict": s2}
    return out


def grade_all(candidates, controls_found, forecasts):
    """candidates: list of dicts with source_id, period, eccentricity, f_m. forecasts: list of dicts
    from forecasts.csv. controls_found: how many of the KNOWN_BH passed the selection."""
    n_all = len(candidates)
    clean = [c for c in candidates if is_clean(c.get("eccentricity"), c.get("f_m"))]
    n_clean = len(clean)
    sub = [c for c in candidates
           if (c.get("eccentricity") is not None and c["eccentricity"] >= 0.5) or c["f_m"] >= 10.0]
    res = {"n_all": n_all, "n_clean": n_clean, "n_subset_e05_or_f10": len(sub),
           "controls_found": controls_found, "controls_needed": CONTROLS_NEEDED,
           "purity_all": DR3_PURITY_ALL, "purity_clean": DR3_PURITY_CLEAN, "forecasts": []}
    if controls_found < CONTROLS_NEEDED:
        res["status"] = "UNGRADABLE"
        return res
    res["status"] = "GRADED"
    for fc in forecasts:
        if str(fc.get("graded", "")).strip().lower() != "yes":
            continue
        L = float(fc["L"])
        U = float(fc["U"])
        n_sub = len(sub) if fc.get("subset", "all") == "e05_or_f10" else None
        v, fl, ce = grade_count(n_all, DR3_PURITY_ALL, L, U, n_sub=n_sub)
        vc, flc, cec = grade_count(n_clean, DR3_PURITY_CLEAN, L, U)
        res["forecasts"].append({"id": fc["id"], "L": L, "U": U, "verdict": v, "floor": fl, "ceiling": ce,
                                 "verdict_clean": vc, "floor_clean": flc, "ceiling_clean": cec})
    res["shape"] = shape_tests(clean)
    return res
