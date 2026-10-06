> Current growth: Skretting 2012 table; see [specification](../SKRETTING_GROWTH.md). Numerical results and dated run accounts below describe earlier runs and are superseded by [current cycle 5](../../outputs/comparisons/naveide/cycle_5/REPORT.md). Technology and harvest assumptions otherwise remain unchanged.

# Semi-closed full-cycle reference: revision 0.10

The selected scenario is an Aquatraz-inspired full-cycle system, not a
post-smolt transfer strategy or a certified installation design. The S1 and C2
are both listed at 60,000 m3 and 160-163 m; the 30-40 m pumped intake, 45-60 kW
pump power and budget price used in the economics come from the C2
specification (https://seafarmingsystems.com/en/aquatraz-semi-closed-fish-cage/).

**Current comparison (2026-10-05): three semi-closed cages.** 600,000 fish at
200,000 fish per cage, about 16.5 kg/m3 at peak biomass (limit 45). With six
cages the units would hold about 8 kg/m3 and capital cost per kg would roughly
double. Earlier revisions below used the site cage count (8, later 6). No transfer,
extra cohorts, costs or sensitivity analysis are implemented.

| Setting | Selected value | Evidence / status |
|---|---|---|
| Cage volume | 60,000 m3 | Manufacturer S1 equipment specification |
| Cage count | 8 | Shared comparison assumption, not a proposed verified installation |
| Density ceiling | 45 kg/m3 | User-selected; manufacturer reports historical dispensations, not universal/current approval |
| Initial stocking | 690,000 fish at 150 g | Shared reference, equally allocated |
| Fish-count ceiling | 200,000/cage | Shared conservative model assumption; no stocking expansion |
| Site MAB | 3,120,000 kg | Unchanged shared site constraint |
| Intake exposure | PreventLice temperature at 35 m | Provisional point depth within published 30-40 m range; complete 2020-2025 data |
| Mixing and oxygen | Intake temperature represents fish exposure; adequate oxygen and water exchange | Assumed; no oxygen-dependent biology or engineering validation |
| Lice treatment removal | All eligible weekly episodes throughout production | User-selected zero-delousing scenario, not a universal measured efficacy |
| Minimum site depth | 60 m | User-supplied requirement; Naveide feasibility unverified |
| Background mortality | 2% over 78 weeks | Explicit full-cycle assumption informed by the 2.08% Aquatraz observation; not directly measured over this horizon |
| Harvest | One cage/week, 3 fasting days, 4.5-5.5 kg planning window | Identical policy across all three strategies |

Sources:
- S1-specific 60,000 m3 volume: https://seafarmingsystems.com/aquatraz-s1-1/
- Manufacturer overview and 30-40 m intake range: https://seafarmingsystems.com/en/aquatraz-semi-closed-fish-cage/
- Density trials at 30 kg/m3 and historical permission at 45 kg/m3: https://aquatraz.com/en/fish-stocking-density/
- Reported zero-delousing production example: https://aquatraz.com/en/results-from-aquatraz-in-operation/

The current manufacturer overview mixes generations, including closed C2. This
scenario does not import C2's 70,000 m3 volume or assert that 35 m is a verified
S1 intake setting. The 45 kg/m3 ceiling is a modelling limit, not proof of fish
welfare or legal permission at that density. No TGC/FCR bonus
is added; the separately declared mortality target is now 2% over 78 weeks, and adequate oxygen remains an explicit condition.

## Equations and treatment logic

T[t] = mean of the seven daily PreventLice meanTemp values at depth 35 m.
Require every day; no filling or extrapolation. Apply the shared Skretting 2012 table and audited boundary holding.

For each weekly episode, reuse the existing lice-indication eligibility rules.
If eligible, clear the entire episode before running the shared biology. Its
fasting, next-week TGC effect and treatment mortality then disappear together.
Unknown/mixed-indication episodes and possible AGD treatments remain. Zero eligible
lice treatments does not mean zero baseline mortality or zero other treatments.

Apply scenario-specific volume and density by deriving an immutable ModelConfig:
V_c = 60,000 m3; rho_max = 45 kg/m3. Background mortality is overridden to 0.02 over the unchanged 78-week reference period. All other coefficients and constraints are inherited. Sum cage biomass for MAB; evaluate density per occupied cage. The
harvest engine, mortality age, weekly timing and stopping rules are unchanged.
The effective per-scenario configurations are exported in both run manifests;
physical assumptions are also included in cycle summaries.

## Mortality assumption and previous 690,000-fish comparison

Aquatraz reports 2.08% mortality for fish entering at 1.65 kg in February 2021
and harvested in September. The selected 2% over 78 weeks from 150 g is an
explicit modelling extrapolation, not a measured full-cycle result. The same
smooth-U profile is recalibrated to product_t(1-m_t)=0.98. Other technologies
retain 0.90 reference survival. No additional survival multiplier is applied.
Eligible lice treatment mortality remains absent; retained non-lice treatments
can still add losses. Actual mortality depends on exposure duration and harvest.

Cycle 4 remains below harvest weight (4.144 kg); reduced mortality increases the
fish remaining without changing individual growth. Cycle 5 now flags MAB failure
at the 2023-11-27 state before any harvest. Start-week mean weight is 4.487 kg,
below the 4.5 kg scheduling minimum; projected end weight is 4.634 kg and the
pre-mortality biomass is 3,150.66 t, above 3,120 t. Approximately 679,676 fish
remain. Density is not binding. This replaces the revision-0.8 outcome of six
collections followed by weight-window failure. Do not interpret zero harvested
biomass as zero biological production or a completed-cycle economic result.

Conventional and submerged retain their original parameters and outcomes.
Lower stocking or another shared harvest policy can be discussed later; no
such adjustment is made to force this scenario to clear.


## Current comparison setup: 600,000 fish and six cages (revision 0.10)

The selected shared setup is now config/scenarios/naveide_setup.json: 600,000 fish
at 150 g in six cages (100,000 fish/cage initially) for all three technologies.
Both comparison runners use this setup. Original historical ModelConfig defaults
remain 690,000 fish and eight cages for reproducibility. The previous setup can
be reproduced by changing this JSON; no duplicate result folder is created.

Volumes remain 60,806 m3/cage for conventional/submerged and 60,000 for semi-closed.
MAB remains 3,120 t; all biological coefficients, mortality assumptions and
harvest rules are unchanged. Numerical cage-count treatment notes now divide by
six rather than eight, with the existing cap at full coverage; unknown partial
coverage remains 0.5. These are assumed schedules on the new layout, not a
reconstruction of actual historical cage identities.

Cycle 5 now completes six weekly cage collections for all technologies:
conventional 2,717.10 t, final harvest 2024-03-11; submerged 2,780.92 t,
2024-02-05; semi-closed 3,053.28 t, 2024-01-15. All capacity checks pass.
Cycle 4 remains incomplete at the observed fallowing boundary. This supersedes
the previous semi-closed MAB-failure result for the larger stocking setup.
