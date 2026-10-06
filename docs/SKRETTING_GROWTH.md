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

Treatment recovery multiplies G0 by the previous TGC formulation's relative retained gain at the same starting weight and temperature:

`rho = (1-q_previous) + q_previous * g(W, max(0,2.5+delta), min(T,14)) / g(W,2.5,min(T,14))`

where `g(W,gamma,theta) = (W^(1/3)+7*gamma*theta/1000)^3-W`.
Use rho=1 with no negative recovery effect or non-positive reference gain. TGC is retained solely for this conversion; it is not a growth alternative. The reference coefficients and published delta-TGC values are unchanged. This mapping is an assumption, not a newly established Skretting treatment coefficient.

Actual gain is `G0*rho*fasting_retention`. Fasting, mortality, FCR=1.25, stocking, transfer and harvest rules are unchanged. Growth changes can nevertheless change harvest dates, exposure duration, mortality totals and feasibility.

## Feed decision

Retain **FCR = 1.25** for every strategy as a provisional shared modelling assumption. The growth table remains active; neither FFbio nor accumulated FFbio is used to calculate feed. The published 0.12 is preserved without correction; its meaning is unresolved, not a confirmed printing error.

Feed equals configured FCR times biomass growth before mortality. This coefficient does not control growth, survival or harvest decisions. Verify the table's definitions, values and applicability before changing the feed model or drawing profitability conclusions. Calculate cumulative feed conversion from the model's own production accounts if introduced later; do not apply the source's cumulative column as a weekly factor.

## Reproduce

`python run_harvest_comparison.py --cycle 5`

Current report: `outputs/comparisons/naveide/cycle_5/REPORT.md`.
Current editable Word equations: `docs/Naveide_mathematical_model.docx`, rebuilt with `python docs/build_supervisor_model.py`.
Earlier TGC and 2018-table result sets are superseded. Historical fallowing agreement remains a plausibility check, not independent biological validation.
