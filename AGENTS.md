# Master thesis model – development instructions

## Purpose

This repository contains the modelling framework for a master's thesis on
site-specific suitability of salmon farming production systems in Norway.

The ultimate objective is to develop a methodology that uses publicly
available site data to compare the biological and economic performance of:

- conventional open-net cages
- submerged cages
- semi-closed systems
- closed systems

The model runs every complete production cycle stocked from 2020 (when PreventLice
starts) at conventional sites in the Chapter 5 population with a PreventLice profile
to 35 m and at least 30 active weeks (1,589 cycles at 737 sites; selected by
build_site_inputs.py into data/sites/cycles.csv). Chapter 5's regression covers
2021-2025; the cost model includes 2020. Naveide
(11611) was the first case site. Each site's standing biomass is limited by its
own licensed capacity (MTB) in the aquaculture register (decision 2026-12-04).

The current priority is a biological and economic comparison of seven strategies:
conventional (baseline), submerged, semi-closed, and a semi-closed nursery followed
by open-net or submerged grow-out with transfer at 1 or 2 kg (decision list
2026-11-02/03, ../model_decisions_plan.md). Economics (levelised production cost per
kg round weight and equivalent annual value under price scenarios, in 2025 NOK;
decided 2026-10-05, units 2026-11-04) is
a separate layer that reads the biology output file and never changes biology.
Historical fallowing checks are plausibility checks, not independent validation.

---

## Core modelling principles

1. Use weekly time resolution.

2. Keep the model site-specific.
   Environmental observations such as temperature and treatment history
   should come from site data whenever available.

3. Separate:
   - historical replay / model validation
   - predictive scenario simulation
   - economic evaluation

4. Do not calibrate parameters independently for each production cycle.
   Parameters should be common across cycles unless there is an explicit,
   documented biological reason otherwise.

5. Do not introduce new biological mechanisms or parameter values silently.
   Every parameter must be:
   - supported by literature/data, or
   - explicitly labelled as a modelling assumption.

6. Keep assumptions centralized and configurable.

7. Do not tune the model merely to reproduce observed fallowing dates.

8. Preserve missing-data uncertainty.
   Do not silently replace missing values without recording that an
   interpolation or assumption was used.

9. Regulatory and physical constraints must be represented explicitly.

10. The biological model should remain reusable across production
    technologies. Technology-specific effects should modify the common
    biological engine rather than duplicate it.

---

## Current shared setup (all sites and strategies)

Set in src/aquaculture_model/config.py (ModelConfig) and config/scenarios/.

- Weekly time step; one cohort of 400,000 smolts at 200 g in every strategy (Nofima/FHF
  large-smolt survey 2023: Norwegian mean 200 g spring, 180 g autumn)
- Conventional and submerged: stocked in 2 cage positions of 200,000 fish,
  split into 4 positions at 3 kg (moved to a crowding treatment within 2 weeks;
  4 days fasting for all fish; no added mortality); 60,806 m3 and 25 kg/m3 per
  position; all 4 positions paid for the whole cycle
- Semi-closed (full cycle and nursery): one Aquatraz C2 unit, 60,000 m3,
  400,000 fish, 45 kg/m3, temperature at the 35 m intake
- Temperature: PreventLice by depth band (conventional 1-15 m, submerged
  15-30 m, semi-closed 35 m)
- Site biomass limit: the site's own licensed capacity (MTB, register snapshot 2026),
  for every strategy including the closed unit (akvakulturdriftsforskriften § 47);
  a cycle in which any strategy breaches it, or at a site without a capacity, is left out
- Growth model: Skretting's SGR formula (code received from Skretting, December 2026;
  replaces the 2012 table, decision 2026-12-08); used between 1 and 20 C, outside them the
  nearest limit is used and the week is flagged, see docs/SKRETTING_GROWTH.md
- Post-treatment growth loss: -delta TGC / 2.8 of the next week's growth
  (Walde et al. 2023, Table 2); TGC is used for nothing else
- Shared FCR: 1.25, provisional; source-table FCR columns remain inactive
- Background mortality: constant weekly rate, 7.7% over 78 weeks for open and
  submerged cages (Oliveira et al. 2021), 2% for the semi-closed unit
- Harvest: whole cohort in the first week whose fasting-adjusted mean reaches
  5.0 kg; fasting 50 degree-days, at most 7 days; no upper weight cutoff or cage slots
- Staged: nursery unit at the grow-out site (same temperature profile, shared feed
  barge and workboats); transfer at 1 or 2 kg, 3 days fasting, straight into 4 grow-out
  positions, no added mortality; nursery fallow 4 weeks (economics only); after the
  transfer the fish are lice-free for one louse generation at the grow-out temperature
  (Hamre et al. 2019 molt rate; 36 days at 10 C) and treatment records in those weeks are removed
- Runs may continue up to 26 weeks past observed fallowing; in the historical replay
  extension weeks carry no treatments (no records exist for them); the synthetic
  break-even schedules (run_breakeven.py) may place treatments in them, because the
  modelled fish are at the site. A cycle is used only if the conventional cohort harvests
  within 10 weeks of the observed fallowing (plausibility criterion, run_all.py)
- Disease effects are currently excluded

These are current modelling assumptions and may later be revised.
Do not change them without explicitly documenting the change.

---

## Treatments

Historical treatments are exogenous inputs during historical replay.

Treatment effects should account for treatment coverage.

If k cages are treated at a site with C cage positions:

coverage = k / C

C is the site's NYTEK positions. Without a NYTEK certificate, C is estimated
from the site's MTB in the aquaculture register x the median positions per
tonne MTB at NYTEK sites (2.56 per 1,000 t), rounded and at least the largest k
the site has reported: an explicit assumption (median error about 25% at NYTEK
sites; MTB is today's register value). Where C is unknown (3 sites), 'k cages'
records count as "parts of site".

If the source says "whole site":

coverage = 1

If the source says "parts of site" without a cage count (all such records
before 2024, i.e. 2020-2023 in the selected cycles):

coverage = partial_site_coverage (0.304, the 2024-25 mean); it must remain an
explicit, configurable parameter.

Multiple treatment methods reported in the same week must not automatically
be assumed to apply to different cages. Avoid double counting exposure
(weekly maximum of coverage, fasting and growth loss, taken over the records with
a biological effect; in-feed and unresolved records add no coverage).

Current treatment model includes, per method (Walde et al. 2023, Table 2):

- fasting/feed withdrawal around treatment
- temporary post-treatment growth penalty (treatment-specific delta TGC)
- treatment mortality

Non-medicinal treatments of unknown method ("ikke-medikamentell" before 2024,
"annen behandling") take the average of the known 2024-25 non-medicinal methods
(data/sites/treatment_averages.json). In-feed treatments have no biological effect.
See docs/TREATMENT_MORTALITY.md.

---

## Validation philosophy

The goal is not to make every historical production cycle fit perfectly.

Validation should investigate whether one common model can reproduce
historically plausible production behaviour across several cycles.

For each complete historical cycle, compare at least:

- observed active-period start
- observed fallowing start
- modelled date reaching 5 kg
- difference between modelled harvest date and observed fallowing date
- date of MAB violation, if any
- modelled mean fish weight at observed fallowing
- fish survival
- biomass
- cumulative feed
- treatment events
- treatment-weighted exposure

Keep calibration and validation conceptually separate.

---

## Software principles

- Use small, testable modules.
- Avoid one large model.py file.
- Use dataclasses/config objects where useful.
- Add type hints.
- Add docstrings to public functions.
- Add automated tests for important biological equations and constraints.
- Keep generated results outside source code.
- Do not overwrite raw data.
- Make model runs reproducible.
- Use deterministic random seeds when stochastic modelling is introduced.

---

## Current architecture

- src/aquaculture_model/: shared biological engine (cohort.py: growth, deaths, splitting, capacity, harvest; growth.py, treatments.py, mortality.py, cycles.py, io.py)
- src/production_strategies/: technology configuration, depth exposure, treatment removal and staged transfer
- src/scenarios/: cycle loop, comparison table, biology → economics file
- src/results/: site-level dataset (the unit of analysis), decision rules, thesis tables and figures
- config/scenarios/strategies.json, staged.json: the seven strategies
- build_site_inputs.py: builds data/sites/ (site_weeks.csv, cycles.csv with site_cages_source, treatment_averages.json) from BarentsWatch, NYTEK, the aquaculture register (MTB) and PreventLice
- docs/Naveide_mathematical_model.docx: current mathematical specification
- src/scenarios/economic_input.py: the only biology → economics interface file
- src/economics/, config/economics/: economic evaluation (separate layer; every parameter needs unit, source and status)
- results/: all generated results (see results/README.md): regression/ (Chapter 5, stage1/simple/regression.R), simulation/ (Chapter 6: runs/ from run_all.py, run_breakeven.py, run_sensitivity.py, run_assumption_sensitivity.py, run_averages_check.py; site_results.csv, tables/ and figures/ from run_results.py), background/ (Chapter 2)

## Mathematical specification (mandatory)

`docs/Naveide_mathematical_model.docx` must always describe the model as
implemented. It is generated by `docs/build_supervisor_model.py`; never edit
the .docx by hand. Any change to equations, parameters, rules, strategies,
harvest or transfer logic must update the build script in the same change and
rebuild with `python docs/build_supervisor_model.py`. Values read from
ModelConfig/JSON update automatically; prose and equations do not.

## Current development priority

Keep shared assumptions explicit, maintain the mathematical specification alongside
code, and test biological and accounting consistency. Do not activate source-table
FCR values without a separate decision. Never fill an economic parameter without a
source and status. Preserve raw data.
