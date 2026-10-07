# One-cycle economic model

`python run_economic_comparison.py` evaluates only the complete cycle whose
observed fallowing starts in 2024 (cycle 5 in the current input). It reruns the
operational biology for that cycle and writes `outputs/economics/naveide/`.
Open `economic_report.html` for formatted comparison and cost tables;
`economic_comparison.csv` and `cost_breakdown.csv` are retained for analysis.
The HTML report also plots weekly mean fish weight by strategy and marks
weekly harvests on a second axis in tonnes.

## Cost basis

All input values are in 2024 NOK and are configured in `config/economics.json`.
The cost breakdown and salmon-price scenarios are exported separately.

- Smolt is purchased once at 100 g: number stocked × NOK 25.01. This is the
  costing weight only; the biological setup remains at its current 150 g.
- Feed: simulated feed kg × NOK 19.73/kg.
- Labour, insurance, slaughter including freight, and other operations are
  charged on harvested live round-weight kg at NOK 3.72, 0.26, 4.67, and
  20.22/kg respectively.
- Treatment: NOK 100,000 per treated-cage equivalent. Explicit cage counts are
  used where reported; "parts of locality" uses the biology model's 50% coverage
  assumption. A missing/unknown treatment scope stops the costing run rather
  than silently assigning zero cost. Treatments removed by a strategy are not
  charged.
- Transfer: NOK 100,000 per successful staged transfer event, charged once on
  the transfer date. This is not added to the slaughter freight already priced
  per harvested kg.
- Semi-closed operating premium: NOK 1 per kg of simulated biomass growth in
  the semi-closed nursery phase only.
- Capex per cage: open NOK 3m, submerged NOK 10m, semi-closed NOK 60m.
  Straight-line cycle allocation is investment × days assigned to that
  technology ÷ (365.25 × 30 years). Direct strategies are assigned the full
  cycle from stocking through the end of observed fallowing. For the staged
  strategy, the semi-closed unit is assigned only through transfer because the
  handover says it serves other localities afterwards; open cages are assigned
  from transfer through the end of fallowing.
- Salmon prices: NOK 70, 80, 90, and 100/kg. Revenue uses harvested biomass;
  profit is revenue minus all costs.
- Production duration in the readable report is the elapsed calendar time from
  the cycle's stocking date to the last harvest date. Fallowing is shown
  separately and is not included in time at sea.

The operational setup follows the current comparison configuration (600,000
fish and six grow-out cages), not the older eight-cage assumption in the cost
handover. The staged scenario uses its configured single semi-closed nursery
and six receiving cages. A cycle that does not finish harvest remains visibly
incomplete; only biomass actually harvested generates revenue.

The underlying biological initial weight remains 150 g while the smolt purchase
cost is based on the requested 100 g purchase weight. No separate cost for
growth from 100 g to the biological starting state is inferred.

## Kommentar til avklaring

> skal vi kostnadsføre de åpne anleggene i capex mens de er i nrsey fasen i semi?
