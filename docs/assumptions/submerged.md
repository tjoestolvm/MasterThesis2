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
- Freshwater treatments are never removed: freshwater is also the main treatment for amoebic gill disease (AGD), which depth is not shown to prevent, and the reports do not give the purpose. A week with any freshwater record is always kept.
- Where the method is an average (non-medicinal of unknown method before 2024 and "annen behandling"; the synthetic break-even treatment), the freshwater part f of the average is kept as well: kept share s + (1 - s) f, with f = 15.2% (non-medicinal average) or 13.0% (synthetic average).
- The three classes (freshwater, average, other) are numbered and spread separately. All other treatment weeks, in-feed and bath included, are kept with share s. A removed week loses its fasting, growth loss, mortality and cost together.
- Sensitivity: exponent 0.25 and 1 (`run_removal_sensitivity.py`).

## Limitations

No lice population or treatment-trigger model; the rule scales the site's own history. The lice model has a surface salinity bias in inner fjords; brackish layers can push lice deeper; lice may adapt to deeper farming; fish are assumed to stay in the band. Submerged cages use the same preventive lice measures and cost as open nets (user decision 2026-10-29, conservative). The extra investment (1.27 MNOK per cage, from the snorkel cage) is a lower bound; air supply energy is not costed.
