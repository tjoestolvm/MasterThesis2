# Treatments: coverage, effects and mortality

Reported treatments are exogenous inputs from the site's BarentsWatch records. Code: `src/aquaculture_model/treatments.py` (`METHODS`: reported text -> method; the effects are the ModelConfig fields named after the method), `mortality.py`, `config.py`; full specification in `docs/Naveide_mathematical_model.docx`, Section 4.

## Coverage

| Reported scope | Coverage |
|---|---|
| Whole site | 1 |
| Part of the site, k cages | min(1, k / C), C = the site's cage positions: NYTEK, else estimated from the site's MTB in the aquaculture register x the median positions per tonne MTB at NYTEK sites (2.56 per 1,000 t; IQR 1.9-3.2), rounded and at least the largest k the site has reported; as without a count if C is unknown |
| Part of the site, no cage count (all such records before 2024) | `partial_site_coverage` = 0.304, mean of k / C in the 2024-25 partial records |
| Scope missing | 0 (no 2019-25 record lacks a scope) |

Coverage is applied uniformly to the cohort's occupied units, as if the modelled cohort were representative of the site. The MTB estimate of positions is an assumption: at NYTEK sites its median error is about 25%, and MTB is today's register value applied to past cycles. The source per cycle is in `data/sites/cycles.csv` (`site_cages_source`).

## Method effects

Fasting days, TGC change (growth loss next week = -delta / 2.8) and excess daily mortality from [Walde et al. (2023), Table 2](https://doi.org/10.1016/j.prevetmed.2023.106062). The listed rates are fixed coefficients, not estimated site means. A rate is applied once over seven days at the end of the treatment week: `p_e = 1 - exp(-7 * rate)`.

| Method | Fasting (days) | Delta TGC | Excess daily mortality |
|---|---:|---:|---:|
| Thermal | 5 | -0.956 | 0.000766 |
| Mechanical | 5 | -0.923 | 0.000646 |
| Freshwater | 5 | -0.884 | 0.0000905 |
| Bath, hydrogen peroxide | 5 | -0.567 | 0.000727 |
| Bath, other medicinal substance | 5 | -0.369 | 0.0000105 |
| Bath, product not identified | 5 | -0.369 | none (flagged unresolved) |
| In-feed | 0 | 0 | 0 |
| Non-medicinal, method unknown | 5 | -0.931 | 0.000610 |

A bath takes the effects of its product only when the week has one bath, no in-feed treatment and products of one kind. "ikke-medikamentell" (before 2024) and "annen behandling" (any year) take the non-medicinal average: the known 2024-25 non-medicinal methods weighted by number of records (mechanical 43.9%, thermal 40.9%, freshwater 15.2%). A synthetic national average (coverage-weighted mix of all 2024-25 records, coverage 0.467) is used only in the break-even sweep. Both averages are built by `build_site_inputs.treatment_averages` into `data/sites/treatment_averages.json`; ModelConfig holds the same values and a test keeps them equal.

## Weekly aggregation and timing

Records in the same week may concern the same cages, so the week takes the maximum coverage, the longest fasting and the most negative delta TGC; treatment mortality is `max_e(q_e * p_e)`, pairing each record's own coverage and loss. This avoids double counting but may understate repeated handling.

Order within the week: growth, background deaths `N * b`, then treatment deaths on the survivors `(N - N*b) * p`. Deaths are not size-selective; feed uses start-of-week fish. The growth loss applies in the following week. `weekly_treatments` builds one row per week with the week's effect, the previous week's effect and both mortality probabilities. A strategy edits the records before the engine runs (`clear_treatments` removes whole weeks, `keep_records` keeps some records of a week); a removed record loses its fasting, growth loss, mortality and cost together.
