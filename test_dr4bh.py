# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Munim, Inc. (MV2, mv2@munimtech.com)
"""Tests for the frozen grader. Run: python -m unittest -v test_dr4bh (standard library, no network).
Expected values are traced by hand in PREREGISTRATION.md section 7 and come from the DR3 dry run."""
import math
import unittest

import dr4bh

# Gaia DR3 nss_two_body_orbit rows that pass the selection (calibration/dr3_dryrun.csv, Gaia@AIP TAP, 2026-11-28).
DR3_ROWS = [
    {"source_id": "6281177228434199296", "period": 153.94723620655344, "eccentricity": 0.18008894369908432,
     "parallax": 4.283042921029034, "parallax_error": 0.03159349, "significance": 24.306805,
     "a_thiele_innes": 1.7835721651071543, "b_thiele_innes": -3.0846289018714095,
     "f_thiele_innes": 3.6738342617816797, "g_thiele_innes": -1.8561286376609982, "a0": 5.222968071810499},
    {"source_id": "4373465352415301632", "period": 185.7656578920495, "eccentricity": 0.48893589298452034,
     "parallax": 2.0954515888832432, "parallax_error": 0.01745574, "significance": 13.56551,
     "a_thiele_innes": -0.262289119199277, "b_thiele_innes": 2.9291159041806485,
     "f_thiele_innes": 1.5248071482113947, "g_thiele_innes": 0.5343685858549198, "a0": 2.9775164745936613},
    {"source_id": "3640889032890567040", "period": 1076.2228768889636, "eccentricity": 0.9528616009619927,
     "parallax": 9.658611468239817, "parallax_error": 0.0399548, "significance": 7.6691723,
     "a_thiele_innes": 16.198410151962904, "b_thiele_innes": 9.584554376937087,
     "f_thiele_innes": -86.52770335442429, "g_thiele_innes": 45.59139151479529, "a0": 98.31354742715453},
    {"source_id": "5870569352746779008", "period": 1352.2889370485916, "eccentricity": 0.5323278531135168,
     "parallax": 0.8591918579064037, "parallax_error": 0.018293705, "significance": 39.845856,
     "a_thiele_innes": 2.4782304757441582, "b_thiele_innes": 2.450441573436567,
     "f_thiele_innes": -1.9827446468097314, "g_thiele_innes": 3.007833547600995, "a0": 3.8799628114055875},
    {"source_id": "4467000291193143808", "period": 1647.577972447332, "eccentricity": 0.8795912930679389,
     "parallax": 0.5581418989054576, "parallax_error": 0.037366133, "significance": 6.361479,
     "a_thiele_innes": 0.13726528440729405, "b_thiele_innes": 3.349295336877463,
     "f_thiele_innes": 5.079955151908572, "g_thiele_innes": 4.671959310546059, "a0": 7.341378434441008},
]
DR3_F = [10.21, 11.09, 121.47, 6.72, 111.84]

FORECASTS = [
    {"id": "N_LOOSE", "L": "27", "U": "32", "subset": "all", "graded": "yes"},
    {"id": "N_DR3CUTS", "L": "13", "U": "18", "subset": "all", "graded": "no"},
    {"id": "D_SUB", "L": "61", "U": "210", "subset": "e05_or_f10", "graded": "yes"},
    {"id": "M_DYN", "L": "0.4", "U": "112", "subset": "all", "graded": "yes"},
]


def candidates_from(rows, period_max):
    out = []
    for r in rows:
        ok, a0, fm = dr4bh.evaluate(r, period_max)
        if ok:
            out.append({"source_id": r["source_id"], "period": r["period"], "eccentricity": r["eccentricity"],
                        "f_m": fm})
    return out


class TestGeometry(unittest.TestCase):
    def test_a0_face_on_circular(self):
        self.assertAlmostEqual(dr4bh.a0_from_thiele_innes(2.0, 0.0, 0.0, 2.0), 2.0, places=9)

    def test_a0_edge_on(self):
        self.assertAlmostEqual(dr4bh.a0_from_thiele_innes(3.0, 0.0, 0.0, 0.0), 3.0, places=9)

    def test_a0_matches_archive_adql(self):
        for r in DR3_ROWS:
            a0 = dr4bh.a0_from_thiele_innes(r["a_thiele_innes"], r["b_thiele_innes"],
                                            r["f_thiele_innes"], r["g_thiele_innes"])
            self.assertAlmostEqual(a0, r["a0"], places=6)

    def test_mass_function_units(self):
        self.assertAlmostEqual(dr4bh.mass_function(1.0, 1.0, 365.25), 1.0, places=12)
        self.assertAlmostEqual(dr4bh.mass_function(2.0, 1.0, 730.5), 2.0, places=12)

    def test_companion_mass(self):
        self.assertAlmostEqual(dr4bh.companion_mass(8.0 / 9.0, 1.0), 2.0, places=6)
        self.assertAlmostEqual(dr4bh.companion_mass(5.0, 0.0), 5.0, places=6)


class TestSelection(unittest.TestCase):
    def test_dr3_dry_run_all_pass_with_hand_traced_f(self):
        for r, f_hand in zip(DR3_ROWS, DR3_F):
            ok, a0, fm = dr4bh.evaluate(r, dr4bh.PERIOD_MAX_DR3)
            self.assertTrue(ok, r["source_id"])
            self.assertAlmostEqual(fm, f_hand, delta=0.1)

    def test_cuts_reject(self):
        r = dict(DR3_ROWS[1])
        r["significance"] = 4.9
        self.assertFalse(dr4bh.evaluate(r, 4000.0)[0])
        r = dict(DR3_ROWS[1])
        r["parallax_error"] = 0.02  # parallax/error = 104.8 < 20000/185.8 = 107.7
        self.assertFalse(dr4bh.evaluate(r, 4000.0)[0])
        r = dict(DR3_ROWS[3])
        self.assertFalse(dr4bh.evaluate(r, 1000.0)[0])  # period cut
        r = dict(DR3_ROWS[3])
        r["a_thiele_innes"] = ""
        self.assertFalse(dr4bh.evaluate(r, 4000.0)[0])

    def test_low_mass_function_rejected(self):
        r = dict(DR3_ROWS[3])
        for k in ("a_thiele_innes", "b_thiele_innes", "f_thiele_innes", "g_thiele_innes"):
            r[k] = r[k] / 2.0  # a0 halves, f_M falls by 8 to 0.84
        self.assertFalse(dr4bh.evaluate(r, 4000.0)[0])

    def test_clean(self):
        cands = candidates_from(DR3_ROWS, dr4bh.PERIOD_MAX_DR3)
        clean = [c["source_id"] for c in cands if dr4bh.is_clean(c["eccentricity"], c["f_m"])]
        self.assertEqual(clean, ["6281177228434199296", "4373465352415301632", "5870569352746779008"])


class TestStatistics(unittest.TestCase):
    def test_poisson_ci_garwood(self):
        lo, hi = dr4bh.poisson_ci(0)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, -math.log(0.025), delta=1e-4)
        lo, hi = dr4bh.poisson_ci(1)
        self.assertAlmostEqual(lo, -math.log(0.975), delta=1e-4)
        self.assertAlmostEqual(hi, 5.5716, delta=5e-3)
        lo, hi = dr4bh.poisson_ci(2)
        self.assertAlmostEqual(lo, 0.2422, delta=5e-3)
        self.assertAlmostEqual(hi, 7.2247, delta=5e-3)
        lo, hi = dr4bh.poisson_ci(5)
        self.assertAlmostEqual(lo, 1.6235, delta=1e-2)
        self.assertAlmostEqual(hi, 11.6683, delta=1e-2)
        lo, hi = dr4bh.poisson_ci(10)
        self.assertAlmostEqual(lo, 4.7954, delta=1e-2)
        self.assertAlmostEqual(hi, 18.3904, delta=1e-2)

    def test_clopper_pearson(self):
        lo, hi = dr4bh.clopper_pearson(0, 10)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 1.0 - 0.025 ** 0.1, delta=1e-6)
        lo, hi = dr4bh.clopper_pearson(10, 10)
        self.assertAlmostEqual(lo, 0.025 ** 0.1, delta=1e-6)
        self.assertEqual(hi, 1.0)

    def test_grade_count(self):
        self.assertEqual(dr4bh.grade_count(5, 0.4, 61, 210)[0], "TOO_HIGH")
        self.assertEqual(dr4bh.grade_count(5, 0.4, 1.4, 112)[0], "CONSISTENT")
        self.assertEqual(dr4bh.grade_count(100, 2.0 / 3.0, 0, 3)[0], "TOO_LOW")
        self.assertEqual(dr4bh.grade_count(0, 0.4, 27, 32)[0], "TOO_HIGH")


class TestGradeAll(unittest.TestCase):
    def test_dr3_as_if_dr4(self):
        cands = candidates_from(DR3_ROWS, dr4bh.PERIOD_MAX_DR3)
        res = dr4bh.grade_all(cands, 2, FORECASTS)
        self.assertEqual(res["status"], "GRADED")
        self.assertEqual(res["n_all"], 5)
        self.assertEqual(res["n_clean"], 3)
        self.assertEqual(res["n_subset_e05_or_f10"], 5)
        v = {f["id"]: f["verdict"] for f in res["forecasts"]}
        self.assertEqual(sorted(v), ["D_SUB", "M_DYN", "N_LOOSE"])
        self.assertEqual(v["N_LOOSE"], "TOO_HIGH")
        self.assertEqual(v["D_SUB"], "TOO_HIGH")
        self.assertEqual(v["M_DYN"], "CONSISTENT")
        self.assertEqual(res["shape"]["S1"]["verdict"], "TOO_FEW")

    def test_controls_gate(self):
        cands = candidates_from(DR3_ROWS, dr4bh.PERIOD_MAX_DR3)
        self.assertEqual(dr4bh.grade_all(cands, 1, FORECASTS)["status"], "UNGRADABLE")


if __name__ == "__main__":
    unittest.main()
