# Semi-closed nursery, then open net or submerged cage

Code: `src/production_strategies/staged.py`; settings in `config/scenarios/staged.json`. Specification: Section 8.3 of the [Word specification](../Naveide_mathematical_model.docx).

## Strategies (decision D3, 2026-11-02)

Four staged strategies in a 2 x 2 design, with equal standing:

| ID | Label | Grow-out | Transfer weight |
|---|---|---|---|
| `sc_1kg_open` | SC 1 kg → Open | Open net (conventional) | 1 kg |
| `sc_2kg_open` | SC 2 kg → Open | Open net (conventional) | 2 kg |
| `sc_1kg_submerged` | SC 1 kg → Sub | Submerged cage | 1 kg |
| `sc_2kg_submerged` | SC 2 kg → Sub | Submerged cage | 2 kg |

## Rules

- Nursery: the semi-closed unit of `semi_closed.md` with the whole cohort of 400,000 fish (35 m temperature, 2% background mortality, no treatments).
- Transfer: at the end of the first week whose predicted mean weight, with 3 days of transfer fasting for all fish, reaches the transfer weight. Same decision rule as the harvest; no repeated fasting while waiting.
- All surviving fish are moved by well-boat straight into the 4 grow-out positions (no separate split), zero added mortality (as for splitting; no source gives a number). Well-boat cost 0.98 NOK per kg live moved.
- From the next week the grow-out uses its own strategy's depth band, background mortality, units, capacity limits and treatment rule, and harvests at 5.0 kg. The grow-out schedule is that strategy's schedule for the whole cycle cut at the transfer; for a submerged grow-out, R is computed over all observed weeks of the cycle and the kept weeks are numbered from stocking.
- Lice-free period after the transfer (decision 2026-11-05): the transferred fish carry no lice, so treatment records are removed from the grow-out weeks that end before one generation of female salmon lice has developed at the grow-out's depth temperature. Development per week is 7 r(T) / 5 generations with r(T) = 0.000485 T² + 0.008667 T + 0.00375 stages per day (Hamre et al. 2019, Table 3, females; one generation 68 days at 6 °C, 36 at 10 °C, 21 at 15 °C; Stien et al. 2005 agree). One generation is the biological lower bound and conservative for the staged strategies: in the conventional cycles the first reported treatment comes a median 2.6 generations after stocking. For a submerged grow-out the period applies to the weeks kept by the removal rule. `ModelConfig.transfer_lice_free_generations`, reported as `treatment_weeks_quarantined`.
- No treatment effect carries over: the nursery has no treatments, and the grow-out weeks start with no previous-week growth loss.
- Transfer is not harvest and earns no revenue.

## Economics

The nursery unit stands at the grow-out site and shares its feed barge and workboats: the cohort's share of these site components is charged once, from stocking through the site's fallow, also while the nursery is idle (decision 2026-11-05; before, each unit carried the share and the 4-week overlap was charged twice). The nursery unit (capital, maintenance, extra staff) is charged from stocking through a nursery fallow of 4 weeks (D4: Mattilsynet 2020 guideline, at least one month after cleaning and disinfection; documented lower limit 2 weeks, Lerøy Tubmerd reports). Its remaining time is assumed to serve other cohorts. The grow-out site is charged from transfer through harvest and the 10-week fallow, and the cohort repeats when the grow-out site is free, so output per year and EAV are per year of grow-out occupancy. Preventive lice cost applies to the share of biomass gain made after transfer.
