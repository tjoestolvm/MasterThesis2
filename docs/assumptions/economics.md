# Economic evaluation

Economics is a separate layer on top of a completed biology run. Equations: section 8 of the [Word specification](../Naveide_mathematical_model.docx).

## Workflow

1. `python run_harvest_comparison.py --site <site> --cycle <N>` writes `outputs/comparisons/<site>/cycle_<N>/economic_input.csv` (physical quantities only) and `run_manifest.json`.
2. `python run_economic_comparison.py --site <site> --cycle <N>` prices that file with `config/economics/*.json` and writes `.../cycle_<N>/economics/`. It refuses to run if the biology run is not `complete` or any parameter is `missing`, and records the hashes of the biology manifest, input file, parameter files and code.

## Metrics

- **Levelised production cost (LCOP), NOK per kg gutted.** Present value of all costs divided by present value of gutted kilograms over one repeating cycle (stocking, production, fallow). Price-free; equals the break-even price; comparable with Fiskeridirektoratet's profitability survey.
- **Equivalent annual value (EAV), MNOK per site-year,** for each salmon price scenario. Converts one cycle's NPV to an annual amount, so different cycle lengths are comparable. Prices are scenarios, not forecasts.

## Parameters

Every value is `{"value", "unit", "source", "status"}` with status `literature`, `data`, `assumption`, `scenario` or `missing`. Non-missing values require a source. The report lists all `assumption` and `scenario` values; `parameters.csv` is the full register.

| File | Parameters |
|---|---|
| `shared.json` | real discount rate, yields, price scenarios, feed price, smolt price, harvest cost and insurance per kg gutted, other operating cost per kg gutted, treatment cost per kg treated by method, transfer cost, nursery fallow, labour per FTE and tonnes per FTE, site cost share per unit, electricity price, MTB price |
| `technologies.json` | site components (feed barge, workboat) and per-cage components per technology, each with investment and economic life; maintenance share, energy per cage-year and extra staffing per technology |
| `sites.json` | fallow weeks per site |

All values are 2024 NOK. Values enter the files only after user approval; the rest stay `missing`.

## Current values (source audit 2026-10-28)

Full source strings are in the JSON files. SNF 07/18 = Bjørndal & Tusvik (2018), *Økonomisk analyse av alternative produksjonsformer innan oppdrett*, SNF-rapport 07/18. CPI = SSB table 03014 (2015=100): 2017 105.5, 2021 116.1, 2022 122.8, 2024 133.6, 2025 137.7.

| Parameter | Value | Source | Status |
|---|---|---|---|
| Discount rate | 7.7% real (sensitivity 4%, 10%) | Mowi Norway Farming pre-tax WACC 10.9% (Annual Report 2023, Note 8) less 3% inflation | assumption |
| Live-to-gutted yield; live per round | 0.833; 1.067 | NS 9417:2023 (Lønnsomhetsundersøkelse 2024, pp. 76-77) | literature |
| Feed price | 19.73 NOK/kg | Lønnsomhetsundersøkelse 2024, Table C.5.3 | data |
| Smolt price | 26 NOK per 150 g smolt | Nøkkeltall 2024, Tabell 21, small-smolt counties (by county, not size) | assumption |
| Harvest incl. freight; insurance | 5.25; 0.29 NOK/kg gutted | Lønnsomhetsundersøkelse 2024, Table E.1.6, × 1.125 | data |
| Other operating | 8.56 NOK/kg gutted | 'Annet' 2022 (Lønnsomhetsundersøkelse 2022, Table C.4.6) × CPI × 1.125, plus production fee 0.935 | data |
| Treatment | 0.40 / 0.28 / 0.54 / 1.45 / 0.40 NOK per kg treated (thermal, mechanical, H2O2, freshwater, medicinal) | Walde et al. (2023), Table 2 (from Iversen et al. 2017), × CPI; lower bound, maintenance excluded | literature |
| Labour | 1,070,965 NOK per FTE; 288 t round per FTE | Lønnsomhetsundersøkelse 2024, Table C.4.5 and p. 17 | data |
| Electricity | 1.15 NOK/kWh | SSB 09364 energy 52.6 øre + RME grid rent 47.4 øre + electricity tax 14.7 øre (2024) | data |
| MTB price | 262,000 NOK/t (2024 NOK) | 2026 fixed price 270,000 (regjeringen.no, 10 Sep 2026) × 133.6/137.7 | data |
| Transfer | 0.95 NOK per kg live moved | Nofima 24/2017, Table 8 well-boat hire (proxy) × CPI | literature |
| Fallow; nursery fallow | 10 weeks; 2 weeks | Mattilsynet driftsplaner median; Lerøy Vest green-licence reports 2018/2020 | assumption / data |
| Site share per unit | 1/3 | SNF 07/18 sites hold 2,665-3,674 t (range 0.27-0.41) | assumption |
| Feed barge; small workboat; large workboat share | 25.3; 0.57; 0.63 MNOK per site, 10 yr | SNF 07/18, Tabell 2 × CPI (large boat 3.0 MNOK shared by six sites) | literature |
| Conventional cage | ring and mooring 2.85 (8 yr), net 0.62 (3 yr), equipment 0.33 (3 yr) MNOK | 3.0 MNOK (2017) per 160 m cage, split as SNF 07/18, Tabell 2 × CPI | assumption |
| Maintenance | 5% of investment per year (all technologies) | SNF 07/18, Tabell 3 | literature |
| Submerged extra | 1.27 MNOK per cage, 10 yr | Snorkel-cage figure, Nofima 24/2017 p. 18 × CPI; no published cost for submerged pens (p. 19); lower bound | assumption |
| Semi-closed unit | 57.54 MNOK, 15 yr, no residual value | Aquatraz: Aunsmo & Aunsmo (FHF 2022, slide 7), final report 2022 pp. 67-68; 2021 NOK × CPI; excludes mooring | literature |
| Semi-closed mooring; net | 2.85 MNOK (8 yr); 0.62 MNOK (3 yr) | As the conventional cage (Aquatraz uses standard frame moorings; the net wears out before the unit) | assumption |
| Semi-closed energy; extra staff | 459,900 kWh per year; +1 FTE per site, 1/3 per unit | Aquatraz C2 specification 45-60 kW; SNF 07/18, Tabell 5 | assumption / literature |
| Red-area capacity cut | 6% (PO3, Naveide); 0 elsewhere | Regjeringen 19 Jun 2026; produksjonsområdeforskriften §§ 14-15. Lower bound: the accumulated cut is 16.94% in PO3 and PO4 | assumption |

## Modelling choices

- Variable costs scale with biology output: feed kg, smolts stocked, treated cages (weekly coverage × the active stage's cage count; one treatment per treatment week, method-independent cost), gutted harvest, and other operating costs per kg gutted.
- Labour, maintenance and capital accrue in every week of the cycle, including fallow; energy only in production weeks (pumps and air supply run only while fish are in the sea). Each infrastructure component has its own investment and economic life (annuity, no salvage value), paid as an equivalent weekly series.
- Submerged cages carry the conventional per-cage components plus their own extra investment. Extra staffing is counted once per distinct technology at a site.
- Staged production uses two sea sites (each must fallow after its own cycle, akvakulturdriftsforskriften § 40). The nursery site (semi-closed unit, site components, staffing) is charged from stocking through its fallow after transfer; the grow-out site from transfer through harvest and fallow. Between cohorts the nursery serves other grow-out sites. Output per year and EAV are per grow-out site-year (cycle = grow-out occupancy). This credits a shorter sea phase only if grow-out sites, not nursery sites, are the scarce resource.
- Red production areas (2026: PO3, so Naveide): 6% of capacity is cut but may be used in units meeting produksjonsområdeforskriften § 15. Biomass in qualifying units (semi-closed, by assumption) up to 6% of the site MAB carries no MTB charge.
- Unntaksvekst (§ 12) is reported as eligibility only: ≤ 1 medicinal and ≤ 6 non-medicinal treatments per cohort, and adult female lice < 0.1 in weeks 13–39 (with the regulation's tolerance). Lice proxy: observed counts for open cages, × s for submerged, 0 for semi-closed. Unresolved treatment methods count as medicinal, and each treatment week counts as one treatment, which overcounts multi-week in-feed courses (conservative). No value is attached: the fixed price for the extra capacity equals the MTB price used.
- Licensed capacity (MTB) is an opportunity cost: standing biomass in production weeks × MTB price × discount rate (a perpetual licence costs its forgone return). MTB is capped per holder and production area (akvakulturdriftsforskriften § 47), so fallow weeks free MTB for the holder's other sites. Fish in sea-based closed and nursery units count; land-based fish would not.
- MTB productivity (`live_t_per_mtb_tonne_year`) = live harvest ÷ tonne-years of standing biomass. National check: 1,648,750 t sold / 947,943 t MTB = 1.74 in 2024 (Fiskeridirektoratet, Nøkkeltall 2024).
- Unharvested scenarios have no LCOP or EAV.

## Sensitivity

`config/economics/sensitivity.json` defines one-at-a-time cases, run after every base calculation: discount rate 4% and 10%, semi-closed maintenance 5%, semi-closed with 6 cages, submerged extra investment 3.3 MNOK per cage (Atlantis application +2.6 MNOK, 2017, × CPI). Cage overrides change only the economics; biology is unaffected because density is not binding, and treated cages scale proportionally. Outputs: `sensitivity.csv`, `sensitivity.png` and a report table.

## Limitations

- Identical repeating cycles are assumed. Zone-coordinated fallowing may prevent a shorter cycle from adding production.
- One discount rate, yield factor and price apply to all strategies. Product-quality or price-premium differences are not modelled.
- Operational biology runs may extend up to 52 weeks past observed fallowing so that every strategy reaches harvest. Extension weeks are treatment-free (see [harvesting](harvesting.md)), which favours slower strategies slightly.
