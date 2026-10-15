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
| `shared.json` | real discount rate, live-to-gutted yield, price scenarios, feed price, smolt price, harvest cost and insurance per kg gutted, other operating cost per kg gutted, treatment cost per treated cage, site staffing (FTE) and cost per FTE, electricity price, MTB price |
| `technologies.json` | site components (feed barge, workboat) and per-cage components per technology, each with investment and economic life; maintenance share, energy per cage-year and extra staffing per technology |
| `sites.json` | fallow weeks per site |

All values are 2024 NOK, except the MTB price (2026). Values enter the files only after user approval; the rest stay `missing`.

## Approved so far (2026-10-05)

| Parameter | Value | Status |
|---|---|---|
| Live-to-gutted yield | 0.833 (NS 9417:2023) | literature |
| Price scenarios | 75, 100, 125 NOK/kg gutted | scenario |
| Feed price | 19.73 NOK/kg (Fiskeridirektoratet 2024) | data |
| Smolt price | 26 NOK per 150 g smolt (small-smolt county proxy) | assumption |
| Harvest, slaughter and freight | 5.25 NOK/kg gutted (Fiskeridirektoratet 2024) | data |
| Insurance | 0.29 NOK/kg gutted (Fiskeridirektoratet 2024) | data |
| Treatment | 100,000 NOK per treated cage per treatment week (user/supervisor estimate) | assumption |
| Labour cost | 1,070,965 NOK per FTE (Fiskeridirektoratet 2024) | data |
| Submerged extra investment | 1 MNOK per cage, 10 years (Nofima 24/2017) | assumption |
| Discount rate | 7% real (sensitivity 4%, 10%) | assumption |
| Other operating costs | 14.78 NOK/kg gutted (Fiskeridirektoratet 2024: other + production fee) | data |
| Fallow | 10 weeks, all sites (Mattilsynet driftsplaner median 9.75 weeks; user decision 2026-10-06) | assumption |
| Site staffing | 6 FTE; +1 for semi-closed | assumption / literature |
| Conventional cage | ring and mooring 2.85 MNOK (8 yr), net 0.62 (3 yr), equipment 0.33 (3 yr), 2017 values × CPI 1.268 | assumption |
| Feed barge / workboat | 25.4 MNOK / 0.57 MNOK per site, 10 yr | literature |
| Maintenance | 5% of investment per year (conventional, submerged, site items) | literature |
| Semi-closed cage | 58.3 MNOK incl. mooring, 15 yr; 3 cages | assumption |
| Semi-closed pumping | 459,900 kWh per cage-year, production weeks only | assumption |
| Energy, conventional and submerged | 0 (omitted; no air-supply data) | assumption |
| Semi-closed maintenance | 2% of investment (sensitivity 5%) (user-confirmed 2026-10-06) | assumption |
| Electricity | 0.85 NOK/kWh incl. grid and tax (user-confirmed 2026-10-06) | assumption |
| Red-area capacity cut | 6% of site MAB at Naveide (PO3 red, 2026); 0 elsewhere. Semi-closed assumed to meet § 15 (user decision 2026-10-07) | assumption |
| Transfer, phase 1 to 2 | 100,000 NOK per transfer, fixed; booked at the end of the last nursery week; no transfer mortality (user decision 2026-10-15) | assumption |
| MTB price | 270,000 NOK/t, 2026 fixed price for growth (regjeringen.no, 10 Sep 2026); charged at 7%/yr on average standing biomass (user decision 2026-10-07) | data |

## Modelling choices

- Variable costs scale with biology output: feed kg, smolts stocked, treated cages (weekly coverage × the active stage's cage count; one treatment per treatment week, method-independent cost), gutted harvest, and other operating costs per kg gutted.
- Labour, maintenance and capital accrue in every week of the cycle, including fallow; energy only in production weeks (pumps and air supply run only while fish are in the sea). Each infrastructure component has its own investment and economic life (annuity, no salvage value), paid as an equivalent weekly series.
- Submerged cages carry the conventional per-cage components plus their own extra investment. Extra staffing is counted once per distinct technology at a site.
- Staged production uses two sea sites (each must fallow after its own cycle, akvakulturdriftsforskriften § 40). The nursery site (semi-closed unit, site components, staffing) is charged from stocking through its fallow after transfer; the grow-out site from transfer through harvest and fallow. Between cohorts the nursery serves other grow-out sites. Output per year and EAV use the whole cohort, from stocking through the grow-out site's fallow (nursery + grow-out + fallow weeks), the same basis as single-site strategies. (Kombo used the grow-out occupancy alone; that treated nursery time as free and pushed the optimum to maximal transfer and minimal harvest weight.)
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
