# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Munim, Inc. (MV2, mv2@munimtech.com)
"""Offline tests for tapclient.py with a fake HTTP layer (no network). Made with AI agents working in MV2's name."""
import json
import unittest
import urllib.parse

import tapclient


class FakeResp:
    def __init__(self, url, body):
        self.url, self.body = url, body

    def geturl(self):
        return self.url

    def read(self):
        return self.body.encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeServer:
    """Routes requests by URL suffix. sync_mode: 'ok', 'fail', 'many'. async_style: 'redirect' or 'xml'."""

    def __init__(self, sync_mode="ok", async_style="redirect", phases=("EXECUTING", "COMPLETED"), rows=3,
                 reject_async_csv=False):
        self.sync_mode, self.async_style = sync_mode, async_style
        self.phases, self.i, self.rows = list(phases), 0, rows
        self.reject_async_csv, self.fmt = reject_async_csv, "csv"
        self.calls = []

    def json(self, n):
        return json.dumps({"metadata": [{"name": "source_id"}, {"name": "period"}, {"name": "ecc"}],
                           "data": [[k, k + 0.5, None] for k in range(n)]})

    def csv(self, n):
        return "source_id,period\n" + "".join("%d,%d.5\n" % (k, k) for k in range(n))

    def __call__(self, req, timeout=None):
        url = req.full_url
        data = urllib.parse.parse_qs(req.data.decode()) if req.data else {}
        self.calls.append((url, data))
        if url.endswith("/sync"):
            if self.sync_mode == "fail":
                raise TimeoutError("timed out")
            if self.sync_mode == "many":
                return FakeResp(url, self.csv(2000))
            return FakeResp(url, self.csv(self.rows))
        if url.endswith("/async"):
            assert data["PHASE"] == ["RUN"]
            self.fmt = data["FORMAT"][0]
            if self.reject_async_csv and self.fmt == "csv":
                raise RuntimeError("HTTP Error 400: output format csv not allowed for asynchronous jobs")
            if self.async_style == "redirect":
                return FakeResp(url + "/J42", "<uws:job/>")
            return FakeResp(url, "<uws:job><uws:jobId>J43</uws:jobId><uws:phase>PENDING</uws:phase></uws:job>")
        if url.endswith("/phase"):
            if data:
                return FakeResp(url, "")
            p = self.phases[min(self.i, len(self.phases) - 1)]
            self.i += 1
            return FakeResp(url, p)
        if url.endswith("/error"):
            return FakeResp(url, "query too heavy")
        if url.endswith("/results/result"):
            n = 2500 if self.sync_mode == "many" else self.rows
            return FakeResp(url, self.json(n) if self.fmt == "json" else self.csv(n))
        raise AssertionError("unexpected URL " + url)


def nosleep(_):
    return None


class TestTapClient(unittest.TestCase):
    def test_sync_ok(self):
        s = FakeServer()
        rows = tapclient.query("https://tap.example/tap", "SELECT 1", opener=s, sleep=nosleep)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[2]["period"], "2.5")
        self.assertEqual(len(s.calls), 1)

    def test_sync_fails_then_async_redirect(self):
        s = FakeServer(sync_mode="fail")
        rows = tapclient.query("https://tap.example/tap", "SELECT 1", opener=s, sleep=nosleep)
        self.assertEqual(len(rows), 3)
        urls = [c[0] for c in s.calls]
        self.assertIn("https://tap.example/tap/async/J42/results/result", urls)

    def test_async_xml_jobid_and_pending(self):
        s = FakeServer(sync_mode="fail", async_style="xml", phases=("PENDING", "QUEUED", "COMPLETED"))
        rows = tapclient.query("https://tap.example/tap", "SELECT 1", opener=s, sleep=nosleep)
        self.assertEqual(len(rows), 3)
        posted_run = [c for c in s.calls if c[0].endswith("/async/J43/phase") and c[1]]
        self.assertEqual(len(posted_run), 1)

    def test_row_cap_guard_reruns_async(self):
        s = FakeServer(sync_mode="many")
        rows = tapclient.query("https://tap.example/tap", "SELECT 1", opener=s, sleep=nosleep)
        self.assertEqual(len(rows), 2500)

    def test_async_csv_rejected_falls_back_to_json(self):
        s = FakeServer(sync_mode="fail", reject_async_csv=True)
        rows = tapclient.query("https://tap.example/tap", "SELECT 1", opener=s, sleep=nosleep)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1], {"source_id": "1", "period": "1.5", "ecc": ""})
        self.assertTrue(any(e.get("mode") == "async-json" for e in tapclient.LOG))

    def test_uncapped_count_is_trusted(self):
        s = FakeServer(rows=2001)
        rows = tapclient.query("https://tap.example/tap", "SELECT 1", opener=s, sleep=nosleep)
        self.assertEqual(len(rows), 2001)
        self.assertEqual(len(s.calls), 1)

    def test_id_ranges_cover_everything(self):
        r = tapclient.id_ranges(64)
        self.assertEqual(len(r), 64)
        self.assertEqual(r[0][0], 0)
        self.assertEqual(r[-1][1], tapclient.SOURCE_ID_MAX + 1)
        for (a, b), (c, d) in zip(r[:-1], r[1:]):
            self.assertEqual(b, c)
            self.assertLess(a, b)
        # Gaia BH3 (DR3 4318465066420528000) falls in exactly one range
        self.assertEqual(sum(1 for a, b in r if a <= 4318465066420528000 < b), 1)
        self.assertLess(tapclient.SOURCE_ID_MAX, 2 ** 63)
        self.assertEqual(tapclient.SOURCE_ID_MAX, 12 * 4 ** 12 * 2 ** 35)

    def test_query_chunked_splits_failing_piece(self):
        seen = []

        def q(endpoints, adql):
            a, b = (int(x) for x in adql.split())
            seen.append((a, b))
            if b - a > tapclient.SOURCE_ID_MAX // 6:  # pieces bigger than this "time out"
                raise RuntimeError("aborted after 60 s")
            return endpoints[0], [{"lo": str(a)}]

        used, rows, pieces = tapclient.query_chunked(["E"], lambda a, b: "%d %d" % (a, b), n=4, q=q)
        self.assertEqual(used, ["E"])
        self.assertEqual(pieces, 16)  # each of the 4 quarters failed once and was split into 4
        self.assertEqual(len(rows), 16)
        self.assertEqual(int(rows[0]["lo"]), 0)

    def test_query_chunked_gives_up_after_depth(self):
        def q(endpoints, adql):
            raise RuntimeError("down")

        with self.assertRaises(RuntimeError):
            tapclient.query_chunked(["E"], lambda a, b: "%d %d" % (a, b), n=2, q=q, depth=1)

    def test_async_error_raises(self):
        s = FakeServer(sync_mode="fail", phases=("ERROR",))
        with self.assertRaises(RuntimeError) as cm:
            tapclient.query("https://tap.example/tap", "SELECT 1", opener=s, sleep=nosleep)
        self.assertIn("query too heavy", str(cm.exception))

    def test_async_timeout(self):
        s = FakeServer(sync_mode="fail", phases=("EXECUTING",))
        with self.assertRaises(TimeoutError):
            tapclient.query("https://tap.example/tap", "SELECT 1", opener=s, sleep=nosleep, max_wait=30)

    def test_query_any_falls_back(self):
        bad = FakeServer(sync_mode="fail", phases=("ERROR",))
        good = FakeServer()

        def opener(req, timeout=None):
            return (bad if "esa" in req.full_url else good)(req, timeout)

        ep, rows = tapclient.query_any(["https://esa.example/tap", "https://aip.example/tap"], "SELECT 1",
                                       opener=opener, sleep=nosleep)
        self.assertEqual(ep, "https://aip.example/tap")
        self.assertEqual(len(rows), 3)

    def test_error_page_detected(self):
        with self.assertRaises(RuntimeError):
            tapclient.parse_csv('<?xml version="1.0"?><VOTABLE><INFO name="QUERY_STATUS" value="ERROR"/>')

    def test_job_url_from(self):
        self.assertEqual(tapclient.job_url_from("https://a/tap/async/7/", "", "https://a/tap"), "https://a/tap/async/7")
        self.assertEqual(tapclient.job_url_from("https://a/tap/async", "<jobId>9</jobId>", "https://a/tap"),
                         "https://a/tap/async/9")


if __name__ == "__main__":
    unittest.main()
