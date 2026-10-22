# Kombo Uten Lisens-fcr fast

Kombo 4 uten lisenskostnad (MTB) og med fast FCR 1,25. Se [ENDRINGER_FRA_KOMBO_4.md](ENDRINGER_FRA_KOMBO_4.md). Resten av denne filen beskriver kombo 4.

# Site-specific salmon production model

The thesis analysis has three stages. **Stage 1** ([stage1/](stage1/README.md)) is the national regression of lice-related burden under conventional farming on public site characteristics. **Stage 2** (this folder's `src/`, `config/` and `run_*.py`) is the simulation of production and cost by technology at selected sites. **Stage 3** (planned) links the two.

Current growth engine: **Skretting 2012 weight-by-temperature table**, publicly reproduced by Havbrukslare (NMBU). All technologies use the same engine. TGC remains only as a reference for converting treatment recovery penalties.

## Current analysis

Run `python run_harvest_comparison.py --site naveide --cycle 5` (or `--site kaholmen --cycle 4`/`5`).
Open [Naveide cycle 5](outputs/comparisons/naveide/cycle_5/REPORT.md), [Kåholmen cycle 4](outputs/comparisons/kaholmen/cycle_4/REPORT.md) or [Kåholmen cycle 5](outputs/comparisons/kaholmen/cycle_5/REPORT.md).
Sites are declared in `config/sites.json` (locality ID, Lusedata export, PreventLice profile, setup and provenance). Kåholmen uses the same comparison setup as Naveide with its registered 3,900 t MAB; PreventLice covers 2020-2025, so only cycles inside that period can be compared.
The run overwrites two tables and three charts, with full audit CSVs in `details/`. Check `run_manifest.json` for completion and input hashes.

Common cohort: 600,000 fish at 150 g, six growout cages. Conventional uses 1-15 m temperatures; submerged uses 15-30 m and removes alternate eligible treatment weeks; semi-closed uses 35 m and removes eligible lice treatments; semi-closed-to-open transfers at 1 kg from one additional nursery to the six open cages. Scenarios are configured in `config/scenarios/` and are shared by all sites.

Shared harvest rule: whole-cohort collection at the first fasting-adjusted weekly mean reaching 5 kg, three fasting days for the entire cohort, MAB 3,120 t. Weekly overshoot is retained. No upper-weight cutoff or vessel schedule is imposed. Failures retain fish rather than counting them as harvested. Equal fish numbers do not imply equal investment or facility use. Costs are not modelled.

## kombo 4: capex per technology, economic lives and discount rate (all eight site-cycles)

kombo 4 builds on kombo 3 and runs all eight site-cycles of kombo 2 again. Summary in Norwegian: [ENDRINGER_FRA_KOMBO_3.md](ENDRINGER_FRA_KOMBO_3.md).

1. **Economic skeleton.** For every admissible rule, `src/economics/skeleton.py` stores what does not depend on prices, lives or the discount rate: weekly variable costs at base prices, kg gutted, chargeable standing biomass and, per site, the plant and the weeks it is occupied and in production. `skeleton.price` rebuilds the ledger from it; `tests/test_skeleton.py` checks that it equals `cashflows.ledger` exactly, also for another discount rate, other lives and investments, and `policy_grid.price` refuses a rule where the two differ.
2. **Report controls.** One slider per cost factor (50-150 %), now with capex separately for open cages, submerged cages, semi-closed units and the site (feed barge and workboat); maintenance is a share of investment and follows both the technology's capex and the maintenance-and-energy slider. A table sets the economic life of every investment component, and a dropdown sets the real discount rate. The page rebuilds every rule's ledger in the browser (the same equations as `skeleton.py`) and re-selects the optimal rule.
3. **Monte Carlo** draws the 13 cost factors (capex per technology included) at the base discount rate and lives.
4. **Editable lice-treatment plan.** The report shows every input week per strategy (and per phase for staged strategies) as a grid: green without treatment, red with treatment. Clicking a week adds, changes or removes a treatment (type and scope). Treatments change the biology (fasting, growth loss, mortality), so the plan is downloaded as JSON and simulated again: `python run_optimisation.py --treatments <plan>.json` writes `outputs/optimisation/<site>/cycle_<N>_<plan name>/`, which the report lists as a scenario. Overrides are written into the same report fields the biology reads (`src/optimisation/treatment_plan.py`), after each strategy's own rule.

5. **Stage 1 report.** `python run_stage1_report.py` re-estimates the stage 1 regression from `stage1/data/processed` with the unchanged `stage1/src/analysis/stage1_model.py` and writes `outputs/economics/stage1_report.html`: data and sample, the model formula with the estimated coefficients, rate ratios, low/high effects, robustness checks, a calculator that applies the formula to any site, and observed against predicted treatment weeks at the case sites. Needs `statsmodels` (`stage1/requirements.txt`).

## kombo 3: lice treatments, cost sliders and Monte Carlo (Naveide cycle 5)

kombo 3 builds on kombo 2 and is run for Naveide cycle 5 only (`runs` in `config/optimisation.json`). Summary in Norwegian: [ENDRINGER_FRA_KOMBO_2.md](ENDRINGER_FRA_KOMBO_2.md).

1. **Lice treatments in the report.** For the optimal rule of each strategy: a chart of every treatment week by type and share of the site treated, a table of how each strategy's schedule is derived from the reported one (open as reported, submerged keeps R^0.5 of lice episodes, semi-closed removes them), and a table of the treatment types with fasting days, post-treatment TGC loss, excess mortality (Walde et al. 2023), cost and counts.
2. **Cost sliders.** One slider per cost category (feed, smolts, treatments, harvest, other operating, labour, capital, maintenance and energy, licence, transfer), 50-150 % of base. The page re-selects the optimal rule and recomputes EAV, LCOP, break-even and all cost tables at once. Each category's present value per rule is stored in the grid (`pv_<category>`), and a category scales linearly with its unit costs, so no simulation is repeated. `report_data.json` therefore holds details for every admissible rule.
3. **Monte Carlo over costs.** `python run_monte_carlo.py` (also run at the end of `run_optimisation.py`) draws all categories independently, uniform within 50-150 % (`cost_uncertainty` in `config/optimisation.json`; multipliers are bounded at zero, so no cost can be negative), 10,000 draws. It reports, per price and strategy, the EAV distribution for the rule chosen at base costs and for the best rule per draw, the probability of a loss, how often the base rule stays optimal and how often each strategy is best (`monte_carlo.json`, `monte_carlo_draws.csv`).

Biology, harvested kilos and the salmon price are not drawn. Open questions are in `docs/DISKUSJON_AKSEL_TJOSTOLV.md` (item 15).

## kombo 2: EAV optimisation of the harvest and transfer rule

kombo 2 builds on Kombo (2026-10-15) with three changes (summary in Norwegian: [ENDRINGER_FRA_KOMBO.md](ENDRINGER_FRA_KOMBO.md)):

1. **Growth and feed.** Skretting (2018) as reproduced in Føsund & Strandkleiv (2021), Appendix B (`data/growth/skretting_fosund2021_sgr.csv`, 100-5500 g, 5-15 C), with its weight-dependent FCR (0.81-1.35) applied at the mid-week mean weight (`fcr_source="table"` in `ModelConfig`). Outside the table the boundary values are held and audited. The 2012 table and constant FCR 1.25 remain available and are used by the legacy regression tests.
2. **Optimisation.** `python run_optimisation.py` simulates and prices every rule on the grid in `config/optimisation.json` (harvest weight 3.0-5.5 kg for every strategy, capped at the top of the growth table; transfer weight 300-2500 g for the staged strategies) and selects the rule with the highest EAV at each price on the price grid. The rule is a weight rule, not a date. Output: `outputs/optimisation/<site>/cycle_<N>/`.
3. **Report.** `python run_economic_report.py` writes `outputs/economics/economic_report.html`: optimal rule per strategy, the EAV landscape over all rules, weight/biomass/cumulative-cost charts, costs, break-even, biological and economic FCR, and time per phase, with location and price filters.

Prices are fixed per kg gutted; Monte Carlo is planned. Open modelling questions are in `docs/DISKUSJON_AKSEL_TJOSTOLV.md` (items 11-15). The Word specification has not been rebuilt for these changes.

## Kombo: post-smolt strategies and HTML economic report

This folder is a copy of Tjøstolv's model (2026-10-15) with Aksel's post-smolt strategies added: semi-closed nursery followed by open **or submerged** grow-out, at 700, 1,000, 1,500 and 2,000 g transfer weight (`config/scenarios/semi_closed_to_*.json`, `src/production_strategies/staged.py`). The four original strategies give identical results to Tjøstolv's runs. The Word specification has not been rebuilt for the new strategies.

After the biology and economics runs, `python run_economic_report.py` writes `outputs/economics/economic_report.html`: one page with location/cycle and salmon-price filters, weight, site-biomass and cumulative-cost charts, cost/revenue/profit summary, detailed cost table (NOK/kg with full cost) and time per phase. Hestholmen and Grasholman have no runs: their PreventLice profiles do not cover every strategy's depth band.

## Economic comparison

Run `python run_economic_comparison.py --site <site> --cycle <N>` after the biology run. It reads only `economic_input.csv` and the run manifest, and reports levelised production cost per kg gutted and equivalent annual value under price scenarios. Parameters live in `config/economics/` and are all still `missing`. See [economic assumptions](docs/assumptions/economics.md).

## Equations and assumptions

- [Current mathematical model with editable Word equations](docs/Naveide_mathematical_model.docx). Rebuild: `python docs/build_supervisor_model.py`.
- [Growth equations and source](docs/SKRETTING_GROWTH.md).
- [Treatment mortality](docs/TREATMENT_MORTALITY.md).
- [Technology assumptions](docs/assumptions/).

The table spans 30-5250 g and 1-20 C. Bilinear interpolation and seven daily percentage updates form each weekly step. Boundary holding is audited; `--table-boundaries error` rejects unsupported lookups. Source FCR columns are unused: configured FCR remains 1.25 as a provisional shared assumption pending verification of table FCR definitions and values. Treatment recovery is an explicit conversion assumption. Other biological coefficients and management rules are unchanged.

Full-cycle semi-closed background mortality is 2% over a 78-week reference; conventional/submerged use 10%. Retained treatment mortality is additional. Actual losses depend on production duration. These references do not guarantee identical realised losses at different harvest dates.

## Structure and verification

`src/aquaculture_model/` contains shared biology, constraints, harvest and validation; `src/production_strategies/` contains technology exposure and staged transfer; `src/scenarios/` runs and reports comparisons. Raw inputs are preserved under `data/`.

```powershell
python -m pip install -r requirements.txt
python run_harvest_comparison.py --cycle 5
python -m pytest -q
```

Optional diagnostics can be regenerated with `run_model.py`, `run_localities.py`, `run_growth_plausibility.py`, or `run_strategy_comparison.py`; all use the current engine. Historical defaults remain 690,000 fish/eight cages/150 g, separate from the comparison override. Unharvested historical replay continues to observed fallowing and records breaches; it is not a harvest plan.

No observed cohort weights, stocking counts or biomass series are available. Fallowing agreement is a plausibility check, not independent validation or a profitability ranking. Missing inputs, stocking uncertainty, treatment-recovery mapping and boundary assumptions remain limitations.

See [the documentation index](docs/README.md) for current specifications, evidence and historical copies.

## Endring 20.10.2026: uavklarte behandlinger og semi-lukket

- **Uavklart metode regnes som mekanisk.** En behandling der metoden ikke kan bestemmes, regnes som mekanisk avlusing med fasting, redusert vekst og dødelighet som mekanisk. Det gjelder ukjent eller manglende metode, for eksempel «annen behandling» eller flere tiltak enn oppgitte metoder. Det gjelder også badebehandling der midlet ikke kan bestemmes (dødelighet som mekanisk). Før fikk slike uker ingen fasting, ingen redusert vekst og ingen dødelighet. Hendelsen merkes (`assumed_mechanical`, grunnen står i `mortality_unresolved_reason`), og rapporten skriver «Metode ikke avklart i rapporteringen: regnet som mekanisk» for uka. Nedsenkbar kan nå også redusere disse ukene, siden de regnes som avlusing.
- **Semi-lukket har aldri lusebehandling.** Den lukkede enheten fjerner alle behandlinger, også ferskvann, behandlinger med mulig AGD-indikasjon og uavklarte. Før beholdt den behandlinger som ikke sikkert var mot lus (for eksempel én uke i Kåholmen syklus 4). Det gjelder også fase 1 i to-fase-strategiene.
- **Ukjent omfang regnes som deler av lokaliteten (50 %).** Står det ikke hvor mye av lokaliteten som ble behandlet, brukes `partial_site_coverage` (50 %) i stedet for 0 %. Hendelsen merkes (`assumed_coverage`), og rapporten skriver «Omfang ikke oppgitt: regnet som deler av lokaliteten (50 %)».
- **Fôrbehandling er en egen type.** Legemiddel i fôret (for eksempel emamektinbenzoat) gir ingen fasting, ingen redusert vekst og ingen ekstra dødelighet, men vanlig behandlingskostnad. Den regnes som lusebehandling: semi-lukket fjerner den, og nedsenkbar reduserer den som andre avlusinger. Før ble den regnet som «uavklart». Bare behandlinger der metoden faktisk ikke er oppgitt eller ikke kan bestemmes, regnes som mekaniske.
- Koden: `src/aquaculture_model/treatments.py`, `biology.py`, `src/production_strategies/submerged.py` (`remove_all`), `semi_closed.py`. Testene er oppdatert. Resultatene er kjørt på nytt.

## Endring 21.10.2026: redusert vekst etter behandling som fast faktor på Skretting-raten

- Uka etter en behandling vokser den behandlede delen med Skrettings daglige vekstrate ganget med en fast faktor (2,5 + ΔTGC) / 2,5: 0,834 for termisk (16,6 % lavere rate), 0,842 for mekanisk (15,8 %) og 0,854 for ferskvann og bad (14,6 %). Fôrbehandling har ingen reduksjon. Før ble samme andel regnet med TGC-formelen ved fiskens vekt og temperatur (tak 14 °C), som ga 0,828–0,853.
- TGC-formelen og temperaturtaket på 14 °C brukes ikke lenger i vekstmodellen. Prosentene bygger fortsatt på Walde mfl. (2022), siden Skretting-tabellen ikke har data om behandlinger.
- Testet på alle 8 syklusene og alle strategiene: ingen endring i slakteuke, LCOP endres med under 0,01 kr/kg, og optimal regel er lik.
- Koden: `src/aquaculture_model/growth.py` (`recovery_rate_factor`), `table_growth.py` (`rate_factor`). Testene er oppdatert.

## Endring 22.10.2026: grunndødelighet fra Oliveira mfl. (2021), flat

- **Nivå:** 4,8 døde per 1 000 fisk per måned (snitt for norsk lakseoppdrett 2014–2019, Oliveira mfl. 2021), som gir **8,3 % over 78 uker**. Før 10 % uten kilde.
- **Form:** flat ukerisiko gjennom syklusen, som grunndødeligheten hos Walde mfl. (2023). Før U-formet (høyere rett etter utsett og mot slakt). U-formen finnes fortsatt som valg (`mortality_profile = "smooth_u"`).
- **Semi-lukket** har fortsatt 2 % over 78 uker, nå også flat.
- Samme oppsett som Tjøstolv la inn i `main` 22.10 (commit 42634f8). Merk: 4,8 er snittet over alle måneder, også måneder med behandling, så noe av behandlingsdødeligheten telles to ganger sammen med Walde-dødeligheten (snitt uten ikke-medikamentell behandling: 4,48).
- Koden: `config.py`. Testene er oppdatert. Resultatene er kjørt på nytt.

## Endring 22.10.2026: parametere for lusebehandling fra Walde mfl. (2023)

- **Vekstreduksjon uka etter behandling:** ΔTGC fra Walde mfl. (2023, tabell 2), målt som absolutt endring i TGC de sju døgnene etter behandling mot TGC 2,8: termisk −0,956, mekanisk −0,923, ferskvann −0,884, bad med hydrogenperoksid −0,567, bad med legemiddel −0,369. Bad der midlet ikke kan bestemmes, får legemiddelverdien. Skrettings daglige rate ganges med (2,8 + ΔTGC)/2,8: 0,659 (termisk), 0,670 (mekanisk), 0,684 (ferskvann), 0,798 (hydrogenperoksid) og 0,868 (legemiddel). Behandlet fisk mister altså rundt en tredjedel av ukens vekst etter termisk, mekanisk og ferskvann.
- **Før:** −0,415 / −0,395 / −0,365 mot TGC 2,5 (Walde mfl. 2022). Dette var regresjonskontraster mot legemiddelbad, ikke absolutte effekter, og ga om lag halvparten av vekttapet.
- **Fasting før behandling:** 5 døgn for alle metoder (Walde mfl. 2023, snitt 5,6 i dataene). Før 4 døgn uten kilde. Fôrbehandling har fortsatt 0.
- **Dødeligheten etter behandling** var allerede fra Walde mfl. (2023, tabell 2) og er uendret. Reglene for uavklarte behandlinger fra 20.10 gjelder fortsatt (uavklart metode som mekanisk; bad med ukjent middel får vekstreduksjon som legemiddelbad og dødelighet som mekanisk).
- Samme verdier som Tjøstolv la inn i `main` 22.10 (commit c0426bd). Koden: `config.py`, `treatments.py` (vekstreduksjon etter badmiddel), `run_economic_report.py` og `run_parameter_report.py`. Testene leser verdiene fra konfigurasjonen. Resultatene er kjørt på nytt.
