# 2026-11-29: release-day robustness of job.py (v0.2), written before Gaia DR4

Written about 08:00 UTC on 29 November 2026, three days before Gaia DR4 opens (2 December, 11:00 UTC). No DR4 data
exist yet. **No rule changes.** PREREGISTRATION.md, `dr4bh.py`, `forecasts.csv` and the ADQL of the selection are
unchanged; `test_dr4bh.py` still passes unchanged.

## Why

A review of `job.py` v0.1 against what ESA has said about DR4 found three ways the release-day run could fail for
reasons that have nothing to do with the science:

1. **Load and timeouts.** The DR4 prefilter scans the whole two-body orbit table (ESA's DR4 content page lists
   5,901,111 rows for `nss_two_body_orbit`, against 443,205 in DR3) with a synchronous query, on the busiest day
   the archive will have. In v0.1 an exception in that query stopped the job with no output.
2. **Row caps and the one-minute limit.** Since ESA's archive upgrade of October 2026, an anonymous synchronous
   query that runs longer than about 30 s returns at most 2,000 rows (cut without an error), and anonymous
   asynchronous jobs are aborted after about a minute (as documented for the Weizmann Gaia DR4 workshop,
   github.com/naamach/gaia-dr4-workshop). A full scan of the DR4 orbit table may not fit in that minute.
3. **Identifiers.** ESA warns not to assume that a DR3 source keeps its `source_id` in DR4 and publishes a
   `dr3_neighbourhood` table for the cross-match. v0.1 matched the controls by DR3 id and by a 1-arcsecond cone
   (both still in the rule); v0.2 adds the neighbourhood table as a third way to find the same star.

DR4 also adds `nss_two_body_orbit_supp` (bright-source solutions, same data model). The rule already covers it:
section 2 of the pre-registration uses every table with Thiele-Innes constants, and the job finds them from
TAP_SCHEMA and removes duplicate source_ids.

## What changed

- `tapclient.py` (new): every query is tried synchronously; if that fails, or returns exactly a known cap
  (1,000, 2,000, 5,000, ... rows), the same ADQL is re-run as an asynchronous (UWS) job; if an endpoint fails
  completely, the next one (Gaia@AIP) is tried. Full-table scans run in 64 `source_id` ranges (every Gaia
  source_id is below 12 x 4^12 x 2^35, so each range is a patch of sky and an indexed, short query); a range that
  fails everywhere is split into 4, up to twice, before the table is declared failed. The selection is unchanged:
  the pieces only add `AND source_id >= lo AND source_id < hi`. Tested offline with a fake server
  (`test_tapclient.py`).
- `job.py` v0.2: uses tapclient; a failed table is recorded and the run is reported as
  `INCOMPLETE_QUERY_FAILED` (never graded on a partial count); per-table row counts are written; C1 also uses a
  DR3->DR4 neighbourhood table when DR4 has one; if started up to 8 hours before 11:30 UTC on 2 December it
  sleeps until then instead of exiting. Tested offline (`test_job.py`).
- `dr4day/job.template-v2.json`: the release-day compete job (clones this repository, runs all three test files,
  then `job.py`).

By MV2, Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name; no human expert has checked it.
