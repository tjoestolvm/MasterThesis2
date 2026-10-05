# Treatment-associated mortality (implemented 2026-10-01)

The default mode is `method_specific`. This is an approved change from zero
treatment mortality; baseline mortality, TGC, temperature cap, starting weight,
fasting, growth penalties, FCR and capacity limits are unchanged.

| Method | Excess daily rate | Seven-day conditional loss |
|---|---:|---:|
| Thermal | 0.000766 | 0.5348% |
| Mechanical | 0.000646 | 0.4512% |
| Hydrogen peroxide | 0.000727 | 0.5076% |
| Freshwater | 0.0000905 | 0.06333% |
| Identified medicinal bath | 0.0000105 | 0.007350% |

Source: [Walde et al. (2023), Table 2](https://doi.org/10.1016/j.prevetmed.2023.106062).
The paper used distributions; its listed rates are adopted here as provisional
fixed scenario coefficients, not asserted to be observed means or medians.
[Walde et al. (2021)](https://doi.org/10.1111/jfd.13348) describes the underlying
mortality study. These observational associations and historical records do not
establish precise causal effects for a particular modern site.

## Equations and timing

For event e: `p_e = 1 - exp(-7 * daily_excess_rate[method_e])`.
For a week: `p_site = max(coverage_e * p_e)`, default zero with no mapped events.
`N_after_base = N_start * (1 - p_base)`.
`N_end = N_after_base * (1 - p_site)`.

`baseline_deaths = N_start * p_base`;
`treatment_deaths = N_after_base * p_site`.
The two death counts plus survivors equal starting fish. Continuous expected
fish counts are retained. No recalibration forces total mortality back to 10%:
10% over 78 weeks is explicitly the background-only assumption.

Apply the seven-day loss once at the end of the reported treatment week.
This approximates unknown within-week treatment timing; it does not add a second
mortality penalty next week. Growth is calculated first and deaths are assumed
non-selective by size. Feed retains `FCR * N_start * individual_gain / 1000`.
Thus continuous mean weight and threshold dates are unchanged, while subsequent
feed and biomass reflect fewer fish. The default stopping simulation can run
longer if treatment deaths delay a capacity violation.

## Mapping and unresolved data

Thermal, mechanical and freshwater use reported methods. Bath mortality uses
`intervention_products`, independently of the unchanged bath growth penalty.
A single bath with no simultaneous feed treatment is mapped when all products
identify peroxide or all identify supported medicinal substances. Multiple
medicinal substances can share the medicinal coefficient. Product lists are not
assumed position-aligned with method lists.

Multiple baths, mixed peroxide/medicinal products, missing/unknown products,
feed treatments and unknown methods remain unresolved. Their mortality term is
omitted, with explicit counts/reasons in the weekly output; this is not evidence
that they are harmless. Zero/unknown coverage is also counted separately.
Coverage still assumes equal fish allocation across cages and 50% for unspecified
parts of a site. Multiple same-week events are flagged. The paired max rule avoids
inventing disjoint exposure but may underestimate repeated handling; it is not
a universal conservative bound. No additional uncertainty scenarios are run.

## Constraints, outputs and compatibility

End-state fish/cage, density and MAB checks retain their limits and stopping
semantics. `biomass_before_mortality_kg` uses starting fish and ending weight;
`pre_mortality_mab_ok` and `pre_mortality_density_ok` expose potential exceedances
before assumed end-week deaths. These are diagnostics, not observed intraweek
peaks or a guarantee of continuous compliance. No partial harvest is introduced.

Validation adds cumulative background/treatment deaths, unresolved event counts,
overlap week counts and pre-mortality violation counts. Fallowing alone cannot
validate mortality. The existing growth-only comparison exports no actual site
biomass claims and does not become a mortality validation exercise.

All coefficients and the seven-day duration are in `config.py`. Rates must be
finite and nonnegative, coverage must be within [0,1], and mortality modes cannot
be combined. `treatment_mortality_mode="legacy"` and scalar rate zero reproduce
the saved pre-extension replay; its numerical regression remains in the tests.

The Word specification in `Naveide_mathematical_model_v0_2.docx` is updated in
place, labelled revision 0.3. Its 100 g stocking claim is corrected to the existing
150 g implementation, and validation/stopping descriptions now match the code.
Sensitivity analysis is deferred to the discussion after results.
