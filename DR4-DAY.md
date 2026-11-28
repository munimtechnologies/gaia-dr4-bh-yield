# Release-day protocol (2026-12-02, archive opens 11:00 UTC)

Preferred: the compete job (`job.py`, standard library, 1 GB, network). If it has not run by 2026-12-02 18:00 UTC,
run the same steps by hand through TAP (sync GET, `FORMAT=csv`). Record every URL and the UTC time, and label the
results "by hand" (PREREGISTRATION.md section 8).

Endpoint: `https://gea.esac.esa.int/tap-server/tap/sync?REQUEST=doQuery&LANG=ADQL&FORMAT=csv&QUERY=...`
(fallback `https://gaia.aip.de/tap/sync?...` once it serves DR4).

1. **Tables.** `SELECT table_name, column_name FROM TAP_SCHEMA.columns WHERE column_name = 'a_thiele_innes'`.
   For each table found, list its columns: `SELECT column_name FROM TAP_SCHEMA.columns WHERE table_name = '<t>'`.
   If a required column (PREREGISTRATION.md section 3) is missing, write the name mapping as a dated amendment and
   commit it BEFORE step 3.
2. **C2 (dry run at this endpoint).** Run `calibration/README.md` query 1 on `gaiadr3.nss_two_body_orbit`. It must
   return the same 5 source_ids.
3. **Count.** The same query on each DR4 table with `period < 7000`, first as `SELECT COUNT(*)`, then the rows
   (`ORDER BY source_id`; page with `AND source_id > <last>` if the reply is cut). Add `eccentricity`, `period`,
   `parallax`, `parallax_error`, `significance`, `goodness_of_fit` and the four Thiele-Innes constants.
4. **C1.** Check whether Gaia BH1 4373465352415301632, BH2 5870569352746779008 and BH3 4318465066420528000 are
   among the rows. If an id is absent, cone-search the DR4 source table with a 1-arcsecond radius at the DR3
   position (`dr4bh.KNOWN_BH`).
5. **Grade.** Counts N_all, N_clean (e < 0.85 and f_M < 60) and N_sub (e >= 0.5 or f_M >= 10). Exact Garwood
   limits: upper95(N) = chi2_0.975(2N+2)/2 and lower95(N) = chi2_0.025(2N)/2. By hand, use the Wilson-Hilferty
   approximation chi2_p(k) ~ k(1 - 2/(9k) + z_p sqrt(2/(9k)))^3 with z = +-1.95996. Commit `results/dr4-v0.1.0/`
   (candidates CSV, counts, verdicts), together with a test `test_dr4_grades.py` that rebuilds the verdicts with
   `dr4bh.grade_all` from that CSV and asserts them. The publish lane's test_first then checks the by-hand
   arithmetic, and nothing is committed if it disagrees.
6. **Scoop check** (arXiv astro-ph listings of 2-3 December, ESA's DR4 documentation and performance papers): if
   ESA or anyone else publishes a count, cite it and say what ours adds.
