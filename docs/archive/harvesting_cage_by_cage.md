> Current growth: Skretting 2012 table; see [specification](../SKRETTING_GROWTH.md). Numerical results and dated run accounts below describe earlier runs and are superseded by [current cycle 5](../../outputs/comparisons/naveide/cycle_5/REPORT.md). Technology and harvest assumptions otherwise remain unchanged.

# Shared cage-by-cage harvesting: specification revision 0.7

Implemented in `src/aquaculture_model/cage_harvest.py`, selected by
`run_harvest_comparison.py`. Historical validation remains an unharvested replay.
The previous `final_only` and `capacity_partial` policies remain available for
regression; the current operational comparison uses `cage_by_cage`.

## Explicit assumptions

- One whole cage per week, shared by conventional and submerged (user-selected).
- Equal initial allocation: 690,000 / 8 = 86,250 fish per cage at 150 g.
- Minimum start-week mean weight for scheduling: 4.5 kg. Maximum planned mean
  weight: 5.5 kg. This is a planning window, not a legal or individual-fish limit.
  Unlike revision 0.6, an overshoot is flagged rather than silently accepted.
- Three harvest-fasting days, configurable, only for the selected cage.
- Collection at week end after growth and both mortality updates.
- A cage batch is a collection operation, not a verified boatload. The optional
  `harvest_max_batch_biomass_kg` defaults to None because vessel capacity is
  unverified. No 200,000-fish vessel limit is asserted or inferred from the cage
  stocking constraint. No holding/slaughter cage is modelled.
- Growth now uses the shared Skretting 2012 table; FCR and mortality coefficients are unchanged.
  Harvest fasting uses the existing proportional lost-growth convention. No
  new fasting weight-loss, compensatory growth or handling mortality term is added.

Hvas et al. (2024), *Fasting and its implications for fish welfare in Atlantic
salmon aquaculture*, describes pre-operation feed withdrawal typically lasting
48-72 hours. This motivates a three-day scenario, not a universally adequate gut
clearance time. [Review, DOI 10.1111/raq.12898](https://doi.org/10.1111/raq.12898).
[IMR's accompanying summary](https://www.hi.no/hi/nyheter/2024/mai/oppdrettslaks-taler-fint-a-faste)
notes dependence on fish size and temperature and potentially longer durations
for large fish in cold water. Temperature-dependent fasting needs discussion
before claiming an operational recommendation.

## Scheduler

At each week start, select up to the configured number of eligible occupied
cages, largest mean weight first, breaking ties by cage number. Test a candidate
plan that waits one week, then empties eligible cages in weekly collection slots.
The lookahead is at most ceil(occupied cages / slots per week) + 1 weeks, truncated
to the supplied active-period inputs. If that delayed plan breaches capacity,
the 5.5 kg upper limit or a configured batch limit, begin collecting now. Reaching
exactly the upper target also triggers collection. Once clearance has begun,
collect eligible cages each week. Never empty the entire site outside the slots.

Forecasts use known future replay temperatures, treatments and mortality; this is
perfect information, not a fitted predictor. Pre-mortality peaks do not credit
that week's deaths; future weeks start with predicted survivors. This heuristic
is neither profit optimisation nor a proof of globally optimal scheduling.
A failure means the chosen policy failed; it does not prove all possible policies
would fail. If data end first, retain live fish with an incomplete status. No
future exposure, treatment schedule or temperature is invented.

## Cage dynamics and fasting overlap

Let N[j,t] and W[j,t] denote cage fish count and mean grams. Let G[j,t] be the
existing post-treatment-TGC-adjusted weekly gain before current-week fasting.
Let q[t] be existing treatment coverage, d[t] treatment fasting days, and h[j,t]
be three days for a scheduled cage and zero otherwise.

R[j,t] = (1-q[t]) max(0, 1-h[j,t]/7)
         + q[t] max(0, 1-max(d[t],h[j,t])/7)

W'[j,t] = W[j,t] + G[j,t] R[j,t]

This assumes maximal fasting overlap on the treated fraction because daily dates
are unknown. Nonselected cages use the existing weekly growth function directly,
with its unchanged numerical operation order. Treatment coverage fractions are
applied uniformly to occupied cages; we do not infer which actual cages were
treated or recalculate historical reported-cage fractions against fewer occupied
cages. This is a remaining approximation, explicitly shared by the technologies.

D_base[j,t] = N[j,t] m_base[t]

D_treat[j,t] = (N[j,t] - D_base[j,t]) m_treat[t]

N_preH[j,t] = N[j,t] - D_base[j,t] - D_treat[j,t]

Feed[j,t] = max(0, FCR N[j,t] (W'[j,t]-W[j,t]) / 1000)

For selected cages, if all checks pass, H[j,t] = N_preH[j,t]; otherwise H=0.
Harvest live biomass Q[j,t] = H[j,t] W'[j,t]/1000.
Closing fish N[j,t+1] = N_preH[j,t] - H[j,t].
Empty cages receive no growth, feed, mortality or later harvest.

## Constraints, dates and accounting

Before collection, check sum_j N[j,t] max(W[j,t],W'[j,t])/1000 <= MAB;
check each cage's corresponding biomass / cage volume <= density limit;
check N[j,t] <= fish-per-cage limit. Empty cage volume never dilutes occupied
cage density. Check all occupied cage means against the upper weight limit.
If configured, compare each selected cage's surviving harvest biomass to the
batch limit. Capacity failure takes precedence over weight-window failure, then
transport failure. On failure, keep surviving fish, export the violation and
stop without a sale that would hide the violation. The selected cage's planned
fasting remains in that failed week's biological state.

Dates identify start of source week (`date`) and end-week collection/state
(`state_date`). Last-cage collection ends the cycle. Total harvested biomass
across dates can exceed MAB because MAB applies to standing biomass.

N_start = remaining fish + baseline deaths + treatment deaths + harvested fish.

B_start + biomass growth = B_end + dead biomass + harvested live biomass.

Site weight is the fish-number-weighted mean over remaining occupied cages.
After full clearance, retain the last pre-harvest mean only as a reference; it
does not represent live fish. Mean harvest weight is total harvested biomass /
total harvested fish. Summary minimum/maximum harvest weights refer to weekly
batch means (one cage per week in the selected scenario); cage-specific weights
are in the event file. Fish counts remain continuous expected values.

## Outputs and remaining questions

`outputs/comparisons/naveide/details/harvest_events.csv`: each cage collection.
`cage_results.csv`: every cage-week; `weekly_results.csv`: site aggregates;
`cycle_summary.csv`: outcomes; `harvest_policy.png`: biomass, weight and cumulative
harvest plots. Files are overwritten by the same runner, and `run_manifest.json`
records completion and configuration. Diagnostic plots remain in their separate
folders and do not display the harvest policy.

Vessel capacity/availability, cold-water fasting duration, actual treatment-cage
identity and fasting overlap are unresolved. The 60 m submerged site requirement
also remains unverified. No costs, sensitivity analysis or holding stage are added.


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
