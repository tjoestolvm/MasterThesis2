# Historical validation report: treatment mortality update

Updated 2026-10-01. Method-specific treatment mortality is now enabled; all growth
and baseline mortality parameters retain their previous values. This section and
current CSVs supersede the pre-extension results retained below. See
[the mortality specification](docs/TREATMENT_MORTALITY.md) for equations and evidence.

| Cycle | Final fish | Survival (%) | Treatment deaths | Biomass at fallow (kg) | Feed (kg) | First MAB exceedance | Unresolved events |
|---|---:|---:|---:|---:|---:|---|---:|
| 2 | 642,320.27 | 93.0899 | 5,933.76 | 2,053,105.96 | 2,500,985.49 | None | 0 |
| 3 | 612,458.14 | 88.7620 | 20,524.09 | 2,912,696.63 | 3,681,069.93 | None | 2 |
| 4 | 624,997.61 | 90.5794 | 13,059.49 | 2,868,466.92 | 3,608,029.28 | None | 0 |
| 5 | 589,385.25 | 85.4182 | 26,646.83 | 3,528,713.99 | 4,625,786.16 | 2024-02-05 | 0 |

All four weight trajectories and threshold dates are unchanged. Cycle 5 reaches
5 kg on 2024-01-29, ten weeks before observed fallowing. Other cycles do not
reach 5 kg before fallowing. Cycle 5 first exceeds MAB on 2024-02-05 (previously
2024-01-22); it has ten end-state and ten pre-mortality MAB violation weeks.
No density violations occur. Treatment deaths are cumulative deaths attributed
to this component, not the difference in final survivors: subsequent baseline
deaths also fall when fewer fish remain. Two cycle-3 events have unresolved
mortality methods/products and contribute no parameterised mortality effect.

Verification: 79 pytest tests passed, including the unchanged legacy numerical
fixture with treatment mortality explicitly disabled, all five rate conversions,
coverage/overlap, ambiguous product mapping, mass balance, unchanged growth,
feed timing and pre-mortality constraint flags. All three runners completed:
`run_model.py` (four cycles, 269 weeks), `run_localities.py` (nine sites audited,
one declared setup replayed), and `run_growth_plausibility.py` (43 active runs).
No mortality sensitivity scenarios were run. The DOCX archive and every XML part
were structurally validated; the document was not rendered in Word for visual review.

Runners/tests now use `data/lusekoordinering/`, following the data relocation
during this update. PreventLice and NYTEK inputs are not incorporated. No commit
was made. Updated modules: config, mortality, treatments, biology and validation;
updated runners/tests, README, this report, Word specification and generated outputs;
added `tests/test_treatment_mortality.py` and `docs/TREATMENT_MORTALITY.md`.

---

The following is the archived refactor report with treatment mortality disabled.
# Archived pre-extension validation report

## Scope and numerical preservation

Read the empty AGENTS.md and inspected the repository's source, input dataset,
existing CSV outputs and figures before refactoring. No commits were made.
All biological defaults are preserved, including the actual 150 g stocking
weight. The saved pre-refactor fixture contains 258 weekly rows and every original
output column. Tests compare both the compatibility simulation and the matching
prefix of the full validation replay with this fixture (rtol 1e-13, atol 1e-10).

The full replay has 269 weeks across four complete cycles. Cycles 1 and 6 are
censored and excluded. Validation continues after harvest/MAB thresholds to
calculate the state at observed fallowing. This changes the validation horizon,
not the biological equations or parameters.

## Cycle results

Dates describe weekly end states. NA means 5 kg was not reached within the
observed active period, so a signed timing error cannot be estimated without
additional assumptions. It does not mean zero error. Error = model minus observed.

| Cycle | Observed start | Observed fallow | Weeks | Modeled 5 kg | Error (weeks) | First MAB violation |
|---|---|---|---:|---|---:|---|
| 2 | 2016-09-19 | 2017-09-25 | 53 | NA | NA | None |
| 3 | 2018-09-17 | 2020-01-13 | 69 | NA | NA | None |
| 4 | 2020-08-31 | 2021-11-22 | 64 | NA | NA | None |
| 5 | 2022-09-05 | 2024-04-08 | 83 | 2024-01-29 | -10 | 2024-01-22 |

| Cycle | Weight at fallow (kg) | Final fish count | Survival (%) | Biomass at fallow (kg) | Cumulative feed (kg) |
|---|---:|---:|---:|---:|---:|
| 2 | 3.196390 | 648,149.14 | 93.934658 | 2,071,737.29 | 2,514,645.88 |
| 3 | 4.755748 | 632,162.06 | 91.617690 | 3,006,403.51 | 3,755,578.68 |
| 4 | 4.589565 | 637,831.29 | 92.439318 | 2,927,367.95 | 3,635,593.15 |
| 5 | 5.987109 | 614,660.08 | 89.081171 | 3,680,037.15 | 4,723,116.86 |

| Cycle | Treatment events | Treatment weeks | Weighted exposure (site-weeks) | Imputed temperature weeks | MAB violation weeks |
|---|---:|---:|---:|---:|---:|
| 2 | 4 | 4 | 2.00 | 0 | 0 |
| 3 | 15 | 13 | 7.50 | 0 | 0 |
| 4 | 10 | 9 | 4.50 | 0 | 0 |
| 5 | 21 | 20 | 9.25 | 1 | 12 |

There are no cage-density violations. Cycle 5's endpoint biomass exceeds MAB;
that trajectory is a diagnostic result and is not a feasible production plan.
Full precision is available in outputs/diagnostics/historical/cycle_summary.csv.

## Bugs corrected and ambiguities retained

- README merge-conflict markers removed and its 100 g claim corrected to the
  existing code's 150 g. No stocking parameter changed.
- Old validation conflated model stopping (including MAB) with reaching 5 kg,
  and stopped before the observed endpoint. These are now separate outcomes.
- End-of-week states were labelled using source week starts. The source date
  remains for compatibility; new state_date and validation dates are seven days
  later. No additional week of growth is added.
- Cycle detection previously accepted consecutive rows as consecutive weeks.
  Missing calendar weeks now break cycles. Supplied complete cycles are unchanged.
- At zero temperature or zero TGC, a cube-root round trip could slightly reduce
  weight and miss an exact harvest threshold. Zero growth now preserves weight
  exactly. This does not change the supplied historical replay regression.
- Headless plotting avoids the local Tk installation's missing init.tcl failure.
- Source loading retains the original row-linear interpolation and endpoint
  filling, without a gap limit. It is not time-based interpolation across gaps.
  The source has 597 rows, reduced to 595 after two blank duplicates are removed;
  23 cleaned rows have unknown fallow status and one date gap is 126 days.
  Of 176 filled temperature rows across the entire series, only one belongs to
  complete cycles: 2022-12-19, filled to 8.4 C.
- The max-overlap treatment rule can combine coverage from one event with the
  strongest penalty from another. Unknown methods/scopes remain zero effect or
  zero coverage as before; this is an assumption needing evidence, not silently
  corrected here.

## Discussion before the next modelling step

1. Does the first active report represent actual stocking? Obtain cycle-specific
   smolt dates, counts and weights before interpreting timing errors biologically.
2. Does fallowing closely follow final harvest, and were there partial harvests or
   multiple cohorts? Observed fallowing alone cannot validate weight, mortality,
   feed or biomass; all these reported endpoint values are model predictions.
3. Confirm 150 g stocking, 60,806 m3 per cage, eight active cages, equal allocation,
   FCR, mortality shape and 14 C cap before changing any assumptions.
4. Confirm treatment coverage, overlap, fasting days and one-week TGC carry-over.
5. Agree a projection protocol if every cycle must have a future 5 kg date.
   Extending beyond observed fallowing requires new temperature/treatment
   assumptions; current unavailable dates are deliberately retained.
6. Decide how to represent real harvesting at MAB. Current full-cycle validation
   deliberately retains unharvested biomass to expose the mismatch.

## Files changed

Added src/aquaculture_model/{__init__,config,growth,mortality,treatments,
constraints,biology,validation,io}.py. Replaced the original large model.py with
compatibility exports and its old summary API. Updated run_model.py, README.md,
and requirements.txt. Added pytest.ini, tests/test_model.py, the legacy CSV fixture
and its README, and this report. Regenerated the two existing output CSVs and
three figures; added detected_cycles.csv, model_config.json and
harvest_timing_error.png. Source data, AGENTS.md and .gitignore are unchanged.

## Verification

Run the full model with `python run_model.py` and all tests with
`python -m pytest -q`. Tests cover TGC/cap/zero growth, treatment coverage and
carry-over, both mortality calibrations, fish/cage, density, MAB, harvest,
FCR, cycle censoring/gaps, full endpoint reporting, treatment totals, input
handling and the complete saved legacy regression.

Final full-model execution succeeded: four complete cycles, 269 weekly rows,
all CSV/config outputs and four PNG figures generated. Final test command was
`python -B -m pytest -q -p no:cacheprovider`: **37 passed in 0.87 s**, no warnings.
The cache plugin was disabled for the final run because a prior passing run
encountered a local cache-directory permission warning. Tests used permission to
access pytest's temporary directory. `git diff --check` passed. Figures were
visually inspected; a timing-plot annotation overlap was corrected.


## Cage harvest increment verified 2026-10-02

The earlier sections describe the original validation refactor. The current
operational comparison now uses a separate, shared cage-by-cage policy. It does
not change the historical diagnostic model. See
[the current operational report](outputs/comparisons/naveide/REPORT.md) and
[harvesting equations and assumptions](docs/assumptions/harvesting.md).

One cage per week was selected by the user. Three fasting days for the selected
cage are a provisional evidence-informed assumption. The 4.5-5.5 kg mean-weight
window is now checked during clearance; exceeding its upper boundary is a policy
failure, not an unlimited end-of-cycle harvest. Forecasts use known replay inputs.
No verified vessel capacity, holding cage, costs or sensitivity analysis is added.

| Cycle | Scenario | First collection | Last collection | Cages collected | Live harvest (t) | Mean harvest weight (kg) |
|---|---|---|---|---:|---:|---:|
| 4 | Conventional | Not reached | Not reached | 0 | 0 | - |
| 4 | Submerged | Not reached | Not reached | 0 | 0 | - |
| 5 | Conventional | 2024-01-22 | 2024-03-11 | 8 | 3074.08 | 5.132 |
| 5 | Submerged | 2023-12-18 | 2024-02-05 | 8 | 3138.42 | 5.080 |

Cycle 4 ends at observed fallowing with approximately 4.120 kg conventional and
4.218 kg submerged; no environmental data are extrapolated. Both cycle-5 runs
respect pre-mortality MAB and cage density and collect within the weight window.
Conventional collections contain about 74,280-75,438 fish; submerged collections
76,683-77,891 fish. Higher total harvest than MAB across dates does not imply a
standing-biomass exceedance.

Changed implementation files: added src/aquaculture_model/cage_harvest.py and
tests/test_cage_harvest.py; updated src/aquaculture_model/config.py, harvest.py,
src/scenarios/runner.py, harvest_report.py, run_strategy_comparison.py and
run_harvest_comparison.py. Updated README.md, this report and the Word document
(revision 0.7, Appendix E); added docs/assumptions/harvesting.md. Regenerated model
outputs; the operations folder now includes cage_results.csv and harvest_events.csv.

All five runners completed: run_model.py, run_localities.py,
run_growth_plausibility.py, run_strategy_comparison.py, run_harvest_comparison.py.
SHA-256 checks confirmed byte-identical historical all-cycle and diagnostic
strategy weekly CSVs before/after the rerun. Word ZIP/XML integrity and
`git diff --check` passed; the new harvest figure was visually inspected.

Full test command:
`python -B -m pytest -q --basetemp=.pytest_cache/cage_harvest_final_validation`

**124 passed in 6.06 seconds**, including 18 new cage-policy cases. Pytest's default
temporary directory was inaccessible in this environment, so the successful run
used a dedicated workspace-local temporary directory. Tests verify fish/biomass
conservation, cage emptying, fasting isolation and overlap, constraints,
anticipatory scheduling, throughput, exact target equality and legacy behaviour.

Remaining discussion points: actual vessel capacity, cold-water fasting duration,
historical cage identities/fasting dates, perfect-information planning and whether
one cage per week is attainable. A policy failure is not proof that no other
harvest schedule is feasible. No existing biological coefficients were changed.
Nothing was committed.


## Full-cycle semi-closed extension (revision 0.8)

Added production_strategies/semi_closed.py and tests/test_semi_closed.py. Updated
StrategyConfig, shared episode filtering, scenario runner, selected JSON settings,
comparison reports/figures and run manifests to support three technologies with
explicit scenario-specific physical limits. Updated README, submerged assumptions,
added semi_closed.md and appended Word Appendix F. No transfer strategy is built.

Selected settings: eight assumed S1-inspired 60,000 m3 units; 45 kg/m3 ceiling;
35 m intake-temperature proxy; zero eligible lice episodes. Shared 690,000 fish
at 150 g, 200,000 fish/cage ceiling, MAB and biological coefficients are unchanged.
Adequate oxygen/mixing and minimum 60 m site depth remain unverified assumptions.

Cycle 4 semi-closed ends at 4.144 kg with no harvest. Cycle 5 removes six cages
(2,398.26 t) before harvest_window_infeasible on 2024-01-15, leaving two cages
(approximately 157,441 fish, 867.95 t). MAB and density pass. Partial output must
not be ranked against completed-cycle yields. The diagnostic 5 kg date is
2023-12-18; this does not imply feasible final clearance under one cage/week.

All 134 tests passed in 7.03 seconds:
python -B -m pytest -q --basetemp=.pytest_cache/semiclosed_final_tests

All five model runners completed. Before/after dataframe checks confirm unchanged
conventional and submerged weekly values in diagnostic and operational outputs.
The operational blank violation column changes inferred CSV dtype when the new
failure text is included; this is not a numerical change. Word ZIP/XML integrity
and git diff --check pass. The updated operational figure was visually inspected.
No commits were made.


## Mortality override and output organisation (revision 0.9)

Semi-closed now explicitly sets baseline_cycle_mortality=0.02 in the scenario
JSON. StrategyConfig validates and applies the optional override; the shared
ModelConfig default remains 0.10. mortality.py is unchanged, including its
78-week calibration, smooth-U shape and terminal hazard. Effective targets and
reference duration are exported in cycle summaries and manifests. This is an
assumed full-cycle extrapolation informed by the reported 2.08% Aquatraz result,
not direct evidence for mortality from 150 g over 78 weeks.

Cycle 4 is still incomplete for all technologies. Cycle 5 conventional/submerged
complete with unchanged outcomes. Semi-closed now stops for MAB failure on
2023-11-27 before any harvest: start-week weight 4.487 kg is below the 4.5 kg
scheduling minimum, peak biomass reaches 3,150.66 t, and approximately 679,676 fish
remain. Density is not binding. This supersedes the earlier semi-closed six-cage
result. Stocking and harvest policy were not adjusted to remove the failure.

New output entry point: outputs/README.md. Current operational results are under
outputs/comparisons/naveide; all diagnostic studies are under outputs/diagnostics.
Each folder keeps primary results at its root and generated supporting artifacts
in details/. All existing named supporting outputs were preserved and moved;
unknown/user files are not removed. Old top-level result locations are retired.
Runners overwrite the same outputs and comparison manifests enumerate nested files.

Implementation changes: production_strategies/base.py, scenario JSON,
scenarios/runner.py, both comparison reports, all five runner entry points;
new aquaculture_model/outputs.py; tests/test_semi_closed.py, test_strategies.py
and new test_outputs.py. Updated README, output index, documentation links,
semi_closed.md and Word Appendix G (revision 0.9). No changes to the mortality,
growth or harvesting equations.

Verification: 143 tests passed in 6.57 seconds using
python -B -m pytest -q --basetemp=.pytest_cache/mortality_output_final_tests .
All five runners passed. Before/after dataframe comparisons confirm conventional
and submerged weekly values unchanged in both diagnostic and operational modes.
Both comparison manifests are complete, contain the 0.02 effective override and
list existing output files. Word ZIP/XML integrity and git diff --check pass.
The output organisation test verifies repeated runs replace only named details
and preserve user files. No commits made.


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

Verification of revision 0.10: both comparison runners completed; 144 tests passed in 7.50 seconds. Added a shared setup JSON, updated runners and summary provenance, added an integration test for all six-cage outcomes, and updated the Word specification. No commits.


## Staged semi-closed nursery to open cages (revision 0.11)

Added production_strategies/staged.py, transfer.py and
config/scenarios/semi_closed_to_open.json. The operational runner now compares
four strategies; its staged configuration composes the existing semi_closed and
conventional_matched specifications. The diagnostic runner deliberately retains
the three full-cycle technologies. Added tests/test_staged.py and documentation
in docs/assumptions/staged.md and Word Appendix I. Updated scenario runner,
harvest report, output layout, README and output index.

The shared biology function now accepts continuing week index, prior treatment
carry-over and additional fasting days. The cage engine accepts the resulting
biological template; the existing calculation path is preserved by default.
Transfer fasting shares the same growth-retention helper as harvest fasting.
No existing biological coefficient or harvest policy was changed.

User-selected transfer assumption: three fasting days and no additional transfer
mortality. One 60,000 m3 nursery supplies six open cages at the first eligible
weekly end boundary at or above 1 kg including fasting. The nursery fish-count
limit is explicitly 600,000 and unverified, replacing the inherited 200,000 limit
only for this nursery. It is additional infrastructure; utilisation and costs
are not established. Receiving capacity is checked before movement; unsuccessful
transfers retain fish and explicitly fail. Biological age and cumulative feed/
deaths continue; open treatments retain original calendar dates.

Cycle 4 transfer: 2021-03-15, 1.007728 kg, approximately 595,780 fish. No completed
harvest by the observed boundary. Cycle 5 transfer: 2023-03-20, 1.019663 kg,
approximately 595,780 fish. Six open-cage collections complete on 2024-02-26,
with 2,806.55 t harvested at mean 5.195 kg. Transfer adds no sale or mortality.

All 156 tests passed in 8.27 seconds using
python -B -m pytest -q --basetemp=.pytest_cache/staged_full_tests .
The twelve added cases cover site/cage mass balance, fasting and overlap,
calendar exposure switches, mortality-age continuity, retained treatment
carry-over, input censoring, transfer exactly at horizon end, receiving/nursery
capacity failures, and invalid configurations. All five runners passed. Exact
before/after dataframe checks confirmed unchanged existing three-strategy
weekly results in both modes. Comparison manifests are complete with existing
listed artifacts. Word ZIP/XML and git diff --check passed; the updated figure
was visually inspected. No commits were made.

## Focused cycle 5 comparison (2026-10-05)

The operational runner now selects cycle 5 by default; `--cycle ID` selects another observed complete cycle. The biological engine and scenario parameters are unchanged. The report in `outputs/comparisons/naveide/cycle_5/` contains two primary tables and three figures, with full audit files under `details/`. Previous combined operational artifacts were retired; diagnostic studies remain separate.

All four strategies reproduce their prior cycle-5 weekly outputs exactly. All complete harvest and pass capacity checks. Live harvest remains 2,717.10 t conventional, 2,780.92 t submerged, 3,053.28 t semi-closed and 2,806.55 t semi-closed-to-open.

Validation: 159 pytest tests passed, including selected-cycle, cohort accounting, incomplete-outcome and resolved-assumption reporting checks. The runner was executed twice to confirm stable output placement; manifest completion and listed artifacts were checked. All three figures were visually inspected. No costs, sensitivity analysis or new biological assumptions were introduced.

## Skretting growth-engine experiment (2026-10-05)

Extracted the complete 41-by-11 growth-rate table from the supplied Fosund and Strandkleiv (2021) thesis, Appendix B, printed pp. 97-98, attributed to Skretting (2018). Rates, unused reference FCR and source provenance are in data/growth/. New selectable table engine uses daily percentage compounding, linear interpolation, explicit boundary holding for this run, and the original relative recovery penalty. All choices are documented in docs/SKRETTING_GROWTH.md and Appendix J of the mathematical Word model.

Tests: 165 passed in 12.69 seconds. Baseline TGC weekly outputs reproduce the preceding run exactly. Both engines were run on cycle 5; cohort balances and complete manifests were verified. Table scenario final harvest: conventional 2024-01-01 (70 days earlier), submerged 2023-12-04 (63 earlier), staged 2024-01-01 (56 earlier). Semi-closed stops with harvest_window_infeasible on 2023-11-20 after five collections; 2,492.20 t harvested and 547.49 t remaining. No adjustment was made to force successful clearance.

Temperature-boundary weeks: conventional 10, submerged 3, semi-closed 1, staged 8. Actual-cage potential-weight lookup boundary weeks: 0, 0, 1, 1 respectively. These explicit extensions are not empirical evidence beyond the table domain. The experiment does not validate either growth model or establish a technology ranking.
