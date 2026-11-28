# DR3 dry run (calibration), 2026-11-28

Run by hand through the Gaia@AIP TAP mirror (`https://gaia.aip.de/tap/sync`, LANG=ADQL, FORMAT=csv) before any
Gaia DR4 data existed. ESA's own archive (gea.esac.esa.int) was closed for the DR4 changeover.

## Query 1: the selection

```sql
SELECT TOP 500 source_id, nss_solution_type, period, eccentricity, parallax, parallax_error, significance,
  SQRT(U + SQRT(U*U - V*V)) AS a0
FROM gaiadr3.nss_two_body_orbit
WHERE a_thiele_innes IS NOT NULL AND parallax/parallax_error > 5 AND significance > 5
  AND parallax/parallax_error > 20000/period AND period < 4000
  AND POWER(SQRT(U + SQRT(U*U - V*V))/parallax, 3) > 3*POWER(period/365.25, 2)
```

with `U = (a_thiele_innes*a_thiele_innes + b_thiele_innes*b_thiele_innes + f_thiele_innes*f_thiele_innes
+ g_thiele_innes*g_thiele_innes)/2` and `V = (a_thiele_innes*g_thiele_innes - b_thiele_innes*f_thiele_innes)`
written out in full. The query returned exactly **5 rows** (status OK).

## Query 2: Thiele-Innes constants and goodness of fit of the 5 rows

```sql
SELECT source_id, goodness_of_fit, a_thiele_innes, b_thiele_innes, f_thiele_innes, g_thiele_innes
FROM gaiadr3.nss_two_body_orbit
WHERE source_id IN (4373465352415301632, 5870569352746779008, 6281177228434199296,
                    3640889032890567040, 4467000291193143808)
```

## Query 3: DR3 positions of the positive controls (gaiadr3.gaia_source)

Gaia BH1 4373465352415301632 (262.171207, -0.581092), Gaia BH2 5870569352746779008 (207.569715, -59.239005),
Gaia BH3 4318465066420528000 (294.827863, 14.930980). BH3 has no DR3 orbit (it was found in DR4 pre-release data).

## What the dry run fixes for DR4

- **Completeness check:** both black holes that DR3 could see (BH1, BH2) pass the selection.
- **Purity:** 2 of the 5 are real black holes. Simon et al. 2026 (arXiv:2603.20371) showed with radial velocities
  that the orbits of 6281177228434199296 and 3640889032890567040 are wrong. 4467000291193143808 implies a companion
  of at least 112 Msun with e = 0.88, which no stellar black hole has. Purity of all candidates: **2/5 = 0.40**.
- **Clean subset** (e < 0.85 and f_M < 60 Msun): 3 candidates, 2 real: purity **2/3**.

These numbers are set by DR3 alone and are frozen in `dr4bh.py` before DR4. DR4's longer baseline (66 months
against 34) should make its orbits more reliable, so using the DR3 purity makes the lower end of the DR4 black hole
count conservative.
