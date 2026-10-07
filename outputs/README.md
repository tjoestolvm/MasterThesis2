# Results: start here

Current setup: **600,000 fish and six cages for the full-cycle technologies; staged strategies use one nursery unit then six receiving cages**, selected in
`config/scenarios/naveide_setup.json`.

The current technology comparison is in **[comparisons/naveide](comparisons/naveide/REPORT.md)**.

- [harvest_policy.png](comparisons/naveide/harvest_policy.png): the main comparison figure.
- [cycle_summary.csv](comparisons/naveide/cycle_summary.csv): outcomes, completion/failure status and effective mortality assumptions.
- [REPORT.md](comparisons/naveide/REPORT.md): interpretation and limitations.
- [run_manifest.json](comparisons/naveide/run_manifest.json): settings, inputs, timestamp and run status. Use results only when status is `complete`.
- [details/](comparisons/naveide/details/): weekly/cage states, individual harvest events, treatment audit and exclusions.

A completed *run* can include incomplete or infeasible *production scenarios*.
Check `policy_status` before comparing harvested quantities. A stopped scenario's
harvested biomass is not a completed-cycle yield.

## Diagnostic studies

These are separate exercises, not alternative current harvest results:

| Folder | Purpose | Regenerate |
|---|---|---|
| comparisons/naveide | Current technology comparison with harvesting | `python run_harvest_comparison.py` |
| diagnostics/strategies/naveide | Unharvested technology trajectories; can exceed capacity | `python run_strategy_comparison.py` |
| diagnostics/historical | Original-temperature historical plausibility | `python run_model.py` |
| diagnostics/growth_plausibility | Growth-only checks across localities | `python run_growth_plausibility.py` |
| diagnostics/localities | Input inventory and configured-site replay | `python run_localities.py` |

Each folder exposes its principal summaries/figures; supporting outputs live in
`details/`. Rerunning overwrites the same named results. No dated plot copies or
backup result folders are created. The old root CSVs, operations/, strategies/,
localities/ and growth_plausibility/ paths have moved here; reopen IDE tabs using
the new paths. Source data and fixtures are unchanged. Supporting results were
retained, not discarded.


The operational comparison includes semi-closed nursery to open and submerged
growout at configured transfer targets of 700 g, 1,000 g, 1,500 g and 2,000 g.
Transfer events
are in [details/transfer_events.csv](comparisons/naveide/details/transfer_events.csv).
Cage IDs for that strategy must be interpreted together with `stage`; the
zero-duration `transfer_in` rows track redistribution without growth or mortality.
The nursery is additional infrastructure, with an unverified 600,000-fish limit.
