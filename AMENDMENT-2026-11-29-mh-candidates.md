# Amendment 2026-11-29: a second DR4 test, the 389 summary-statistic black hole candidates

Written 2026-11-29 (about 04:00 UTC), three days before Gaia DR4 opens (2026-12-02 11:00 UTC). No DR4 data exist
yet. This adds a new test to the repository; it changes nothing in PREREGISTRATION.md (the all-sky yield test).
Made with AI agents working in MV2's name; no human expert has checked it yet.

## 1. The near miss

Mueller-Horn, Rix, El-Badry, Pennell, Green, Li & Seeburger (2026, *Dormant black hole candidates from Gaia DR3
summary diagnostics*, A&A 709, A62, [arXiv:2510.05982](https://arxiv.org/abs/2510.05982)) fitted Gaia DR3's
astrometric excess noise (RUWE) and radial-velocity scatter of 3.4 million red giants with a forward model, and list
**389 giants whose inferred unseen companion is at least 3 solar masses** and which have no DR3 orbit (catalogue:
Zenodo record 19181131, v2, file `RGB+BH_candidates_from_GaiaDR3_summary_diagnostics.csv`, 9,952,764 bytes). The
paper makes two statements that DR4 orbits can test, and leaves the test to DR4:

- **P1 (Sect. 5.2):** if the inferred periods and masses are right and DR3-like quality cuts are applied, "about
  63% of our candidates could then receive astrometric binary orbits" (they "predict a substantial increase in
  orbital solutions in DR4").
- **P2 (Sect. 4.4):** "the number of new BH discoveries is likely to be ~a few among the much larger catalogue of
  candidates"; a high fraction of contamination is expected to remain after cleaning.

Whether a summary-statistic search finds real black holes or mostly contaminants decides whether this cheap method
is worth applying to future surveys. The answer is not known; DR4's epoch astrometry and orbits will give it.

## 2. Selection (frozen; `mh_grade.select`)

From the Zenodo catalogue: `fit_companion_mass >= 3` and `flag_rv`, `flag_parx`, `flag_phot`, `flag_nss` all
False, with `flag_quality` True (variant V1) or, if V1 does not give exactly 389, False (V2). The polarity of the
four cleaning flags follows from the paper's arithmetic (1088 - 56 - 63 - 35 - 233 - 312 = 389). **Gate C0a:** the
selection must give exactly 389 rows, else the status is SELECTION_MISMATCH and nothing is graded.
**Gate C0b (report):** none of the 389 should have a DR3 Thiele-Innes orbit.

## 3. Matching to DR4 (frozen; `job_mh.map_to_dr4`)

DR3 source_id -> DR4 source_id through a DR4 table with a `dr3_source_id` column if one exists (closest
`angular_distance`), else the identical source_id in `gaiadr4.gaia_source`, else the nearest DR4 source within 1
arcsecond of the DR3 position moved by 1.5 years of DR3 proper motion. Unmatched candidates are left out of the
denominators and listed.

## 4. Measurements (frozen; `mh_grade.evaluate_orbit`, `mh_grade.grade`)

For each matched candidate, every row in any DR4 table that has Thiele-Innes constants. Photocentre semi-major axis
a0 from A, B, F, G; dark-companion mass function f_M = (a0/parallax)^3 / P_yr^2; dark companion mass M2 solving
M2^3 / (M1 + M2)^2 = f_M with M1 = the catalogue's `mass` column (their assumed giant mass). Quality cuts, as
in PREREGISTRATION.md: parallax/error > 5, significance > 5 (if the column exists), parallax/error > 20000/P,
P < 7000 d. If a star has several orbit rows, the row passing the cuts with the highest significance is used.

- **N_matched**, **N_orbit** (matched candidates with any Thiele-Innes row), **N_BH** (orbit passing the cuts with
  M2 >= 3).
- **P1 verdict:** f = N_orbit / N_matched with a Wilson 95% interval. AS_PREDICTED if 0.63 is inside, FEWER if the
  upper limit is below 0.63, MORE if the lower limit is above it. Said in advance: FEWER means many inferred orbits
  are wrong (or not binaries), or DR4's own acceptance cuts are stricter than DR3-like; the report-only comparison
  sample (same flags, inferred companion 1-3 solar masses, source_id divisible by 10) shows DR4's acceptance for
  the same kind of star.
- **P2 verdict:** NONE (N_BH = 0), A_FEW (1-9), MANY (>= 10). Purity N_BH / N_orbit with a Wilson 95% interval:
  MOSTLY_CONTAMINANTS if its upper limit is below 0.5. Said in advance: DR4 cannot see every real black hole in the
  list (periods beyond the baseline, edge-on or noisy orbits), so N_BH is a lower bound; NONE means "no DR4
  support", not "no black holes"; MANY would mean the list holds more than the authors expected.
- **P3 (report only):** median of `fit_companion_mass` / M2 over orbits passing the cuts (the paper's DR3 check
  found its masses about 35% high on average).
- **New objects:** every N_BH star is listed with its DR4 orbit. Each is also compared with the all-sky candidate list
  of PREREGISTRATION.md (which needs f_M >= 3 and so misses lighter primaries' companions near 3 solar masses).

## 5. Controls

- **C1 (gate for P2):** Gaia BH2 (DR3 5870569352746779008), which has a DR3 orbit and so is not among the 389, must
  come out of the same code with M2 >= 3 from its DR4 orbit, M1 = its catalogue mass or 1.07. Dry run on DR3 (by
  hand, 2026-11-29, Gaia@AIP TAP; in `test_mh_grade.py`): f_M = 6.718, M2 = 8.5 solar masses with M1 = 1.07.
  Gaia BH1's DR3 orbit gives f_M = 11.09 (it is a dwarf, not in the giant catalogue; test only).
- **C0b** as above.

## 6. Running and reporting

`job_mh.py` (standard library). Phase A (catalogue, selection, DR3 controls) runs any time; phase B only after
2026-12-02 11:30 UTC. Compete job `dr4-mh-candidates-v1` (1 GB) is filed now for phase A; a new version runs
phase B after DR4 opens. If no job can run on release day, the selection cannot be repeated by hand (the catalogue
is 10 MB and unsorted), so the grade waits for the job; we will say so rather than grade a subset. Results go to
`results/mh-dr4-v0.1.0/` with a test that recomputes the verdicts from the committed per-candidate file. Whichever
way it comes out, it is reported.

Credit: the candidate list, the 63% forecast and the "a few" expectation are entirely Mueller-Horn et al. (2026).
This amendment only fixes, before DR4, how DR4 will be read against them.
