# Semi-closed nursery to open grow-out (specification revision 0.11)

The operational runner includes semi-closed nursery → open and semi-closed
nursery → submerged scenarios at transfer targets of 700 g, 1,000 g, 1,500 g and
2,000 g. Each scenario uses the existing `semi_closed` nursery and its selected
grow-out technology. They are configured in `config/scenarios/semi_closed_to_*.json`.
The three full-cycle strategies remain available and numerically unchanged.
Staged implementations are operational only; the separate unharvested diagnostic
runner still compares the three full-cycle strategies.

## Infrastructure and cohort

- One semi-closed nursery unit, 60,000 m3, 45 kg/m3 density ceiling.
- 600,000 fish initially at 150 g, following the shared comparison setup.
- Explicit nursery fish-count ceiling: 600,000. This is an **unverified scenario
  exception** to the shared 200,000/cage limit, not manufacturer capacity or legal
  approval. Changing stocking above this value requires a new declared capacity.
- The selected grow-out configuration supplies the receiving-cage count and
  capacity. The open configuration uses six cages, each 60,806 m3, 25 kg/m3 and
  200,000 fish/cage limits.
- Nursery and receiving cages are assumed available at the same locality: one
  nursery unit **in addition to** six receiving cages. Fish occupy one stage at a
  time. Site MAB remains 3,120 t and applies across the complete cohort.
- No parallel cohorts, nursery refilling, receiving-cage occupancy conflicts or
  repeated fallowing/production cycles. Infrastructure utilisation and costs are
  not inferred from this single-cohort comparison.

At the highest 2 kg target, 600,000 fish would use 20 kg/m3 of the nursery
before mortality. These benchmarks deliberately do not fill the nursery to its
density ceiling.
Temperature mixing, adequate oxygen and the 60 m site requirement retain the
existing qualifications. Installation feasibility is unverified.

## Transfer timing and fasting

Each staged scenario has a configured mean transfer weight. At each nursery week
start, forecast the end-week weight with three days of transfer fasting. If that
forecast reaches the scenario target, apply the fasting and schedule transfer at
that week end. Otherwise grow normally and reconsider next week. This avoids
repeated fasting while waiting to reach the target. The first qualifying boundary
can overshoot its target; there is no daily interpolation. Historical weekly
inputs give the same perfect-information planning limitation as the harvest
policy.

Three fasting days and **zero additional transfer mortality** were selected by
the user as provisional assumptions. Background and any retained treatment losses
still occur that week. On the treatment-covered fraction, transfer/treatment
fasting days overlap maximally, as in the existing harvest-fasting convention.
No transfer shrinkage, compensatory growth or delousing-type mortality is added.

For post-treatment-adjusted gain G, treatment coverage q and fasting days d,
transfer fasting h gives growth retention
R = (1-q) max(0,1-h/7) + q max(0,1-max(d,h)/7).
The same growth helper is used by biology, cage harvest and transfer preparation.

## Continuous biology and stage switch

Nursery: 35 m intake temperature; 2% background mortality reference over 78 weeks;
remove all eligible lice episodes. Keep unresolved or non-lice records under the
existing indication rules. Reported treatment-cage counts use the active stage's
configured cage count, capped at full coverage; unknown partial scope stays 0.5.
Actual historical cage identities are unavailable.

Grow-out begins the week AFTER transfer. The open strategy uses original
calendar-dated conventional records and 1-15 m exposure. The submerged strategy
uses its configured depth band, temperature profile and treatment schedule; its
minimum site-depth requirement is surfaced as an unverified feasibility
assumption. Each stage uses its own background-mortality curve evaluated at the
continuing cohort age. Mortality is NOT reset to week zero, and neither stage
incurs its entire reference mortality as a lump sum.
A retained nursery treatment's next-week TGC penalty carries across the boundary.
Fish count, weight, age, accumulated feed and accumulated deaths are preserved.

The weekly update order is nursery growth including any transfer fasting, feed,
background mortality, treatment mortality, nursery capacity checks, receiving
capacity checks, then transfer. Receiving capacity uses all surviving fish, with
no assumed transfer losses to create capacity. On failure, fish remain in the
nursery and the scenario stops explicitly; no sale or redistribution is invented.

For successful transfer, N_receiver,j = N_surviving / C_receiver, with identical
mean weight in each receiving cage. Total biomass is unchanged. Transfer is not
harvest, does not release site MAB, and receives no harvest revenue. All later
collections use the existing shared cage-by-cage harvest policy.

Economic capex uses the configured investment rate for the selected grow-out
technology. Semi-closed → submerged therefore uses submerged capex for the
receiving cages after transfer, while retaining semi-closed capex for the nursery
phase.

## Accounting and outputs

One site weekly row spans each seven-day interval. `stage` identifies the biology
used during that week; `stage_end` identifies the closing allocation. The transfer
week therefore has stage=nursery and stage_end=growout. Stage-specific density,
volume and baseline-mortality settings are exported alongside the actual rates.
Closing density/occupied-cage count describes the receiving cages after transfer;
pre-mortality flags still describe the nursery interval.

`details/transfer_events.csv` records successful or blocked transfers, fish and
biomass, weight, fasting and receiving checks. `details/cage_results.csv` uses
(stage, cage_id) to identify cages. Nursery rows record transfer-out; zero-duration
receiving rows with row_kind=transfer_in record transfer-in before the next week's
biology. They incur no extra growth, feed or deaths. Sum transfers across the
site to obtain zero net fish and biomass movement.

Cage fish balance:
N_start + N_transfer_in = N_end + D_baseline + D_treatment + H + N_transfer_out.

Cage biomass balance:
B_start + growth + B_transfer_in = B_end + B_dead + B_harvest + B_transfer_out.

The transfer audit carries the same initial cohort across stages. Whole-strategy
summaries recompute cumulative quantities over BOTH stages; transfer is never
counted as harvesting. Ending inputs before transfer or harvest yields an
incomplete run with fish retained, not extrapolated production.

## First run

Cycle 4: transfer 2021-03-15 at approximately 1.008 kg, about 595,780 fish; no final
harvest within available inputs. Cycle 5: transfer 2023-03-20 at approximately
1.020 kg, about 595,780 fish; final harvest 2024-02-26, total live harvest
2,806.55 t, mean harvest weight 5.195 kg. Both nursery phases last 28 weeks in
these particular inputs; identical nursery survival follows the shared age-based
mortality curve. This is a conditional cohort comparison, not a facility-profit
or nursery-utilisation comparison.
