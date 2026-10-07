> Current growth: Skretting 2012 table; see [specification](../SKRETTING_GROWTH.md). Numerical results and dated run accounts below describe earlier runs and are superseded by [current cycle 5](../../outputs/comparisons/naveide/cycle_5/REPORT.md). Technology and harvest assumptions otherwise remain unchanged.

# Submerged scenario assumptions: first Naveide comparison

This is a conditional biological comparison, not a validated technology forecast
or a feasible harvest plan. No costs or parameter sensitivity analysis are added.

| Setting | First scenario | Basis/status |
|---|---|---|
| Conventional fish exposure | Uniform 1-15 m | Provisional modelling assumption |
| Submerged fish exposure | Uniform 15-30 m throughout cycle | Provisional modelling assumption, not verified geometry |
| Site minimum water depth | 60 m | Interview/technology requirement; Naveide feasibility unverified |
| Air access | Functioning underwater air access throughout | Required biological assumption |
| Oxygen | Adequate, no explicit penalty | Unverified; major conditional limitation |
| Treatment frequency | Drop eligible episodes 1,3,5,...; retain 2,4,6,... | Interview assumption, not literature-estimated universal effect |
| Growth table, FCR, baseline mortality | Shared unchanged ModelConfig | No intrinsic submergence bonus or penalty |
| Stocking and capacity | Existing Naveide assumptions in both strategies | Equal-capacity comparison, not an engineered cage design |

## Evidence and limits

[Warren-Myers et al. (2022)](https://doi.org/10.1016/j.aquaculture.2021.737570)
compared full-cycle surface cages with cages submerged to 15 m with air domes.
Lice infestation fell, but deeper environmental conditions coincided with poorer
production/welfare. This supports explicit depth exposure, not an automatic growth
benefit or a fixed conversion from lice reduction to fewer treatments.

[Warren-Myers et al. (2024)](https://doi.org/10.1016/j.aquaculture.2024.740751)
found similar performance with similar environments and functioning air access;
the submerged ceiling was 1 m. It supports air-access feasibility but does not
establish equal performance at 15-30 m. No independent deep-pressure or oxygen
penalty is calibrated in this first scenario.

[PreventLice project documentation](https://www.fhf.no/prosjekter/prosjektbasen/901685/)
describes model-derived environmental data and a NorFjords160 database. Exact
export provenance should still be confirmed. Values are not measured fish exposure.

## Temperature and cycles

Use the same PreventLice source for both strategies so source differences do not
masquerade as technology effects. Depth means are uniform over integer depths,
then averaged across all seven days of each original reporting week. The shared
engine applies the shared Skretting 2012 table to the weekly mean. Fish depth preference,
oxygen avoidance and within-week temperature dynamics are not modelled.

Require complete finite data at every selected day/depth; no filling or
extrapolation. Cycles 4 and 5 are fully covered. Cycles 2 and 3 are excluded from
all matched comparisons due to unavailable earlier profiles. The original historical
validation remains a separate workflow, not an additional strategy scenario.

## Current treatment rule: site-specific lice exposure (approved 2026-10-06)

The alternate-episode rule below is superseded. Submerged now keeps a share s = R^0.5 of eligible lice episodes, spread evenly (kept total = round(eligible x s)). R is the pressure-weighted copepodid density at 15-30 m relative to 1-15 m over the observed active weeks of the cycle (extension weeks past fallowing excluded), from PreventLice `meanCopDensity` (national lice model on NorKyst-800, Myksvoll et al. 2018; data to 19 m, extended with each week's log-linear fit over 5-19 m). For the analysed cycles s = 0.15-0.27 (73-85% of eligible lice treatments removed), consistent with full-scale submerged farming and published field reductions. Equations, justification and references: Section 2 of the [Word specification](../Naveide_mathematical_model.docx). Code: `src/production_strategies/submerged.py`; parameter `lice_exposure_power` in `config/scenarios/naveide.json`.

## Treatment schedules (earlier alternate-episode rule, kept for regression tests)

Group all same-week records into one episode because actual operation identifiers
are unavailable. This can group distinct real operations and is an explicit data
resolution assumption. Known mechanical, thermal and bath records in this lice
reporting export are assumed to be delousing when no conflicting indication is
present. The source has no independently verified indication field. Unknown
methods, freshwater of unspecified indication and possible AGD/disease indications
are kept unchanged. Configuration must explicitly enable this indication assumption.

The selected submerged strategy drops eligible episodes 1,3,5,... and retains
2,4,6,...; numbering restarts each cycle. With odd episode counts this removes
more than 50% (five of nine in cycle 4). Cycle 5 removes ten of twenty episodes.
This fixed schedule is an interview-informed scenario, not a prediction of future
lice treatment need. The other comparison scenarios have been removed.

Removed episodes have all intervention fields cleared before invoking the engine,
so fasting, next-week TGC penalties and treatment deaths disappear together.
Retained episodes retain full method-specific effects and historical coverage.
No separate mortality discount is applied. Effects of existing prior-week retained
treatments persist correctly. Every retained/removed episode is exported for audit.

## Interpretation and outputs

The two scenarios compare shared-source conventional exposure against deeper
exposure combined with the selected treatment schedule. Fallow endpoints remain fixed, and diagnostic runs continue after harvest
or capacity thresholds. Earlier MAB exceedance can accompany better growth/survival;
biomass after that date is not harvestable output under current limits. Temperature
changes do not alter baseline mortality in this engine. No lice trajectory,
regulatory compliance, physical installation feasibility, oxygen safety or optimal
harvest timing is inferred.

Run `python run_strategy_comparison.py`. Outputs overwrite fixed names under
`outputs/diagnostics/strategies/naveide/`; the manifest records run status, UTC times, biological
and strategy settings and hashes of code/input files. A failed run is marked failed,
and any remaining previous figures must not be treated as results of that run.
Existing historical outputs are untouched. No costs package is introduced yet.


## Shared operational harvest policy

The operational comparison uses the same cage-by-cage policy for all technologies:
one cage per week, three harvest-fasting days, and a 4.5-5.5 kg mean-weight window.
See Appendix E of the Word specification and docs/assumptions/harvesting.md.
The full-cycle semi-closed addition is described in semi_closed.md (Appendix F).
Adequate oxygen, air access and site-feasibility qualifications still apply.
No fitted temperature reconstruction is introduced.
