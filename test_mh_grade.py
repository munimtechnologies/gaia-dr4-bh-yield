# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Munim, Inc. (MV2, mv2@munimtech.com)
"""Hand-traced tests for mh_grade.py (AMENDMENT-2026-11-29-mh-candidates.md). Run: python test_mh_grade.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mh_grade as g  # noqa: E402

# Gaia DR3 nss_two_body_orbit rows, fetched by hand from gaia.aip.de TAP on 2026-11-29 (positive controls).
BH2_DR3 = {"source_id": "5870569352746779008", "period": "1352.2889370485916", "parallax": "0.8591918579064037",
           "parallax_error": "0.018293705", "significance": "39.845856",
           "a_thiele_innes": "2.4782304757441582", "b_thiele_innes": "2.450441573436567",
           "f_thiele_innes": "-1.9827446468097314", "g_thiele_innes": "3.007833547600995"}
BH1_DR3 = {"source_id": "4373465352415301632", "period": "185.7656578920495", "parallax": "2.0954515888832432",
           "parallax_error": "0.01745574", "significance": "13.56551",
           "a_thiele_innes": "-0.262289119199277", "b_thiele_innes": "2.9291159041806485",
           "f_thiele_innes": "1.5248071482113947", "g_thiele_innes": "0.5343685858549198"}


class TestGeometry(unittest.TestCase):
    def test_face_on_and_edge_on(self):
        # i=0, omega=Omega=0: A=G=a, B=F=0 -> a0=a. i=90: G=0 -> u=a^2/2, v=0 -> a0=a.
        self.assertAlmostEqual(g.a0_thiele_innes(2.0, 0.0, 0.0, 2.0), 2.0, places=12)
        self.assertAlmostEqual(g.a0_thiele_innes(2.0, 0.0, 0.0, 0.0), 2.0, places=12)

    def test_mass_function_units(self):
        # a0/plx = 1 au, P = 1 yr -> f_M = 1 Msun
        self.assertAlmostEqual(g.mass_function(1.0, 1.0, 365.25), 1.0, places=12)

    def test_dark_companion_mass(self):
        # M2^3/(M1+M2)^2 with M1=1, M2=3: 27/16 = 1.6875
        self.assertAlmostEqual(g.dark_companion_mass(1.6875, 1.0), 3.0, places=9)


class TestControls(unittest.TestCase):
    def test_bh2_dr3(self):
        # by hand: u=12.56231, v=12.31270, a0=3.87996 mas, a=4.51583 au, P=3.70237 yr, f_M=6.7182
        e = g.evaluate_orbit(BH2_DR3, 1.07)
        self.assertAlmostEqual(e["a0"], 3.87996, places=3)
        self.assertAlmostEqual(e["f_m"], 6.7182, places=2)
        self.assertTrue(8.45 < e["m2"] < 8.58)   # by hand: root between 8.50 (g<0) and 8.53 (g>0)
        self.assertTrue(e["ok"])

    def test_bh1_dr3(self):
        # by hand: a0=2.97752 mas, a=1.42094 au, P=0.508599 yr, f_M=11.091
        e = g.evaluate_orbit(BH1_DR3, 0.93)
        self.assertAlmostEqual(e["a0"], 2.97752, places=3)
        self.assertTrue(11.0 < e["f_m"] < 11.2)
        self.assertTrue(e["m2"] >= g.M2_MIN)
        self.assertTrue(e["ok"])

    def test_quality_cut(self):
        r = dict(BH2_DR3, parallax_error="0.5")  # plx/err = 1.7 < 5
        self.assertFalse(g.evaluate_orbit(r, 1.07)["ok"])


class TestSelection(unittest.TestCase):
    def _row(self, sid, m, q, **flags):
        r = {"source_id": str(sid), "fit_companion_mass": str(m), "flag_quality": str(q)}
        for k in g.FLAGS_CLEAN:
            r[k] = str(flags.get(k, False))
        return r

    def test_variant_polarity(self):
        old = g.EXPECTED_N
        try:
            g.EXPECTED_N = 2
            rows = [self._row(1, 5, True), self._row(2, 4, True), self._row(3, 9, False),
                    self._row(4, 6, True, flag_nss=True), self._row(5, 2.9, True)]
            name, sel, high = g.select(rows)
            self.assertTrue(name.startswith("V1"))
            self.assertEqual([r["source_id"] for r in sel], ["1", "2"])
            self.assertEqual(len(high), 3)
            g.EXPECTED_N = 1
            name, sel, _ = g.select(rows)
            self.assertTrue(name.startswith("V2"))
            self.assertEqual(sel[0]["source_id"], "3")
            g.EXPECTED_N = 7
            self.assertIsNone(g.select(rows)[0])
        finally:
            g.EXPECTED_N = old

    def test_comparison_sample(self):
        rows = [self._row(10, 2.0, True), self._row(11, 2.0, True), self._row(20, 0.5, True),
                self._row(30, 2.5, False), self._row(40, 1.5, True, flag_phot=True)]
        self.assertEqual([r["source_id"] for r in g.comparison_sample(rows, "V1 x")], ["10"])


class TestGrade(unittest.TestCase):
    def test_wilson(self):
        lo, hi = g.wilson(0, 10)
        self.assertAlmostEqual(lo, 0.0, places=12)
        self.assertAlmostEqual(hi, 0.27753, places=4)   # z^2/n / (1 + z^2/n)
        lo, hi = g.wilson(5, 10)
        self.assertAlmostEqual(lo, 0.23659, places=4)
        self.assertAlmostEqual(hi, 0.76341, places=4)

    def test_verdicts(self):
        r = g.grade(389, 100, 3, True)
        self.assertEqual(r["P1"], "FEWER")
        self.assertEqual(r["P2"], "A_FEW")
        self.assertEqual(r["P2_purity"], "MOSTLY_CONTAMINANTS")
        self.assertEqual(g.grade(389, 245, 0, True)["P1"], "AS_PREDICTED")   # 0.630
        self.assertEqual(g.grade(389, 300, 12, True)["P1"], "MORE")
        self.assertEqual(g.grade(389, 300, 12, True)["P2"], "MANY")
        self.assertEqual(g.grade(389, 100, 0, True)["P2"], "NONE")
        self.assertEqual(g.grade(389, 100, 3, False)["P2"], "UNGRADABLE")
        self.assertEqual(g.grade(0, 0, 0, True)["P1"], "UNGRADABLE")


if __name__ == "__main__":
    unittest.main(verbosity=2)
