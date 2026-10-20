# Revision of the stage 1 model, 2026-10-07

The pre-registered analysis (`docs/PREREGISTRATION_RQ1.md`, v1.0, `src/analysis/rq1_estimate.py`) is kept unchanged and still runs. The thesis reports the revised model in `src/analysis/stage1_model.py`. The revision follows a read-only review of the original pipeline (data, estimation, definition of conventional farming). Each change below is a deviation from the pre-registration, with its reason.

| # | Change | Reason |
|---|---|---|
| 1 | Exclude 51 localities (235 locality-years) that are not conventional open-net production: tiers 1–2 in `data/processed/nonconventional_sites.csv` | The original sample had no technology filter and included, among others, Ocean Farm 1, Aquatraz semi-closed cages, closed bags and about 25 submerged-cage localities. Their treatment and lice records do not describe conventional farming. |
| 2 | Standard errors clustered by geographic cell (0.5° × 1°, 80 cells) instead of by locality | Neighbouring localities are correlated. Under spatially robust inference (Conley 50 km) only 5 of the 10 pre-registered headline hypotheses survived, against 9 of 10 with locality clustering. Grid-cell clustering gives similar standard errors to Conley and is simpler to explain. |
| 3 | Neighbour density counts only farms with fish in the year | 14% of registered locality-years held no fish; an empty farm spreads no lice. The nearest-neighbour distance term is dropped: it overlaps with neighbour density and was not robust to this change. |
| 4 | Lice model written as a rate (sum of weekly means, counted weeks as exposure) | Identical estimates to the pre-registered weighted mean model; avoids weighted cluster-robust covariance, which statsmodels flags as not fully supported, and gives both outcomes the same form. |
| 5 | Current speed reported per doubling (log2) | Easier to read; same model. |
| 6 | Robustness reduced to three checks: R1 'other treatment'-only weeks removed, R2 latitude, R3 cleaner fish | R1 addresses the 2024 reporting change (21% of 2024 treatment weeks were 'other' only); R2 the temperature–latitude correlation (−0.92); R3 management. The pre-registered splines, depth and NYTEK design ladders, estimator checks and Holm correction are not reported in the thesis; they remain in `output/tables/rq1/`. |

New inputs: `src/fetch/development_licences.py`, `src/build/nonconventional_sites.py`, `src/build/active_neighbours.py`, `src/build/other_only_treatments.py`, `docs/evidence/development_project_sites.csv`, and the Mattilsynet operating plans copied to `data/raw/mattilsynet/`.

Resolved 2026-10-20: the kernel constants match Aldrin et al. (2013), Eq. 5 and Table 1 (phi1 = -0.351, phi2 = 0.568; 0.351/0.568 = 0.618).
