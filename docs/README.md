# Documentation index

## Current specification

- [Mathematical model](Naveide_mathematical_model.docx): editable Word equations; rebuild with `python docs/build_supervisor_model.py`.
- [Growth and feed assumptions](SKRETTING_GROWTH.md): Skretting 2012 growth, shared provisional FCR 1.25, inactive source FCR columns.
- [Treatment mortality](TREATMENT_MORTALITY.md).
- [Technology and harvesting assumptions](assumptions/): current assumptions with explicitly labelled historical run accounts.
- Current comparisons: [Naveide cycle 5](../outputs/comparisons/naveide/cycle_5/REPORT.md), [Kåholmen cycles 4](../outputs/comparisons/kaholmen/cycle_4/REPORT.md) and [5](../outputs/comparisons/kaholmen/cycle_5/REPORT.md). Sites are declared in `config/sites.json`.

## Evidence and history

`data/growth/skretting_2012_source.json` (from the repository root) is the current transcription and implementation metadata; `sources/` preserves the retrieved image and original retrieval record. Source FFbio values are unchanged and unused.

`GROWTH_EVIDENCE.md` is a historical evidence review; its earlier TGC recommendation is superseded. `DATA_IMPORT_REPORT.md` and `LOCALITY_STUDY.md` describe input provenance and the locality study protocol.

`archive/` contains superseded specifications and numerical reports. `Master_thesis_Approach_for_Julio.docx` is the preserved supervisor discussion document, not the current mathematical specification. If `Naveide_mathematical_model_for_Julio.docx` remains beside this index, it is an older, locked copy and is also superseded.
