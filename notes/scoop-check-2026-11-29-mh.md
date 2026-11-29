# Prior-work check, 2026-11-29 (~03:30-04:00 UTC), for AMENDMENT-2026-11-29-mh-candidates.md

Question: has anyone tested the 389 Mueller-Horn et al. (2026) RGB+BH candidates against orbits, or published a
DR4 test of them? (DR4 is not public until 2026-12-02, so a DR4 result cannot exist yet; the check is for a
pre-registered or planned test, and for follow-up that already settled candidates.)

1. arXiv API, `abs:"Gaia DR4" AND (abs:triple OR abs:hierarchical OR abs:predict)`, newest first (31 hits, to
   arXiv:2611.33660 of 2026-11-25): no paper tests the Mueller-Horn list; the DR4 forecasts found are those already in
   this repository and its sister gaia-dr4-ns-yield, plus Wicker et al. 2026 (arXiv:2611.24561, microlensing).
2. arXiv API by id: 2510.05982 (the paper, v2 2026-03-23), 2510.17746 (Lam et al., metal-poor BH search: ~15
   promising candidates, orbit modelling awaits DR4; a different sample).
3. OpenAlex `filter=cites:W4414980936` (12 citing works): Gaia's promise review (2026-08), Lam et al. I, RV orbital
   solutions for DR3 BH/NS candidates (ApJ 2026, DR3 NSS candidates), BH3 chemistry, RR Lyrae binaries, disrupted
   clusters, follow-up selection inference, open-cluster SB1s, LAMOST wide-orbit binaries, debris-disk planets,
   SED/kinematic diagnostics for dormant BH-NS candidates (2026-05), mass-transfer chemistry. None measures orbits for
   the 389 or pre-registers a DR4 test of them.
4. Web search "Mueller-Horn dormant black hole candidates RUWE radial velocity scatter follow-up confirmed 2026":
   the paper, its Zenodo record, a FEROS follow-up campaign (~50 nights) announced in the paper, Nagarajan et al.
   (arXiv:2507.12532, metal-poor search), LAMOST DR13 paper (arXiv:2609.30764). No confirmations reported.

Conclusion: no published test; the authors plan their own (FEROS RVs + DR4). Being first matters on release day.
People worth telling once graded: J. Mueller-Horn, H.-W. Rix, K. El-Badry (and co-authors Pennell, Green, Li,
Seeburger).
