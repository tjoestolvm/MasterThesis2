# Naveide conventional salmon model

**Current results:** [outputs/README.md](outputs/README.md). Start with the
[harvest comparison](outputs/comparisons/naveide/REPORT.md); detailed tables and
secondary figures are in `details/` subfolders. Historical checks are under
`outputs/diagnostics/`.

Deterministic weekly historical replay for locality 11611. The same frozen
`ModelConfig` is used independently for every complete production cycle.

## Run

```powershell
python -m pip install -r requirements.txt
python run_model.py
python -m pytest -q
```

Figures use Matplotlib's noninteractive Agg backend. No GUI is required.

## Package

All modelling parameters, including the previously embedded smooth-U mortality
shape constants, are in `src/aquaculture_model/config.py`.

- `growth.py`: weekly TGC gain, fasting and prior-week treatment growth penalty.
- `mortality.py`: baseline calibration and method-specific treatment mortality.
- `treatments.py`: historical methods, coverage and maximum-overlap aggregation.
- `constraints.py`: fish count, cage density, MAB and harvest checks.
- `biology.py`: weekly state updates and optional stopping rules.
- `validation.py`: cycle detection, full-cycle replay, metrics and figures.
- `io.py`: source loading, deduplication, temperature filling and period selection.

`src/naveide_model` remains a compatibility API for the original simulation and
stopping summary. The new validation API is `aquaculture_model.validate_cycles`.

## Preserved defaults

8 cages of 60,806 m3; 690,000 fish at **150 g**; 200,000 fish/cage maximum;
25 kg/m3 maximum density; 3,120,000 kg MAB; TGC 2.5; temperature capped at
14 C; FCR 1.25; baseline mortality of 10% over 78 weeks with the original
smooth-U profile; 5,000 g harvest threshold. The earlier README's 100 g
statement contradicted the code; the implementation's 150 g is retained.

Treatment fasting is four days for thermal, mechanical, freshwater and bath
methods. Next-week TGC reductions are respectively -0.415, -0.395, -0.365 and
-0.365. Coverage is whole site, specified cages divided by eight, or 0.5 for
unspecified parts of site. Unknown scope gives zero coverage; unknown methods
retain zero growth penalty; unresolved mortality is separately flagged. Multiple weekly events use the maximum coverage,
maximum fasting and strongest TGC reduction. Treatment mortality now uses the five Walde et al. (2023) daily excess rates,
converted to seven-day conditional losses. Mortality aggregation uses the maximum
of each event's own coverage times its loss probability. See
[the mortality specification](docs/TREATMENT_MORTALITY.md).

Set `treatment_mortality_mode="legacy"` with `treatment_mortality_rate=0`
to reproduce the pre-extension numerical replay. Method-specific mode is now
the default; a nonzero legacy scalar cannot be combined with it.

## Validation conventions

A complete cycle is an uninterrupted weekly active run immediately preceded and
followed by reported fallowing. Unknown states and missing calendar weeks break
runs. Censored runs remain in `detected_cycles.csv` but are excluded from validation.
Observed activity is a proxy for stocking and fallowing is a proxy for harvest;
there are no observed fish weights or biomass measurements in this dataset.

Each cycle starts from the same stocking state. Validation continues through the
last active week even after 5 kg or a constraint violation. These are diagnostic
unharvested trajectories, with constraint flags retained; exceeding MAB does not
trigger an invented partial harvest. Normal `run_simulation` retains its original
stop-at-first-event default.

`date` is the source week start. `state_date` is seven days later, after that
week's growth and mortality. The final active week's state is therefore the state
at the observed fallowing boundary. No extra fallow week is simulated. Threshold
and constraint dates use weekly end boundaries, without interpolation within weeks.

`harvest_error_weeks = (modeled_5kg_date - observed_fallow_start) / 7 days`;
negative means early. If 5 kg has not been reached by fallowing, date and error
are blank and `harvest_status` explains why. We do not extrapolate into fallowing
using imputed temperatures and assumed future treatment exposure.

Treatment event count sums parsed records, treatment week count counts weeks with
records, and weighted exposure sums maximum weekly coverage (site-equivalent
weeks). Two half-site records in one week contribute 0.5 under the preserved max
policy, not 1.0. Feed uses start-of-week fish count times individual growth times
FCR, exactly as before. Fish counts remain continuous expected values.

## Outputs

- `outputs/diagnostics/historical/cycle_summary.csv`: all requested validation metrics plus audit fields.
- `outputs/diagnostics/historical/details/simulation_results_all_cycles.csv`: all weekly states, including flags.
- `outputs/diagnostics/historical/details/detected_cycles.csv`: complete and censored observed runs.
- `outputs/diagnostics/historical/details/model_config.json`: the one configuration used in every cycle.
- `outputs/diagnostics/historical/details/weight_all_cycles_with_fallow.png`: weight, fallowing boundaries, 5 kg.
- `outputs/diagnostics/historical/details/biomass_all_cycles_with_fallow.png`: biomass, fallowing boundaries, MAB.
- `outputs/diagnostics/historical/details/harvest_timing_error.png`: timing errors, explicitly marking unreached cycles.
- `outputs/diagnostics/historical/model_vs_observed_fallow.png`: compact timing and endpoint comparison.

See [VALIDATION_REPORT.md](VALIDATION_REPORT.md) for results, numerical regression
evidence, corrected bugs and assumptions needing discussion. No disease modelling,
economics, stochastic temperature, alternative technology or optimisation is added.

## Multi-locality preparation

Place additional weekly exports in `data/lusekoordinering/` using the same columns and delimiter, then
run `python run_localities.py`. Every site is audited for complete cycles,
temperature coverage and temperature range. Full replays require explicit site
setups in `config/locality_setups.json`; biological parameters remain shared.
Results are written separately to `outputs/diagnostics/localities/`.

See [the locality study protocol](docs/LOCALITY_STUDY.md) for candidate IDs,
export instructions and interpretation, and [the growth evidence register](docs/GROWTH_EVIDENCE.md)
for the literature work supporting a future temperature-response comparison.

For a conditional **growth-only** check before site setups are available, run
`python run_growth_plausibility.py`. This explicitly assumes the same 150 g
starting weight and eight-cage treatment coverage at every locality. It does not
claim actual site biomass or MAB performance. The report, cycle tables and three
figures are written to `outputs/diagnostics/growth_plausibility/`. Growth assumptions stay
unchanged; a separately labelled run with treatment records removed isolates
their modeled contribution. Short active episodes remain visible in the outputs.


## First submerged strategy comparison

Run `python run_strategy_comparison.py` to regenerate the matched Naveide cycles
4 and 5 under three explicitly configured cases. Results, treatment audit, three
figures and a run manifest overwrite fixed names in `outputs/diagnostics/strategies/naveide/`.
Check the manifest status is `complete`. See [submerged assumptions](docs/assumptions/submerged.md)
and the generated [comparison report](outputs/diagnostics/strategies/naveide/REPORT.md).

`src/production_strategies/` prepares environmental exposure and treatment schedules;
`src/scenarios/` runs the same biological engine and compares outcomes. Settings are
in `config/scenarios/naveide.json`. No growth-engine equations or cost models are changed.


## Operational harvest policy: increment 3

Run `python run_harvest_comparison.py`. Current plots and tables overwrite fixed
files in `outputs/comparisons/naveide/`; check `run_manifest.json` says complete.
The shared `cage_by_cage` policy schedules one whole cage per week in a 4.5-5.5 kg
mean-weight window. Only that cage receives three days of harvest fasting,
an explicit configurable assumption. End-week collection follows growth and
baseline/treatment mortality. Empty cages no longer count towards occupied-cage
density. The scheduler anticipates clearance duration using known replay inputs;
capacity or weight-window failures remain visible, with surviving fish retained.

Open `harvest_policy.png` for current plots, `harvest_events.csv` for individual
collections, `cage_results.csv` for cage states and `cycle_summary.csv` for outcomes.
No boat capacity is verified; a cage collection is not necessarily one boatload.
An optional biomass limit can flag batches that exceed a specified transport cap.
The previous policies remain regression-tested, and historical diagnostic outputs
retain the original 5 kg reference and unchanged biological coefficients.

See [harvest assumptions and equations](docs/assumptions/harvesting.md) for the
planning heuristic, evidence, fasting overlap and remaining limitations. The Word
specification is revision 0.10; Appendices E-F define harvesting/technology and Appendix G records the mortality override.


## Semi-closed full-cycle reference

The selected comparison includes `semi_closed`: eight assumed 60,000 m3 units,
45 kg/m3 density ceiling, 35 m PreventLice intake exposure and removal of all
eligible lice-treatment episodes. Stocking, MAB, fish-count limit, growth/feed coefficients and harvest policy remain shared; semi-closed background
mortality is assumed 2% over 78 weeks versus 10% for conventional and submerged. No transfer stage is implemented.
See [semi-closed assumptions and evidence](docs/assumptions/semi_closed.md).

Both comparison runners overwrite their existing plots/tables with all three
strategies. Effective scenario configurations are recorded in run manifests.
The current 600,000-fish, six-cage comparison completes cycle 5 for all technologies.


## Current comparison setup: 600,000 fish and six cages (revision 0.10)

The selected shared setup is now config/scenarios/naveide_setup.json: 600,000 fish
at 150 g in six cages (100,000 fish/cage initially) for all three technologies.
Both comparison runners use this setup. Original historical ModelConfig defaults
remain 690,000 fish and eight cages for reproducibility. The previous setup can
be reproduced by changing this JSON; no duplicate result folder is created.

Volumes remain 60,806 m3/cage for conventional/submerged and 60,000 for semi-closed.
MAB remains 3,120 t; all biological coefficients, mortality assumptions and
harvest rules are unchanged. Numerical cage-count treatment notes now divide by
six rather than eight, with the existing cap at full coverage; unknown partial
coverage remains 0.5. These are assumed schedules on the new layout, not a
reconstruction of actual historical cage identities.

Cycle 5 now completes six weekly cage collections for all technologies:
conventional 2,717.10 t, final harvest 2024-03-11; submerged 2,780.92 t,
2024-02-05; semi-closed 3,053.28 t, 2024-01-15. All capacity checks pass.
Cycle 4 remains incomplete at the observed fallowing boundary. This supersedes
the previous semi-closed MAB-failure result for the larger stocking setup.


## Staged nursery-to-growout strategies

`python run_harvest_comparison.py` compares the full-cycle strategies and staged
nursery-to-growout scenarios. Both semi-closed-to-open and
semi-closed-to-submerged scenarios transfer at fasting-adjusted mean weights of
700 g, 1,000 g, 1,500 g or 2,000 g into their configured growout cages. Three
transfer-fasting days and zero additional transfer mortality are shared
assumptions. Nursery capacity for 600,000 fish is unverified; this is additional
infrastructure to the growout cages. No repeated nursery batches are modelled.

See [staged assumptions and equations](docs/assumptions/staged.md),
[transfer events](outputs/comparisons/naveide/details/transfer_events.csv) and
the `config/scenarios/semi_closed_to_*.json` configurations. Growth, age and
cumulative accounts continue across transfer; growout treatment schedules retain
their calendar dates.
The separate unharvested diagnostic runner retains the three full-cycle strategies.
The Word specification revision 0.11, Appendix I, describes the staged model.

## Economic comparison for the 2024 cycle

Run `python run_economic_comparison.py` to evaluate operational production
economics for the single cycle whose observed fallowing starts in 2024. Results
are written to `outputs/economics/naveide/`. Open `economic_report.html` and
choose a sale price from the drop-down to view formatted comparison tables for
number harvested, revenue, profit and production duration through final
harvest, alongside the growth-and-harvest graph. Detailed CSVs remain available.
The model evaluates salmon prices of 70, 80, 90 and 100 NOK/kg. Smolt is costed once at the specified 100 g purchase weight;
successful post-smolt transfer is charged NOK 100,000 once. See the
[economic assumptions](docs/assumptions/economics.md) before interpreting
results.
