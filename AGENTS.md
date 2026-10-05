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

The first case site is Naveide (site 11611).

The current priority is to develop and validate the conventional open-net
biological baseline before implementing alternative technologies or the
economic model.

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
- Initial smolt weight: 100 g
- Initial fish count: approximately 690,000
- Maximum fish per cage: 200,000
- Maximum density: 25 kg/m3
- Site MAB: 3,120,000 kg
- Weekly time step
- Growth model: TGC
- Baseline TGC: 2.5
- Effective temperature cap in current TGC implementation: 14 C
- FCR baseline: 1.25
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

Treatment-induced mortality will be added later.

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

## Planned architecture

src/aquaculture_model/
    config.py
    biology.py
    growth.py
    mortality.py
    treatments.py
    harvest.py
    constraints.py
    validation.py
    io.py

Later:

    economics.py
    scenarios.py

    technologies/
        open.py
        submerged.py
        semi_closed.py
        closed.py

---

## Immediate development priority

1. Refactor the existing Naveide model without changing its behaviour.
2. Build the historical multi-cycle validation framework.
3. Add automated tests.
4. Produce clear validation tables and figures.
5. Evaluate model deficiencies before adding further biological complexity.