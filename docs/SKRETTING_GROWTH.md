# Growth model: Skretting 2012 table

The sole growth engine is the online table selected by the user on 5 October 2026.
Source: [Havbrukslare, NMBU](https://www.havbrukslare.no/foring-for-a-sikre-en-lonnsom-naering), table attributed to Skretting (2012).
The manufacturer original has not been obtained; a request for an updated table has been sent to Skretting (decision D9 pending). The archived image and its hash are in `docs/sources/`; transcription metadata is in `data/growth/skretting_2012_source.json`; the table is `data/growth/skretting_2012_sgr.csv`.

The CSV has 34 weight rows (30-5,250 g) and 20 temperatures (1-20 C). All 680 growth cells were checked visually against the public image. Source irregularities are preserved, including the unused last-row FCR value 0.12.

## Equations

Interpolate the daily percentage growth rate r linearly in weight, then in temperature. For seven daily steps at the weekly mean temperature T of the strategy's depth band:

`U[0] = W; U[d+1] = U[d] * (1 + r(U[d], T)/100)`; potential weekly gain `G0 = U[7] - W`.

The entries are read as ordinary daily percentage increments, not log-SGR rates; manufacturer confirmation would strengthen this. Outside the grid the nearest edge rate is held (`growth_table_boundary_policy = "clamp"`) and the week is flagged in the output (`growth_weight_outside_table`, `growth_temperature_outside_table`); `"error"` rejects such lookups. This is an assumption, not evidence of a flat response. The 5 kg harvest week can exceed the last 5.25 kg row. There is no temperature cap on growth.

Growth after treatment: the treated share q of the previous week loses the share `-delta/2.8` of this week's growth, where delta is the TGC change in the seven days after treatment and 2.8 the baseline TGC of Walde et al. (2023, Table 2):

`rho = 1 - q_prev * min(1, max(0, -delta_prev / 2.8))`

Fasting: treatment fasting d applies to the treated share q, operation fasting h (split, transfer, harvest) to all fish, with maximal overlap:

`R = (1-q) * max(0, 1-h/7) + q * max(0, 1-max(d,h)/7)`; actual gain `G0 * rho * R`.

Code: `src/aquaculture_model/table_growth.py`, `growth.py`; full specification in `docs/Naveide_mathematical_model.docx`, Section 3.

## Feed decision

**FCR = 1.25** for every strategy, a provisional shared assumption. Neither the table's FFbio nor its accumulated FFbio column is used. The published 0.12 is preserved without correction; its meaning is unresolved.

Feed equals FCR times biomass gain on the fish alive at the start of the week. It does not affect growth, survival or harvest timing. Verify the table's definitions, values and applicability before changing the feed model; do not apply the cumulative column as a weekly factor.
