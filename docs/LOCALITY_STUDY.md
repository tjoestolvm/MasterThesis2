# Locality comparison protocol

This is a geographically distributed pilot, not a representative random sample
of Norwegian aquaculture. Names/IDs were checked in public records on 2026-09-30;
complete-cycle coverage, historical species and technology still need checking.
Select sites before inspecting their model timing errors. Do not replace sites
merely because predictions are poor. Record reasons for any replacement.

## Export request

Put semicolon-delimited CSV files directly in `data/`, retaining the Naveide
schema. Suggested name: `<locality_id>_timeseries.csv`. Any filename works.
Include all available years, fallowing rows, unknown states and missing values.
One full export per locality avoids ambiguous overlapping versions. A single
file containing several locality IDs is also supported. Keep raw exports intact.

Required columns: locality_id, week_label, temperature_celsius, is_fallow,
intervention_count, intervention_methods, intervention_notes. Preserve other
columns, particularly municipality, production area, operator and disease flags.
Disease flags are context for interpreting cycles; no disease model is added.

## First candidate set

| ID | Locality | Municipality | Role |
|---|---|---|---|
| 11611 | Naveide | Austevoll | Existing benchmark |
| 14136 | [Hestholmen O](https://www.fiskeridir.no/akvakultur/akvakultursoknader/sp-2026-002407) | Kvitsoy | Southern candidate; large-post-smolt case needs separation |
| 10338 | [Djupevik](https://www.fiskeridir.no/akvakultur/akvakultursoknader/sp-2026-002618) | Kvam | Additional western candidate |
| 13612 | [Rundreimstranda](https://www.fiskeridir.no/akvakultur/akvakultursoknader/sp-2026-002532) | Stad | Northern Vestland candidate |
| 12348 | [Kaholmen](https://www.fiskeridir.no/akvakultur/akvakultursoknader/sp-2026-002734) | Hitra | Central candidate |
| 32037 | [Grasholman](https://www.fiskeridir.no/akvakultur/akvakultursoknader/sp-2026-002640) | Luroy | Helgeland candidate |
| 13782 | [Helgeneshamn](https://www.fiskeridir.no/akvakultur/akvakultursoknader/sp-2025-002213) | Hadsel | Northern Nordland candidate |
| 11357 | [Skarvberget](https://www.fiskeridir.no/akvakultur/akvakultursoknader/sp-2025-002345) | Senja | Troms candidate |
| 10794 | [Mortensnes](https://www.salmar.no/ASC/ASC_report_Mortensnes.pdf) | Alta | Finnmark candidate |

Application pages establish identity/location; requested capacities and planned
production are not historical observations. Current approvals for multiple
salmonid species do not prove every historical cycle contained Atlantic salmon.
Confirm actual species and conventional marine grow-out before pooling cycles.

A [published Hestholmen study](https://pmc.ncbi.nlm.nih.gov/articles/PMC13248107/)
reports stocking large post-smolts in November 2024 (pen mean about 935 g).
Do not evaluate that cohort as if 150 g were observed. Retain it as a separately
identified stocking scenario or exclude it from the uniform-stocking comparison
with the reason documented. Do not alter the shared default in response to its
cycle duration.

Aim for at least two complete cycles per site, ideally three, as a pilot design
preference rather than a claim about statistical power. First audit data quality
and observed thermal range. Add geographically matched sites later if needed to
reserve whole localities for evaluation while retaining cold and warm regimes
in model development. Freeze that split before inspecting model comparison
results. Nearby sites/shared operators are not fully independent replicates.

## Run now and after adding files

```powershell
python run_localities.py
```

Outputs under `outputs/diagnostics/localities/`:

- `locality_inventory.csv`: IDs, metadata, coverage, cycle counts, replay status.
- `cycle_diagnostics.csv`: all active runs, censoring, observed temperature
  statistics, missing runs, treatment counts and approximate degree days.
- `simulation_results.csv` and `cycle_summary.csv`: replayed configured sites,
  keyed by both locality_id and cycle_id.
- `model_configs.json`: the actual configurations used.

The observed temperature summaries exclude filled values. Degree days use the
legacy-filled weekly temperature times seven, explicitly labelled approximate.
Bins at 4, 14 and 18 C describe exposure; they do not change model growth.
No data-quality exclusion cutoffs or geographic growth multipliers are invented.

Sites without declared setups are still audited. They are marked
`pending_site_setup` and do not inherit Naveide's cage geometry or MAB.
Declare cages, cage_volume_m3, initial_fish, site_mab_kg and provenance in
`config/locality_setups.json` before full replay. Values can be explicitly
labelled scenarios when actual stocking is unavailable. Cage count matters for
treatment coverage; fish count and volume matter for biomass/constraints.
This first runner accepts one setup per site, not historical changes within a
site. Only use it over periods for which that setup is a defensible assumption.
Biological parameters and initial individual weight remain shared.

NYTEK or driftsplan exports can be stored in separate subdirectories, preserving
source dates. They are not yet automatically joined. Current certificates and
planned stocking must not be mistaken for realised historical conditions.

## Evaluation

The outcome is indirect production-timing consistency, not validation of
unobserved weights, biomass or survival. Report weight at fallowing for all
complete cycles, timing errors for crossings, and the proportion never reaching
the reference weight. Do not summarise timing errors only among crossings and
present that as overall accuracy. A matching endpoint cannot identify the
growth curve separately from stocking size and harvesting decisions.

Keep the capped-TGC benchmark fixed. Evaluate a literature-specified thermal
alternative only after its parameters, units, intended fish sizes and treatment
double-counting risks are documented in GROWTH_EVIDENCE.md. No parameter
optimisation, site-specific biological coefficients or new disease mechanism
has been introduced.
