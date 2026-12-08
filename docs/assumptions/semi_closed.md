# Semi-closed unit (full cycle and nursery)

Code: `src/production_strategies/semi_closed.py`; settings in `config/scenarios/strategies.json`. Specification: Section 8.2 of the [Word specification](../Naveide_mathematical_model.docx).

| Setting | Value | Basis / status |
|---|---|---|
| Unit | One Aquatraz C2 unit, 60,000 m3 farming volume | Seafarming Systems C2 specification (D6) |
| Fish | 400,000 per unit, the whole cohort; never split | Dispensation for Aquatraz G1-G4 (Fiskeridirektoratet 17/11183 and Mattilsynet: one cycle per unit, at most 400,000 fish and 45 kg/m3) (D2) |
| Density limit | 45 kg/m3 | Same dispensation; about 33 kg/m3 at 5 kg |
| Temperature | PreventLice at 35 m | Pumped intake 30-40 m in the C2 specification |
| Background mortality | 2% over 78 weeks, constant weekly rate | Assumption informed by the Aquatraz trials |
| Treatments | None: every reported treatment week is removed, freshwater and in-feed included | User decision (D12) |
| Oxygen, water exchange | Adequate; intake temperature represents the fish | Assumed; not modelled; added oxygen not costed (D3b) |

## Notes and limitations

- Freshwater asymmetry: the submerged cage keeps every freshwater record because freshwater also treats AGD; the semi-closed unit is assumed to avoid them behind its closed wall and deep intake. This is not documented for AGD and must be stated in the thesis.
- Deep-intake closed systems have shown 98-99.7% lower lice infestation (Nilsen et al. 2017); the Aquatraz trials used no cleaner fish (final report 2022, p. 75), so no preventive lice cost is charged.
- 400,000 fish per unit rests on a dispensation; the legal limit without one is 200,000 fish per unit. The earlier sensitivity case with two units per cohort was dropped when the sensitivity analysis was rebuilt (2026-11-09).
- Investment: C2 budget price NOK 1,000 per m3 (2025) x 70,000 m3 enclosed volume = 70.0 MNOK in 2025 NOK (changed 2026-12-03 from 60 MNOK, which applied the price to the 60,000 m3 farming volume; the farming volume still sets the stocking density), 15-year life, assumed to include mooring and the inner net (the supplier does not say so). Sensitivity: -50% and the realised Aquatraz cost per m3 at 70,000 m3, 79.8 MNOK (2025 NOK) plus mooring and net. Maintenance 5% of investment per year (sensitivity 2%). Pumping 459,900 kWh per unit-year, fixed regardless of fish number. One extra FTE per site, two thirds per cohort.
- Red-area rule: the unit is assumed to meet produksjonsområdeforskriften §§ 14-15, so it could use the capacity cut from its holder's licences in PO3-5, up to the holder's cut capacity. The base case uses none of it (the capacity covers about 36 units in all); the red-area scenario (run_red_area.py) gives the unit the holder's full cut capacity (economics.md).
