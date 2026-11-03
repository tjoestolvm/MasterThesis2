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
- All surviving fish are moved by well-boat straight into the 4 grow-out positions (no separate split), zero added mortality (as for splitting; no source gives a number). Well-boat cost 0.95 NOK per kg live moved.
- From the next week the grow-out uses its own strategy's depth band, background mortality, units, capacity limits and treatment rule, and harvests at 5.0 kg. The grow-out schedule is that strategy's schedule for the whole cycle cut at the transfer; for a submerged grow-out, R is computed over all observed weeks of the cycle and the kept weeks are numbered from stocking.
- The last nursery week's post-treatment growth loss would carry into the first grow-out week; it is zero because the nursery keeps no treatments.
- Transfer is not harvest and earns no revenue.

## Economics

The cohort uses two sites. The nursery site (unit, its share of site components and extra staff) is charged from stocking through a nursery fallow of 4 weeks (D4: Mattilsynet 2020 guideline, at least one month after cleaning and disinfection; documented lower limit 2 weeks, Lerøy Tubmerd reports). Its remaining time is assumed to serve other cohorts. The grow-out site is charged from transfer through harvest and the 10-week fallow, and the cohort repeats when the grow-out site is free, so output per year and EAV are per year of grow-out occupancy. Preventive lice cost applies to the share of biomass gain made after transfer.
