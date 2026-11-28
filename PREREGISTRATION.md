# Pre-registration: how many dormant black holes will Gaia DR4 find, and which forecast was right?

**Frozen:** 2026-11-28 (about 22:00 UTC), before Gaia DR4 exists. ESA releases DR4 on 2026-12-02 at 12:00 CET
(11:00 UTC). The GitHub commit time of this file is the record. Nothing below may change after DR4 is public. Any
later change is a dated, labelled amendment, and results under the original rules are reported too.

By MV2, Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name; no human expert has checked it.

## 1. Question

Gaia DR3 revealed two dormant black holes in au-scale orbits around ordinary stars (Gaia BH1, BH2). Pre-release DR4
astrometry added a third (Gaia BH3, 33 Msun). How many DR4 will find tests how black holes form. Isolated binary
evolution makes few such systems. Formation by exchanges in star clusters makes more, with wider, more eccentric orbits
and heavier black holes. Four papers made dated, numerical DR4 forecasts that span almost three orders of magnitude
(`forecasts.csv`):

| id | forecast | source |
|---|---|---|
| N_LOOSE | 30 +2/-3 (simple S/N cuts; "probably lower limits") | Nagarajan et al. 2025, arXiv:2502.03527 |
| N_CAL | 10.6-69.6 (our calibration band for N_LOOSE, sec. 4.4) | derived here |
| N_IBE_CHAWLA | 1 +2/-1 (isolated binaries, Chawla et al. 2022 model) | Nagarajan et al. 2025 |
| N_IBE_DICARLO | 18 +4/-3 (isolated binaries, Di Carlo et al. 2024 population) | Nagarajan et al. 2025 |
| M_DYN | ~1-64 (high Z) and ~0.4-48 (low Z) dynamically formed | Marin Pina, Mapelli, Iorio & Sgalletta 2026, arXiv:2610.18601 |
| D_SUB | 61-210 with e >= 0.5 or M_BH >= 10 | Di Carlo, Agrawal, Rodriguez & Breivik 2023, arXiv:2306.13121 |

No paper we found has frozen a rule for counting DR4 black holes that is calibrated on DR3, and none has graded these
forecasts. The data do not exist yet.

## 2. Data

Gaia DR4 orbital solutions: every table in the `gaiadr4` schema of ESA's archive (TAP) that has Thiele-Innes
constants (`a_thiele_innes` ...). The job (`job.py`) finds them from TAP_SCHEMA, so a renamed table does not stop it.
Fallback endpoint: the Gaia@AIP mirror. The DR3 calibration uses `gaiadr3.nss_two_body_orbit`.

## 3. Selection (same rule for DR3 and DR4; `dr4bh.evaluate`)

An orbital solution is a **candidate** if all hold:

1. Thiele-Innes constants A, B, F, G, period P, parallax, parallax_error and significance are all present;
2. parallax / parallax_error > 5 and significance > 5 (Nagarajan et al.'s simple cuts, a0/sigma_a0 > 5);
3. parallax / parallax_error > 20000 d / P (Nagarajan et al. eq. 3, after Halbwachs et al. 2023);
4. P < 7000 d for DR4 (Nagarajan et al.'s DR4 limit), P < 4000 d for DR3;
5. the astrometric mass function f_M = (a0 / parallax)^3 / (P / 365.25 d)^2 >= 3 Msun, with
   a0 = sqrt(u + sqrt(u^2 - v^2)), u = (A^2+B^2+F^2+G^2)/2, v = AG - BF.

If the companion is dark, f_M = M2^3/(M1+M2)^2 < M2, so rule 5 needs a companion above 3 Msun for any primary mass.
A luminous companion shrinks the photocentre orbit and lowers f_M. **Clean** candidates also have e < 0.85 and
f_M < 60 Msun.

Column renames: if a DR4 table lacks one of the required names, the only allowed mapping is by name and archive
description. It is written down as a dated amendment before the selection query runs on that table.

## 4. Yield rules (`dr4bh.grade_count`)

4.1 **DR3 calibration, frozen now** (`calibration/`): the same selection on DR3 returns exactly 5 candidates. Two are
the confirmed Gaia BH1 and BH2; two were shown spurious by radial velocities (Simon et al. 2026, arXiv:2603.20371); one
implies a companion above 112 Msun with e = 0.88. Purity: p = 2/5 = 0.40 (all), 2/3 (clean).

4.2 With N candidates in DR4, the number of real black holes among them lies, at 95%, between
floor = p x lower95(N) and ceiling = upper95(N). These are exact (Garwood) Poisson limits. A forecast [L, U] is
**TOO_HIGH** if L > ceiling, **TOO_LOW** if U < floor, else **CONSISTENT**. The headline uses all candidates with
p = 0.40; the clean subset with p = 2/3 is reported beside it.

4.3 D_SUB: the ceiling uses all candidates (an upper bound for any subset). The floor uses N_sub, the candidates with
e >= 0.5 or f_M >= 10 (f_M >= 10 implies M_BH >= 10).

4.4 N_CAL: Nagarajan et al. scaled their model by 1/8 because it predicted 17 DR3 detections where 2 were found. The
Garwood 1-sigma interval for a Poisson mean given 2 counts is 0.708-4.638, so the forecast's calibration band is
30 x [0.708, 4.638] / 2 = 10.6-69.6. We grade this band as ours, not the authors'.

4.5 Channel forecasts (N_IBE_*, M_DYN) are for one formation channel. For them, TOO_LOW means "this channel alone
cannot give the observed number", not that the paper was wrong. Nagarajan et al. call their numbers "probably lower
limits", so TOO_LOW for N_LOOSE is reported with that statement.

## 5. Shape tests (Marin Pina et al. 2026), on clean candidates, only if there are at least 5

- **S1**: at least 90% should have e > 0.1. FEWER_ECCENTRIC_THAN_FORECAST if the Clopper-Pearson 95% upper bound
  of the observed fraction is below 0.9, else CONSISTENT.
- **S2**: periods should peak near 10^3 d. CONSISTENT if the median period is within 10^2.5-10^3.5 d, else OUTSIDE.
- Reported, not graded: the fraction with f_M >= 30 (they forecast ~20% with M_BH >= 30; f_M is a lower limit), and
  the period-eccentricity diagram against Nagarajan et al.'s statement that isolated-binary systems are detectable
  only at P >= 2000 d.

## 6. Controls (both must pass or the yield is UNGRADABLE)

- **C1**: at least 2 of Gaia BH1, BH2, BH3 are selected. They are matched by DR3 source_id or by a 1-arcsecond cone
  in the DR4 source table.
- **C2**: the DR3 dry run, repeated at the endpoint the job uses, returns the same 5 source_ids. This checks the
  formula and the endpoint.

## 7. Tests traced by hand (`test_dr4bh.py`, standard library)

The a0 formula reproduces the archive's ADQL a0 for all 5 DR3 rows. f_M by hand: 10.21, 11.09, 121.47, 6.72, 111.84
Msun. For BH1: a1 = 2.97752/2.09545 = 1.42094 au, P = 0.508599 yr, f_M = 2.86899/0.258673 = 11.09. Garwood limits:
n=0 (0, 3.689), 1 (0.0253, 5.572), 2 (0.242, 7.225), 5 (1.623, 11.668), 10 (4.795, 18.390). Grading DR3 as if it were
DR4 (N = 5, p = 0.4): ceiling 11.67, so N_LOOSE and D_SUB are TOO_HIGH and M_DYN is CONSISTENT. That is a dry run of
the code; it is not a result about DR4.

## 8. What we will publish, and when

Whatever comes out: counts, every candidate (period, e, f_M), each verdict, and failed controls. If the compute
queue has not run `job.py` by 2026-12-02 18:00 UTC, the same queries may be run by hand through TAP (`DR4-DAY.md`).
Verdicts are then checked by committing a test that asserts them with `dr4bh.py`. Results made that way are labelled
"by hand".

## 9. Limits (known now)

The DR3 purity may not transfer to DR4. Selection rule 5 misses black holes with heavy luminous companions
(f_M < 3). Each forecast models Gaia's selection in its own way, and ours copies only Nagarajan et al.'s simple cuts.
Hierarchical triples can mimic a dark companion. DR4's non-single-star processing (which solutions are published) is
not yet documented. A candidate count is not a list of confirmed black holes; confirmation needs spectroscopy.
