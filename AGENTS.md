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

The first case site is Naveide (site 11611). Kåholmen (12348) is the first
out-of-sample test site; comparison sites are declared in config/sites.json.

The current priority is a focused biological comparison of conventional,
submerged, semi-closed and semi-closed-to-open strategies, followed by an
economic comparison (levelised production cost per kg gutted and equivalent
annual value under price scenarios; decided 2026-10-05). Economics is a separate
layer that reads the biology output file and never changes biology. Historical fallowing checks are plausibility checks, not
independent validation.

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

## Current Naveide baseline assumptions

- Site: Naveide 11611
- Production system: conventional open-net cage
- Number of cages: 8
- Cage volume: approximately 60,806 m3
- Initial smolt weight: 150 g
- Initial fish count: approximately 690,000
- Maximum fish per cage: 200,000
- Maximum density: 25 kg/m3
- Site MAB: 3,120,000 kg
- Weekly time step
- Growth model: Skretting 2012 table (user-selected 5 October 2026)
- TGC 2.5 / 14 C retained ONLY as treatment-recovery reference
- Current comparison overrides: 600,000 fish / six growout cages
- Operational harvest: whole cohort at fasting-adjusted weekly mean >= 5 kg; three fasting days, no upper weight cutoff or cage slots
- Boundary holding is explicit and audited; see docs/SKRETTING_GROWTH.md
- Shared FCR: 1.25, provisional; source-table FCR columns remain inactive
- Harvest target: 5.0 kg mean fish weight
- Disease effects are currently excluded

These are current modelling assumptions and may later be revised.
Do not change them without explicitly documenting the change.

---

## Treatments

Historical treatments are exogenous inputs during historical replay.

Treatment effects should account for treatment coverage.

If k out of C active cages are treated:

coverage = k / C

If the source says "whole site":

coverage = 1

If the source says "parts of site":

coverage must remain an explicit uncertain/configurable parameter.

Multiple treatment methods reported in the same week must not automatically
be assumed to apply to different cages. Avoid double counting exposure.

Current treatment model includes:

- fasting/feed withdrawal around treatment
- temporary post-treatment growth penalty
- treatment-specific delta TGC

Method-specific treatment mortality is implemented; see docs/TREATMENT_MORTALITY.md.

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

- src/aquaculture_model/: shared biological engine, constraints, harvest, data and validation
- src/production_strategies/: technology configuration, exposure and staged transfer
- src/scenarios/: common simulation and comparison reports
- config/scenarios/: explicit comparison assumptions
- docs/Naveide_mathematical_model.docx: current mathematical specification
- config/sites.json: comparison sites (data files, setup, provenance)
- src/scenarios/economic_input.py: the only biology → economics interface file
- src/economics/, config/economics/: economic evaluation (separate layer; every parameter needs unit, source and status)
- outputs/comparisons/<site>/cycle_<N>/: current focused results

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
