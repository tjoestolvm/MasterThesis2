# Submerged cage

Code: `src/production_strategies/submerged.py`; settings in `config/scenarios/strategies.json` (`lice_exposure_power`). Equations, evidence and references: Section 8.1 of the [Word specification](../Naveide_mathematical_model.docx).

| Setting | Value | Basis / status |
|---|---|---|
| Temperature | PreventLice, uniform mean over 15-30 m | Assumption: cages submerged to 15 m (Warren-Myers et al. 2022) |
| Units | As conventional: 2 positions split into 4 at 3 kg, 60,806 m3, 25 kg/m3 | Shared setup (D2) |
| Background mortality | 7.7% over 78 weeks, as conventional | No depth effect assumed |
| Air access, oxygen | Functioning and adequate | Assumed; not modelled or costed |
| Treatments | Kept share of the site's reported treatment weeks, below | D12 |

## Treatment rule (decision D12, 2026-11-02)

- Relative lice exposure R = sum over the observed weeks of the mean copepodid density at 15-30 m divided by the same sum at 1-15 m (PreventLice `meanCopDensity`, national lice model on NorKyst-800, Myksvoll et al. 2018). The lice model reaches about 19 m, so the 15-30 m band uses 15-19 m. Data only: nothing is extrapolated. Weeks without data in both bands are skipped; extension weeks are excluded.
- Kept share s = R^0.5, spread evenly in time; the kept number is round(n s).
- Freshwater records are never removed: freshwater is also the main treatment for amoebic gill disease (AGD), which depth is not shown to prevent, and the reports do not give the purpose. A week with only freshwater records is kept as reported; in a removed week the freshwater records stay and the other records go.
- Treatment weeks fall in two classes, each spread evenly on its own: average-method weeks (a record of unknown non-medicinal method, "ikke-medikamentell" before 2024 or "annen behandling"; or the synthetic break-even treatment) and other weeks. Both are kept with share s.
- Of the removed average-method weeks, a share f (again spread evenly) keeps its average record relabelled as freshwater, so it takes the freshwater effects and price: f = 15.2% (non-medicinal average) or 11.8% (synthetic average, coverage-weighted). Expected share of average-method weeks keeping a treatment: s + (1 - s) f.
- In-feed and bath records are thinned with share s like any other non-freshwater record. A removed record loses its fasting, growth loss, mortality and cost together.
- Sensitivity: exponent 0.25 and 0.75 (one case at two levels in `config/economics/sensitivity.json`, run by `run_assumption_sensitivity.py`).

## Limitations

No lice population or treatment-trigger model; the rule scales the site's own history. The lice model has a surface salinity bias in inner fjords; brackish layers can push lice deeper; lice may adapt to deeper farming; fish are assumed to stay in the band. Submerged cages use the same preventive lice measures and cost as open nets (user decision 2026-10-29, conservative). The extra investment (1.31 MNOK per cage in 2025 NOK, from the snorkel cage) is a lower bound; air supply energy is not costed.
