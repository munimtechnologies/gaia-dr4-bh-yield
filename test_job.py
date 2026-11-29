# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Munim, Inc. (MV2, mv2@munimtech.com)
"""Offline tests of job.py v0.2 with a fake archive (no network). Made with AI agents working in MV2's name."""
import json
import os
import re
import tempfile
import unittest

import job
from test_dr4bh import DR3_ROWS

BH1_DR3 = "4373465352415301632"
BH2_DR3 = "5870569352746779008"
SCHEMA = {
    "gaiadr4.nss_two_body_orbit": set(job.WANTED),
    "gaiadr4.gaia_source": {"source_id", "ra", "dec"},
    "gaiadr4.dr3_neighbourhood": {"dr3_source_id", "dr4_source_id", "angular_distance"},
}


NEW_BH1 = "4373465352415301999"


def dr4_rows():
    bh1 = dict(DR3_ROWS[1], source_id=NEW_BH1)                # BH1 with a new DR4 id
    bh2 = dict(DR3_ROWS[3])                                   # BH2 keeps its DR3 id
    weak = dict(DR3_ROWS[0], source_id="1000000000000000002", significance=3.0)  # fails significance
    return [bh1, bh2, weak]


def in_range(rows, adql):
    """The fake archive honours the source_id range that query_chunked appends."""
    m = re.search(r"source_id >= (\d+) AND source_id < (\d+)$", adql)
    lo, hi = int(m.group(1)), int(m.group(2))
    return [r for r in rows if lo <= int(r["source_id"]) < hi]


def fake_q(fail_dr4=False):
    def q(endpoints, adql):
        if "FROM gaiadr3.nss_two_body_orbit" in adql:
            return endpoints[0], in_range([dict(r) for r in DR3_ROWS], adql)
        if "FROM gaiadr4.nss_two_body_orbit" in adql:
            if fail_dr4:
                raise RuntimeError("all endpoints failed")
            return endpoints[0], in_range(dr4_rows(), adql)
        if "FROM gaiadr4.dr3_neighbourhood" in adql:
            if adql.endswith(BH1_DR3):
                return endpoints[0], [{"dr4_source_id": NEW_BH1}]
            return endpoints[0], []
        if "FROM gaiadr4.gaia_source" in adql:
            return endpoints[0], []
        raise AssertionError(adql)
    return q


def schema(ep, release):
    return {k: set(v) for k, v in SCHEMA.items()}


class TestJob(unittest.TestCase):
    def run_job(self, **kw):
        d = tempfile.mkdtemp()
        job.main(["--out-dir", d], get_schema=schema, now=lambda: job.NOT_BEFORE_UNIX + 1, **kw)
        return json.load(open(os.path.join(d, "results.json"))), d

    def test_graded_with_neighbourhood_control(self):
        res, d = self.run_job(q=fake_q())
        self.assertTrue(res["dr3_dryrun"]["reproduced"])
        self.assertEqual(res["status"], "GRADED")
        self.assertEqual(res["n_all"], 2)
        ctrl = {c["name"]: c for c in res["controls"]}
        self.assertTrue(ctrl["Gaia BH1"]["selected"])
        self.assertIn("neighbourhood:gaiadr4.dr3_neighbourhood", ctrl["Gaia BH1"]["how"])
        self.assertTrue(ctrl["Gaia BH2"]["selected"])
        self.assertFalse(ctrl["Gaia BH3"]["selected"])
        self.assertEqual(res["controls_found"], 2)
        self.assertEqual(res["per_table"]["gaiadr4.nss_two_body_orbit"]["prefilter_rows"], 3)
        with open(os.path.join(d, "candidates.csv")) as fh:
            self.assertEqual(len(fh.read().strip().splitlines()), 3)

    def test_failed_table_is_never_graded(self):
        res, _ = self.run_job(q=fake_q(fail_dr4=True))
        self.assertEqual(res["status"], "INCOMPLETE_QUERY_FAILED")
        self.assertIn("gaiadr4.nss_two_body_orbit", res["query_failed"])
        self.assertNotIn("forecasts", res)

    def test_too_early(self):
        d = tempfile.mkdtemp()
        job.main(["--out-dir", d], q=fake_q(), get_schema=schema, now=lambda: 0)
        self.assertEqual(json.load(open(os.path.join(d, "results.json")))["status"], "TOO_EARLY")

    def test_waits_if_started_shortly_before_release(self):
        d = tempfile.mkdtemp()
        slept = []
        job.main(["--out-dir", d], q=fake_q(), get_schema=schema, now=lambda: job.NOT_BEFORE_UNIX - 3600,
                 sleep=slept.append)
        res = json.load(open(os.path.join(d, "results.json")))
        self.assertEqual(slept, [3600])
        self.assertEqual(res["waited_s"], 3600)
        self.assertEqual(res["status"], "GRADED")

    def test_prefilter_is_superset_of_rule(self):
        sql = job.prefilter_sql("t", ["source_id"], 7000.0)
        self.assertIn("period < 7000.0", sql)
        self.assertIn(">= 3*POWER(period/365.25, 2)", sql)


if __name__ == "__main__":
    unittest.main()
