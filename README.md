# gaia-dr4-bh-yield

How many dormant black holes will Gaia DR4 find, and which published forecast was right? This is a pre-registered,
release-day test frozen on 2026-11-28, four days before Gaia DR4 (2026-12-02).

Published DR4 forecasts span about 1 to 210 black holes in astrometric orbits around ordinary stars. The number
depends on how such systems form: isolated binaries make few, while exchanges in star clusters make more, with wider,
more eccentric orbits and heavier black holes. This repository fixes, before the data exist, one selection rule
calibrated on Gaia DR3, and grades every forecast against it on release day.

- **Rules:** [PREREGISTRATION.md](PREREGISTRATION.md). **Forecasts:** [forecasts.csv](forecasts.csv) (Nagarajan et
  al. 2025, arXiv:2502.03527; Marin Pina et al. 2026, arXiv:2610.18601; Di Carlo et al. 2023, arXiv:2306.13121).
- **DR3 calibration** ([calibration/](calibration/)): the same rule run on DR3 returns 5 candidates. Two are the real
  black holes Gaia BH1 and BH2; two were shown spurious by radial velocities (Simon et al. 2026, arXiv:2603.20371).
  The DR4 grading uses that purity, 2 of 5.
- **Code (standard library only):** `dr4bh.py` (frozen rules), `job.py` (release-day job on the Gaia archive TAP),
  `test_dr4bh.py` (`python -m unittest -v test_dr4bh`, no network). By-hand fallback: [DR4-DAY.md](DR4-DAY.md).
- **Prior work checked:** [notes/scoop-check-2026-11-28.md](notes/scoop-check-2026-11-28.md).

## Second test (added 2026-11-29): the 389 summary-statistic candidates

[AMENDMENT-2026-11-29-mh-candidates.md](AMENDMENT-2026-11-29-mh-candidates.md) adds a second test, frozen before DR4:
do DR4 orbits confirm the 389 red giants that Mueller-Horn et al. (2026, A&A 709, A62, arXiv:2510.05982) found,
from Gaia DR3 RUWE and radial-velocity scatter alone, to have unseen companions of at least 3 solar masses? It
grades their forecast that about 63% should receive DR4 orbits and their expectation of "~a few" real black holes,
with Gaia BH2 as the positive control. Code: `mh_grade.py`, `job_mh.py`, `test_mh_grade.py`
(`python -m unittest -v test_mh_grade`, no network). Prior work: [notes/scoop-check-2026-11-29-mh.md](notes/scoop-check-2026-11-29-mh.md).

Status: both tests frozen, waiting for DR4. No results yet.

By MV2, Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name; no human expert has checked it
yet. Data: ESA/Gaia/DPAC (Gaia@AIP mirror for DR3); candidate catalogue by Mueller-Horn et al. (Zenodo record
19181131; downloaded by the job, not redistributed here).

Licence: Apache-2.0 (code); text and data CC BY 4.0.
