# Cohort, splitting and harvest

Shared by all strategies; code in `src/aquaculture_model/cohort.py` (the cohort is its fish count, mean weight and cages in use), parameters in `ModelConfig`. Equations: Sections 6 and 7 of the [Word specification](../Naveide_mathematical_model.docx).

## Cohort and splitting (decision D2, 2026-11-02)

- One cohort of 400,000 smolts at 150 g in every strategy.
- Conventional and submerged: stocked in 2 cage positions of 200,000 fish (the per-unit limit of akvakulturdriftsforskriften § 47a), split into 4 positions at 3 kg. All 4 positions are paid for the whole cycle. Public check: site MTB / NYTEK positions gives a median of 2.4 positions per 200,000 fish at 5 kg.
- Split timing: the first week whose start-of-week mean is at least 3 kg; moved to the first week with a crowding treatment (thermal, mechanical, freshwater, or an average non-medicinal or synthetic treatment) within the next 2 weeks, so one handling serves both. The strategy's own treatment schedule is used, after any removal.
- All fish fast 4 days in the split week (Brønnbåtveilederen 3.6, median before sorting and treatment); with a treatment in the same week the longer fasting applies, no double fasting.
- Half the fish are moved by well-boat; the cost is 0.95 NOK per kg live moved (economics).
- Zero added mortality: no source gives a number. Limitation: the Aquatraz final report 2022, p. 60, notes "noe forhøyet dødelighet" after moving fish. The split is not a lice treatment, is never removed and is not part of the treatment burden.

## Capacity

Each week the pre-mortality peak biomass (start fish at the end-of-week weight) is checked per cage in use against the density limit (25 kg/m3 open and submerged, 45 kg/m3 semi-closed) and the fish limit (200,000 per position, 400,000 per semi-closed unit), and in total against 3,120 t (Naveide's MAB, used for every site). A breach stops the run without harvest (`capacity_infeasible`).

## Harvest

- The whole cohort is harvested in the first week whose predicted end-of-week mean weight, with harvest fasting for all fish, reaches 5.0 kg live (decision D8). 5.0 kg live = 4.69 kg round, inside the national mean of 4.60-4.94 kg round in 2021-2025 (Fiskeridirektoratet biomass statistics; own calculation).
- Harvest fasting: 50 degree-days (Sjømat Norge 2020, Tiltaksveileder 6.5), days = 50 / weekly temperature, at most 7.
- If the prediction falls short, the week runs without harvest fasting and the decision is repeated next week. The harvested weight is the week's end weight and may exceed 5.0 kg. No upper weight limit, quota or vessel schedule.

## Run horizon

Runs start at the observed stocking week and may continue up to 52 weeks past the last observed week with fish, so every strategy can reach harvest. Extension weeks must be consecutive and covered by the PreventLice profile. They carry no treatments and no lice counts (the site was fallow or held another cohort), which favours strategies that need more of them; their number is reported (`weeks_after_observed_fallowing`). A run that does not harvest within the input ends as `target_not_reached_within_input`, and `run_all.py` lists the cycle in `excluded.csv`.
