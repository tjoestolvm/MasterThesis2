# Current growth model: Skretting 2012 table

The sole supported growth engine is the online table selected by the user.
Source: [Havbrukslare, NMBU](https://www.havbrukslare.no/foring-for-a-sikre-en-lonnsom-naering), table attributed to Skretting (2012).
The manufacturer original has not been independently obtained. The archived image and its hash are in `docs/sources/`; transcription metadata is in `data/growth/skretting_2012_source.json`.

The CSV contains 34 weight rows (30-5250 g) and 20 temperatures (1-20 C).
All 680 growth cells were visually checked against the public image. Source irregularities are preserved, including the unused last-row FCR value 0.12.

## Equations and assumptions

Bilinearly interpolate the daily percentage growth rate r between adjacent weights and temperatures.
For seven daily substeps at the weekly mean temperature:

`U[0] = W; U[d+1] = U[d] * (1 + r(U[d], T)/100)`.

Potential weekly gain is `G0 = U[7] - W`. This interprets the entries as ordinary daily percentage increments, rather than log-SGR exponential rates; manufacturer confirmation would strengthen this assumption.

The configured boundary rule holds the nearest supported rate outside the grid and records temperature/weight audit flags. This is an extrapolation assumption, not evidence. The whole-cohort target is 5 kg, but weekly potential-growth lookups or harvest overshoot can exceed the final 5.25 kg table row. `--table-boundaries error` rejects unsupported lookups, including unharvested planning trajectories. Temperature is not capped at 14 C for growth.

Treatment recovery (user decision 2026-10-21): in the week after a treatment the treated share q_previous grows at the Skretting daily rate multiplied by a fixed factor k = max(0, 2.8 + delta) / 2.8, compounded over the seven days:

`U_k[d+1] = U_k[d] * (1 + k * r(U_k[d], T)/100)`, `G_post = U_k[7] - W`, and the week's gain before fasting is `(1-q_previous) * G0 + q_previous * G_post`.

Since 2026-10-22 delta and the reference TGC 2.8 are from Walde et al. (2023, Table 2), the absolute TGC change in the seven days after treatment: k is 0.659 (thermal, delta -0.956), 0.670 (mechanical, -0.923), 0.684 (freshwater, -0.884), 0.798 (hydrogen peroxide bath, -0.567) and 0.868 (medicinal bath and bath with unknown product, -0.369), applied directly to the table rate. Treatment fasting is 5 days (Walde et al. 2023). From 2026-10-21 to 2026-10-22 the model used Walde et al. (2022), -0.415/-0.395/-0.365 against 2.5 (k 0.834/0.842/0.854); those are regression contrasts to the medicinal bath, not absolute effects. Until 2026-10-20 the same ratio was taken from the TGC formula at the fish's weight and min(T, 14) (0.828-0.853); the switch changes LCOP by less than 0.01 kr/kg and no harvest week. The TGC formula and the 14 C cap are no longer used for growth. This mapping is an assumption, not a newly established Skretting treatment coefficient.

Actual gain is `G0*rho*fasting_retention`. Fasting, mortality, FCR=1.25, stocking, transfer and harvest rules are unchanged. Growth changes can nevertheless change harvest dates, exposure duration, mortality totals and feasibility.

## Feed decision

Retain **FCR = 1.25** for every strategy as a provisional shared modelling assumption. The growth table remains active; neither FFbio nor accumulated FFbio is used to calculate feed. The published 0.12 is preserved without correction; its meaning is unresolved, not a confirmed printing error.

Feed equals configured FCR times biomass growth before mortality. This coefficient does not control growth, survival or harvest decisions. Verify the table's definitions, values and applicability before changing the feed model or drawing profitability conclusions. Calculate cumulative feed conversion from the model's own production accounts if introduced later; do not apply the source's cumulative column as a weekly factor.

## Reproduce

`python run_harvest_comparison.py --cycle 5`

Current report: `outputs/comparisons/naveide/cycle_5/REPORT.md`.
Current editable Word equations: `docs/Naveide_mathematical_model.docx`, rebuilt with `python docs/build_supervisor_model.py`.
Earlier TGC and 2018-table result sets are superseded. Historical fallowing agreement remains a plausibility check, not independent biological validation.
