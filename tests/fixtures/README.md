> Historical TGC fixture, retained only for provenance. The current growth engine is Skretting 2012; tests no longer require equality to this superseded trajectory.

# Legacy numerical baseline

`legacy_replay.csv` was generated from the original, unmodified
`src/naveide_model/model.py` with its actual default configuration (150 g
initial weight) before refactoring. It contains all 258 emitted rows for
complete cycles 2–5, including the original stop rules and week-start dates.
Do not regenerate it from the refactored implementation.

The regression test compares every original output column for both the
compatibility API and the matching prefix of the continuous validation run.
Tolerances only accommodate CSV floating-point round trips.
