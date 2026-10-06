# Shared whole-cohort harvesting

The primary comparison collects every surviving fish at the end of the first week whose predicted mean weight, after three harvest-fasting days, is at least 5 kg. The same rule applies to all technologies; in the staged strategy it applies after transfer to open cages.

At each week start:

1. Predict this week's end weight using the current temperature, treatment coverage and recovery state, with three additional fasting days for all occupied cages. Treatment and operation fasting overlap maximally.
2. If the predicted fish-weighted mean reaches 5,000 g, use that fasting trajectory. Otherwise use ordinary growth, with treatment fasting only, and reassess next week.
3. Apply growth, feed, background mortality and treatment mortality in the existing order.
4. Check pre-mortality peak MAB, cage density and fish-count constraints. A breach stops production with survivors remaining and no harvest.
5. If planned and feasible, collect all survivors at week end. Actual harvest weight includes weekly overshoot; do not reset weight or biomass to exactly 5 kg.

Operational runs may continue up to 52 weeks beyond the observed fallowing boundary (`--max-extension-weeks`, 0 disables) so that every strategy can reach harvest. Extension weeks must be consecutive source weeks fully covered by the environmental profile. They carry no intervention records, because the site was fallow or held another cohort. Their count is reported as `weeks_after_observed_fallowing`.

One operation clears all growout cages. Cage-level harvest records are allocations within that operation, not vessel trips. There is no 4.5 kg minimum, 5.5 kg ceiling, collection-slot restriction, transport limit or scheduling optimisation in this policy. Insufficient input data produces an incomplete run.

This is an idealised comparison policy, not a claim about practical logistics. Three fasting days remains an explicit assumption. MAB and density still constrain feasibility. Initial stocking and biological coefficients are unchanged. FCR remains a provisional shared 1.25.

Legacy policies remain executable for regression tests; their specification is archived in `docs/archive/harvesting_cage_by_cage.md`. Historical diagnostic replay still runs to observed fallowing without applying this harvest policy.

Current equations: [Word model](../Naveide_mathematical_model.docx). Current results: [cycle 5](../../outputs/comparisons/naveide/cycle_5/REPORT.md).
