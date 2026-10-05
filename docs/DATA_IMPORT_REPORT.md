# Locality export verification — 2026-09-30

All eight requested additional locality IDs are present, each in a separate
CSV, alongside Naveide. Locality names and municipalities match the requested
selection. All nine exports have the same ordered 40-column schema and semicolon
delimiter. UTF-8 decoding succeeds with no replacement characters. Dates are
valid Mondays, reported fallowing values are true/false or missing, and
intervention counts are nonnegative integers.

The eight timestamp-based filenames were changed to `<locality_id>_timeseries.csv`.
SHA-256 hashes before and after each rename match: raw contents are unchanged.
Original names and hashes are recorded in
`outputs/diagnostics/localities/details/import_manifest.csv`. The existing `naveide_timeseries.csv`
name is retained because the benchmark runner and regression tests reference it.

| File | Locality | Raw rows | Last reported week | Complete active runs detected | Temperature coverage in active weeks |
|---|---|---:|---|---:|---:|
| 10338_timeseries.csv | Djupevik | 613 | 2026-09-21 | 8 | 99.72% |
| 10794_timeseries.csv | Mortensnes | 602 | 2026-09-14 | 4 | 98.44% |
| 11357_timeseries.csv | Skarvberget | 602 | 2026-09-21 | 3 | 100.00% |
| naveide_timeseries.csv | Naveide | 597 | 2026-09-14 | 4 | 99.25% |
| 12348_timeseries.csv | Kåholmen | 611 | 2026-09-14 | 4 | 99.08% |
| 13612_timeseries.csv | Rundreimstranda | 614 | 2026-09-14 | 5 | 99.43% |
| 13782_timeseries.csv | Helgeneshamn | 595 | 2026-05-25 | 4 | 99.12% |
| 14136_timeseries.csv | Hestholmen Ø | 613 | 2026-09-28 | 6 | 100.00% |
| 32037_timeseries.csv | Grasholman | 607 | 2026-09-14 | 5 | 99.14% |

All files start at 2014-12-29 (ISO week 2015-W01). The date range requested in
the original filenames does not guarantee records through 2026-W40. In
particular, Helgeneshamn ends in May. This is a coverage limitation, not a
format error; whether later source observations exist has not been verified.

## Items requiring interpretation before growth-model comparison

- The detector identifies **43 fallow-bracketed active runs**, not 43 independently
  verified grow-out cohorts. Djupevik has a three-week run starting 2016-01-11
  and a one-week run starting 2018-01-08. Rundreimstranda has a one-week run
  starting 2016-06-06. These are retained and need checking for reporting
  anomalies, short occupancy or transfers before biological interpretation.
- Mortensnes also contains 23- and 27-week runs. Duration alone does not reveal
  stocking size or whether fish were transferred. No duration-based exclusions
  or stocking-weight changes were applied.
- All sites include unknown fallowing states (23–41 rows per site). Six of the
  new exports have calendar gaps in 2026. Cycle detection breaks at unknown
  states and gaps; it does not infer a complete cycle across them.
- Rundreimstranda and Hestholmen each contain two extra blank duplicate-week
  rows; Naveide already had two. The loader retains the more informative record.
  Duplicate source rows were inspected and raw files were not edited.
- Observed active-week temperatures span 1.6–21.1 C across this set. This gives
  useful coverage for investigating the existing 14 C growth cap. Values are
  structurally valid, but their measurement accuracy has not been independently
  verified.
- These exports do not establish actual species for every historical cohort,
  stocking weights/counts, cage occupancy or harvest quantities. The prior
  qualification for Hestholmen's large-post-smolt stocking still applies.

## Execution

`python -B run_localities.py` completed successfully after renaming. It audited
all nine localities and regenerated inventory and cycle diagnostics. Naveide
replayed successfully; the eight new sites are marked `pending_site_setup`
until cage/stocking-count/MAB assumptions are declared. They were not simulated
with Naveide's infrastructure by default. No biological code or parameters were
changed, and no commits were made.
