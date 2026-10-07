# Limitations inventory

Status: **2026-09-29, Phase 7.** Consolidates every named limitation in the rebuild
documents. It computes nothing and adds no limitation not stated elsewhere; each row cites
where it is stated. Line numbers refer to the files as at commit f0f3f6b; rows updated for
the later changes of 2026-09-29 cite section names instead (`§`), because those files moved.
Drafted by the project-manager agent from a repository-wide sweep, spot-checked, and then
updated by hand.

Abbreviations: RD REBUILD_DECISIONS; RQ1S RQ1_SYNTHESIS; PREREG PREREGISTRATION_RQ1;
P3R PHASE3_RESULTS; P3V PHASE3_RESULTS_VISUAL; P3E PHASE3_EVIDENCE_TABLE; FR FEASIBILITY_RULES;
P4R/P4RU/P4E PHASE4_RESULTS/_REGULATORY_RULES/_REGULATORY_EVIDENCE; P5R/P5RU/P5W PHASE5_RESULTS/
_RESPONSE_RULES/_WORKPLAN; P6W PHASE6_WORKPLAN; 6AR PHASE6A_RULES; 6ARES PHASE6A_RESULTS;
NT PHASE6B_NONTECH; TH PHASE6B_M6_THERMAL; IS INTEGRATION_SHORTLIST; GAPS
evidence/economics/PHASE6_SOURCE_GAPS; SR evidence/SOURCE_REGISTER; BIO
evidence/literature/biology_requirements; BR evidence/literature/bridge_mechanisms;
STD evidence/reports/standards_regulatory_gate; TD evidence/reports/technology_definitions;
DK 01_datakatalog; MS MODEL_SPEC; RM ROADMAP.

Status codes:
- **BLOCKING** — a named output stays Unknown / unpriced / withheld until external evidence
  exists; no modelling choice can move it.
- **BOUNDED** — the limitation is quantified by a reported sensitivity, bound or scenario set.
- **DISCLOSED** — irreducible with public data; stated with direction where known.
- **RESOLVED** — was a limitation, fixed in the repository; kept so the change is traceable.

"Direction" is the direction stated in the source; "not stated" means the source is silent,
and none is inferred here.

## 0. Blocking by evidence (summary)

| ID | Missing evidence | What stays blocked | Where |
|---|---|---|---|
| B1 | Dissolved oxygen (and total dissolved gas) at operating depth, site level | Phase 3 `strict_class` Unknown at 1,013/1,013 for every family; oxygen half of M6; gas-pressure/ascent risk; the integration's largest lever | P3R:83,107,294-296; FR:227-239; IS:249-250,260-261; TH:160-161,168; 6ARES:396-398 (wt) |
| B2 | Bridge between treatment *events* and treatment *weeks* (grade B source observing both) | M3 and M4 `no_evidence`/`unit_bridge_missing` on every row; mortality channel unpriced | P5R:111-118; P5RU:138-148; GAPS:138-160; TH:170 |
| B3 | Supplier envelopes with stated basis (current with depth and return period; wave return-period ratings; geometry for undocumented designs) | `comparable_current_envelope` missing on all 15,195 design rows; wave envelope for 12 of 15 designs; 6 designs unscreenable; site-signal bound 122-195 | P3R:106,108,160-174; FR:183-191; IS:262-265; TD:141-143 |
| B4 | Demonstrated deployments at shallower depths | 467 `C1_clearance_undocumented` localities cannot reach Supported under frozen rules | IS:74-78,160-169 |
| B5 | Bathymetry / footprint depth | Depth proxy drives 119 of 173 site exclusions; 128 sites have no depth | P3R:111,211,300-301; FR:142-143 |
| B6 | Incremental technology CAPEX/OPEX (grade C range) | The comparison side of every C_BE; no verdict possible (threshold itself not blocked) | GAPS:120-132 |
| B7 | Price of a sea-to-sea live-fish transfer; transfer mortality | Cross-site P5/P6 reported as break-even only | NT:205-226 (wt) / NT@HEAD:150-171 |
| B8 | Mean weight bought by the census "over 250 g" premium | Sign of the net P3/P4 threshold at feed-only scope; the headline is a break-even weight gap (median 0.61 kg P3, 0.48 kg P4) that needs no weight evidence | NT §2.4, §4.1 |
| B9 | Phase 4 evaluation of cross-locality pairs for the 6A cross-site variants; authority rulings on R-G1, R-F1/F4, R-E1, R-I1 | 51,663 cross-site rows `not_evaluated_in_phase4`; P5/P6 approval classes carry open classifications | 6ARES:84-90; P4R:84-98,148-151; P4E:400-438 |
| B10 | Locality-level biomass, stocking, harvest, mortality | Production quantity, annual-scale presentation, capacity value, M6 monetisation | RD:199; RM:116-120,210-211,237; DK:46 |
| B11 | Semi-closed post-smolt design documentation; semi-closed M2 evidence | Semi-closed never evaluated in integration; 10,632 rows curve-only | IS:150-152; 6ARES:66-71; P5R:107-109 |
| B12 | Grade B growth evidence at operating depth (M6) | M6 single study; sign disagrees with Høvik | P5R:82-87; GAPS:217-227 |

## 1. Selection

| ID | Limitation | Where | Direction | Affects | Resolving evidence | Status |
|---|---|---|---|---|---|---|
| S1 | Frame from historical registry, not reporting; 89 BarentsWatch-only localities absent from active register (33 with fish weeks), 83 resolved via layer 1; 61 core sites left-censored | RD:43,45,47,51 | Conditioning on reporting would bias burden associations (avoided by design) | RQ1 frame | – | DISCLOSED |
| S2 | Commercial filter drops 351 locality-years, disproportionately UTVIKLING / novel-technology sites | RD:81 | not stated | RQ1 baseline; Phases 3/5 must re-select deliberately | – | DISCLOSED |
| S3 | `is_special_purpose` (252 of 1,013 localities) carried as a flag, not a filter; neighbour-density term loses significance under R4 (removes 1,143 of 4,196 locality-years) | RD:81,289; RQ1S:67-69,109-110; P5W:217 | not stated | RQ1 kernel; Phase 5-7 case pools | – | BOUNDED (R4) |
| S4 | Depth subsample selective: 67 excluded; SMD treatment +0.342, NN distance +0.456, salinity +0.364 | RD:241,251; RQ1S:115-118; PREREG:129-131 | Excluded group: lower treatment, fresher water, closer neighbours | RQ1 depth coefficient | Same-sample ladders (done) | BOUNDED |
| S5 | NYTEK coverage partial and non-random: 516/948 (54.4%); 46.0% bottom capacity quartile vs 60.7% Q3; 30.0% Agder vs 58.5% Rogaland | RD:19,53,137; RQ1S:121-123; P3R:239-243,304-307; DK:92-94 | Newer/recertified sites probably over-represented (DK) | RQ1 M4; Phase 3 C2/C3; the 6 Unsupported are a count within the covered subset | – | DISCLOSED |
| S6 | Combined Hs reported preferentially at shallower, exposed sites; usable at 205 | P3R:90-91; FR:463 | not stated | Phase 3 C2 | – | DISCLOSED |
| S7 | Adopter sites self-selected (11); demonstrated sites Supported by construction; no counterfactual | P5R:166-171; P3R:148-149; TD:15-18 | not stated | Phase 3 validation; any effect use (forbidden) | – | DISCLOSED |
| S8 | Route A cage sample selected on outcome: 640/886; median burden 7.51 vs 3.53, p = 1.4e-51 | 6ARES:242-263; 6AR:393-401 | Sample is the busier half | 6A ordering robustness (descriptive only) | – | DISCLOSED |
| S9 | PreventLice corpus inherits NYTEK selection (497/1,013) | RD:127,159 | not stated | Kept out of estimation | National repoint after terms-of-use check | DISCLOSED |
| S10 | Cost survey respondents are conventional open-cage farms | DK:133-137 | not stated | Phase 6 anchor for alternatives | – | DISCLOSED |
| S11 | Case-locality pools: 3 of 7 selected cases are special-purpose; low-burden Supported pool 9 of 13 special-purpose | docs/CASE_LOCALITIES.md | not stated | Phase 7 cases | – | DISCLOSED (special-purpose kept as a flag; q1/q3 alternates reported per case) |

## 2. Measurement error and proxies

| ID | Limitation | Where | Direction | Affects | Resolving evidence | Status |
|---|---|---|---|---|---|---|
| M1 | Outcome is a *recorded* treatment week; zero = no record; Mattilsynet is the same stream (r 0.999987) | RD:17,67,167; RQ1S:20-22; PREREG:43-44 | not stated | RQ1; 5/6 baseline | None available (enquiry closed) | DISCLOSED |
| M2 | Treatment events not constructible (ISO-week resolution; Antall/Rensefisk/ArtsId blank) | RD:17,65,608; GAPS:56-64; 6ARES:282-284 | not stated | RQ1 unit; drives B2 | Mattilsynet supplement, equivalence unverified (GAPS:83-87) | BLOCKING (via B2) |
| M3 | Lice level is post-control and self-reported; dispersion 2.4/2.0 | RQ1S:21-22,147-149 | not stated | RQ1 lice outcome | – | DISCLOSED |
| M4 | 2024 reporting-regime change; not established that the rise is an artefact | RD:69,81; RQ1S:100-102 | not stated | RQ1 R6/period; subtypes 2024-25 only | – | BOUNDED (year FE, R6) |
| M5 | Handling category mixes bath/mechanical/thermal/freshwater | RD:123 | not stated | Future M3 | 2024-25 method coefficients or stated mix | DISCLOSED |
| M6 | Exposure denominator endogeneity; assumed truncation direction contradicted (Spearman +0.244) | RD:71,129 | "test rather than assume" | RQ1 offset | Denominator sensitivity | BOUNDED |
| M7 | NorKyst one day per ISO week; 800 m grid; peaks smoothed | PREREG:61-62; RD:258; P3R:309-315 | not stated | RQ1 predictors; C4/C6; thermal | – | DISCLOSED |
| M8 | NorKyst underestimates narrow-fjord current | RD:157 | Biased low at sheltered sites where current most likely binds | RQ1 current; Phase 3 current | NorFjords-160 regional check | DISCLOSED |
| M9 | Current at 3 m climatology, not operating depth | RQ1S:104-105,176 | not stated | RQ1; Phase 3 bridge | Current at operating depth | DISCLOSED |
| M10 | Neighbour kernel geometric only, not infection pressure | RQ1S:106-108,177; PREREG:62-64 | not stated | RQ1 kernel; Phase 5 | HI/PreventLice hydrodynamic pressure | DISCLOSED |
| M11 | Station depth is a proxy for footprint depth; 138 sites rest on one report, 128 none; never allowed to reach Unsupported | RQ1S:115-118; P3R:300-301; FR:26-28,142-143; RD:745 | "The proxy errors on the two sides do not cancel" | RQ1 depth; Phase 3 C1; 119 of 173 integration exclusions | Bathymetry (B5) | BLOCKING (B5) |
| M12 | NYTEK values are 50-year structural design extremes, not operating conditions | RD:137; PREREG:64-65; FR:373 | not stated | RQ1 M4c; C2/C3 | NORA3 operating climate | DISCLOSED |
| M13 | NYTEK data quality: wave labels suspect at 20 sites; 27 inconsistent + 2 unchecked totals dropped; `net_depth_m` = 1.0 placeholder at 50; `submersibleGrade` is capability | P3R:85-91; RD:458-462,466; DK:95-101 | not stated | Phase 3 inputs | – | DISCLOSED |
| M14 | NYTEK equipment state reflects past burden (certificates 2024-26) | RD:137,207 | A naive coefficient would read "lice skirts increase lice" | Excluded from RQ1 | No historical certificates | DISCLOSED |
| M15 | Historical MTB not recoverable; 21.9% of licence connections undatable | RD:193,195 | Downward, growing with lookback | Any MTB use; capacity | – | DISCLOSED |
| M16 | NorKyst fallback cells: 235 sites read neighbours up to ~5.7 km; 264 nudged at 50 m | P3R:274-290; RD:432 | Treating as unusable moves only toward Unknown | C4/C6 | – | BOUNDED |
| M17 | Stratification modifier inert (3 m for "surface"; weeks 1-40 mean cannot fire brackish band) | P5R:129-140; P5RU:294-301 | not stated | Phase 5 M1 applicability | Seasonal/event statistic (new modifier) | DISCLOSED |
| M18 | Small-count burden noise: 100 of 886 have 50-99 fish weeks; ε = 1.5 pushes them to tails | 6AR:326-331 | Tails driven statistically | 6A locality values | – | DISCLOSED |
| M19 | Zero-burden artefact: 21 localities exactly 0 (pre-2024 regime); 1,260 nontech rows | 6AR:260; 6ARES:107-112; NT@HEAD:185-188 | not stated | 6A/6B headlines (excluded) | – | BOUNDED |
| M20 | Burden-measure choice reorders localities: Route A vs B Spearman 0.712, mean rank shift 108.5, top-quintile overlap 57.8% | 6ARES:240-263 | not stated | All locality orderings | Public data cannot adjudicate | DISCLOSED |
| M21 | Thermal reference depth is a model level (3 m upper, 15 m lower bound) | TH:85-90 | 3 m contrast upper bound, 15 m lower | M6 thermal | – | BOUNDED |
| M22 | Mattilsynet audit on 8 sampled weeks; PreventLice 2024 break; SignWaveHeight unvalidated | RD:153,155,161,183 | PreventLice break would load onto year effects | Not used in thesis-critical results | Re-measure / MET validation | DISCLOSED |

## 3. Causality and identification (RQ1)

| ID | Limitation | Where | Direction | Affects | Resolving evidence | Status |
|---|---|---|---|---|---|---|
| C1 | Associations only; not technology effects | RQ1S:19-22; PREREG:19-22; MS:233-235 | not stated | All RQ1 | – | DISCLOSED |
| C2 | Identified between localities; within-site temp/salinity variance 3-5% | RD:233 | not stated | Interpretation | – | DISCLOSED |
| C3 | Production-area FE absorb 86.8% of temperature variance; change the estimand | PREREG:94-95; RD:139,239; RQ1S:51-52 | not stated | M1 vs M2 | Referred to project owner (RD:239) | BOUNDED (M2 reported) |
| C4 | Deliberately excluded drivers: cycle phase, fish size, biomass, cleaner fish, treatment strategy, operator practice, year-specific pressure; pseudo-R² 0.084/0.087 | RQ1S:139-146 | not stated | RQ1 | – | DISCLOSED |
| C5 | Cleaner fish is mediator/collider; near-degenerate across PO | RD:131,187-189 | Conditioning blocks part of effect and opens a collider path | Primary spec | Mattilsynet UttakDto (from 2026-01-23) (RD:179) | DISCLOSED |
| C6 | Circular candidates excluded: HI pressure (10.4% coverage, focal farm not excludable), meanCopDensity, traffic-light colour | RD:133,135,151 | meanCopDensity: upward, strongest in retentive small fjords | RQ1 covariates | Own external index, focal farm excluded (RD:119) | DISCLOSED |
| C7 | Production intensity outstanding (fetch defects; management-contaminated) | RD:201,203,260 | not stated | RQ1 | Fix fetcher; pre-window 2015-18 average | DISCLOSED |
| C8 | Current-burden sign not site-dependent in any study; current association fragile (M2, R1, R6, NYTEK; flips in M4c) | RD:376,403; RQ1S:62-66,99-105,176,188-189; BR:26-27 | not stated | RQ1 to Phase 3/5 bridge | Site-specific connectivity; field evidence (BIO gap 11) | DISCLOSED |
| C9 | Kernel depends on spatial inference: Conley SE 1.94x clustered; no small-sample correction | RQ1S:67-71; RD:289,303,331 | not stated | RQ1 kernel (treatment) | – | BOUNDED (R7) |
| C10 | No burden mechanism for depth, wave or wind (grade D); wind/wave single M4c fits | RQ1S:90-95,178-180 | not stated | Bridge | – | DISCLOSED |
| C11 | Temperature effect concave; linear slope is an average; CI includes 1 above ~10.4 °C | RQ1S:37-40,48-50; RD:301 | not stated | RQ1 temperature | – | BOUNDED (spline) |
| C12 | Mechanism bridge read at abstract level; derived claims ("more generations", "deeper meets more lice") are ours or grade D | RQ1S:166-175; BR:6-14,28-30,41-42; RD:377 | not stated | Bridge; Phase 3/5 | Full texts | DISCLOSED |
| C13 | Pre-registration: outcome summaries seen before freeze; negative search log not in repo; robustness flags defined after results | PREREG:123-138; RD:282,305-313,328-329 | not stated | Pre-registration claim | Not verifiable from repo | DISCLOSED |
| C14 | Phase 6A ordering is an algebraic transform of burden: no causal or spatial content beyond RQ1 map | 6AR:296-320; 6ARES:203-225 | not stated | 6A; integration spread | – | DISCLOSED |

## 4. Technology evidence (Phase 3 feasibility, Phase 5 response)

| ID | Limitation | Where | Direction | Affects | Resolving evidence | Status |
|---|---|---|---|---|---|---|
| T1 | Strict class Unknown everywhere (1,013 sites, all families) | P3R:95-111; P3V:218-232 | not stated | Phase 3; integration | B1, B3 | BLOCKING |
| T2 | No oxygen at operating depth: 0 localities; 10,130 rows, 6,078 designs with undocumented oxygen supply | P3R:83,107,294-296; FR:227-239; P3E:65,77; P5R:150-151 | not stated | C5; M6; integration | FHF 901933 SafeSubmergence AP1 profiles (outreach drafted, not sent); design docs | BLOCKING (B1) |
| T3 | No comparable current envelope (all 15,195 rows); ATLANTIS 1.0 m/s basis unstated. **Checked against known adopters:** the current-only trigger removes both independently documented submerged farms (O'Neill et al. 2025) | P3R:106,297-299; FR:183-191; TD:141,164; IS §3.1 | Overstates site exclusion | Central 173 reading; the lower bound (122) keeps both farms | ScaleAQ follow-up (not sent); SCALEAQ_SUBSEA rating | BLOCKING (B3) |
| T4 | Wave envelope documented for ATLANTIS only (12,156 rows missing) | P3R:108; FR:180-181 | not stated | Strict | Supplier return-period ratings | BLOCKING (B3) |
| T5 | One design carries each family (ATLANTIS / AQUATRAZ_G / AKVAPOD); screening Supported rests on 2 of 4-5 conditions; temperature screen never triggers | P3R:128-147,265-270,302-303 | not stated | Family classes; not a ranking | More designs with depth precedents (B4) | DISCLOSED |
| T6 | Six designs unscreenable (NAUTILUS, SMIR_OCEANIS, AQUATRAZ_S1, PROTECTUS, MARINE_DONUT, HEIMDALL); ECOMERDEN_R30 Unknown at 1,000 | P3R:160-174 | not stated | Phase 3 | Geometry / operating-depth documentation | BLOCKING (B3) |
| T7 | Phase coverage: ATLANTIS/AQUATRAZ_G late grow-out only; no submerged smolt-to-harvest; no submerged or semi-closed post-smolt design | P3R:150-158; FR:76-80; P5R:107-109,120-125 | not stated | P2/P4/P6 entry; semi-closed | Documented designs (B11) | BLOCKING (B11) |
| T8 | Site signal: about 120 (lower bound 122: 119 on the depth proxy + 3 on current), central 173, upper 195; the lower bound is the headline after the adopter check, keeps the two farms for a structural reason, and the depth trigger is checked by no known adopter; 501 more under strict are thin precedent, not site limits | IS §3, §3.1 | The central reading overstates; the depth proxy is unchecked | Integration | B3, B4, B5; a list of operating submerged localities | BOUNDED |
| T9 | ATLANTIS Unsupported within survey noise (3 of 6 exceed by ≤0.2 m) | P3R:244-248 | not stated | Unsupported count | – | DISCLOSED |
| T10 | Biological thresholds from post-smolt (≤0.85 kg), tanks, normoxia; several full texts unavailable | P3R:316-321; FR:195-200; BIO:7-18,109-137 | not stated | C4/C6; M6 | Full texts (Remen, Warren-Myers, Korsøen, Hvas) | DISCLOSED |
| T11 | Grade D feasibility parameters: two-week duration, 20% in-cage damping, semi-closed O2 requirement, drawdown | FR:200,231,237,249-250 | not stated | C4/C5/C6 | – | BOUNDED (sensitivity.csv) |
| T12 | No ice rating; grid capacity not acquired; NORA3 and bathymetry pending; NS 9415:2021 unread | P3E:39,69-70,78; P3R:320-327; RM:133 | not stated | Phase 3 flags | NHH library (NS 9415); grid operator; Kartverket | BLOCKING (B5 for bathymetry) |
| T13 | Per-design legal/closedness classification unverified; primary PDFs unreadable | TD:62-74,158-174; STD:209-211 | not stated | Phase 3/4 attributes | Authority classification; obtain PDFs | DISCLOSED |
| T14 | M1 submerged range 0.72-0.93 from two studies, research scale, depth mismatch at 15 m | P5R:58-69; P5RU:292-293,309-313 | not stated | M1; r ladder | – | DISCLOSED |
| T15 | Closed M1 zero: one site-season, no concurrent control | P5R:75-81 | not stated | r_closed | Register revision (FishGLOBE E33) | DISCLOSED |
| T16 | M2 direction-only everywhere; M1-to-M2 conversion refused | P5R:90-101; P6W:141-146 | not stated | 6A r scenarios | Sources reporting treatment counts | BLOCKING (for a point estimate) |
| T17 | Høvik (2025) grade C, abstract only; Nilsen (2017) inaccessible | P5R:93-101,196-212; GAPS:18-54 | not stated | r = 0.90 anchor; r_closed = 1.00 | Full texts; peer-reviewed Høvik would be grade B | BLOCKING (grade upgrade) |
| T18 | M3/M4 blocked by the week-to-event bridge | P5R:111-118; P5RU:138-148 | Omission biases C_BE downward | 5/6A/6B | B2; Overton 2019, Sviland Walde 2021/22 via library | BLOCKING (B2) |
| T19 | M6: single study (2.8 vs 5 kg), sign disagrees with Høvik | P5R:82-87; GAPS:217-227 | Omitting M6 overstates submerged C_BE | M6; 6A | B12 | BLOCKING (B12) |
| T20 | M5 durations grade C; cycle share grade D | P5R:102-104 | not stated | f_phase | – | BOUNDED (three calendars) |
| T21 | Four designs publish no depth (`not_assessable_depth`) | P5R:146-148 | not stated | Phase 5 depth matching | Design docs | BLOCKING (B3) |
| T22 | Gas pressure / ascent risk: **decided a named limitation 2026-09-29**; no grade B per-ascent effect exists; swim-bladder branch untested at dome depths | 6ARES §7 (decided 2026-09-29) | Net direction not established | P2/P4/P6 | TDG profiles at 20-55 m; monitored ascent trial; ascent logs | BLOCKING (B1) |

## 5. Regulation (Phase 4)

| ID | Limitation | Where | Direction | Affects | Resolving evidence | Status |
|---|---|---|---|---|---|---|
| R1 | Single reference week (2026-W39); dynamic flags are not site traits | P4R:20-22; P4RU:190,208-210 | not stated | All Phase 4 gates | – | DISCLOSED |
| R2 | Regulation is a pathway constant at this resolution (2 profiles; 99.6% share) | IS:185-194 | not stated | Integration | – | DISCLOSED |
| R3 | Cross-site variants never evaluated in Phase 4 (51,663 rows); not a clearance | 6ARES:84-90; 6AR:214-221 | not stated | Cross-site 6A/6B and integration | Phase 4 pair evaluation (B9) | BLOCKING (B9) |
| R4 | P3/P4 post-smolt source assumed land-based (grade D) | P4E:49-56; P4RU:280-283; P4R:161-162 | not stated | P3/P4 classes | – | DISCLOSED |
| R5 | R-I1 "sjøsatt fisk" unsettled: 4 localities unresolved; sensitivity moves 8 rows | P4R:84-98; P4RU:284-291 | not stated | P3/P4 | Authority interpretation | BOUNDED |
| R6 | R-G1 closed-unit legal status not public; R-F1/R-F4 mixed facility; R-E1 same-footprint swap (grade D default); R-G3 dome power | P4R:38-43,148-151; P4E:184-211,274-282,402-433 | not stated | P2/P4/P5/P6 approval classes | Authority queries; eInnsyn decisions | BLOCKING (B9) |
| R7 | R-A7: category F diseases other than ILA/PD/BKD assumed absent (grade D); 48 localities absent from BarentsWatch that week; fallowing groups not public; PD control-area terms unverified | P4R:44-47,121-125,155-163; P4RU:189,197-206,318-325 | not stated | Cross-site gates | Public case export; verify terms | DISCLOSED |
| R8 | Pipelined generations need a bespoke R-C5 decision; no published salmon decision | P4RU:243-256; P4E:411-413 | not stated | P5/P6 same-site; cycle economics | eInnsyn cases | DISCLOSED |
| R9 | Remaining open legal questions (produksjonssyklus, settefisk-standard reach, pool use, § 47a dispensations, 2026 capacity regulation text, flexibility mechanisms) | P4E:343-346,400-438 | not stated | Phase 4/6 capacity | Primary sources P4E:440-463 | DISCLOSED |

## 6. Economics (Phase 6A, 6B, nontech, thermal)

| ID | Limitation | Where | Direction | Affects | Resolving evidence | Status |
|---|---|---|---|---|---|---|
| E1 | `alpha` grade D; `alpha` = 1 is not an upper bound (delousing may sit in `Annet`, 12.32 NOK/kg) | 6AR:93-114; 6ARES:35,275-277; GAPS:100-112 | Two errors in opposite directions (GAPS:102) | All thresholds | Low/high anchor | BOUNDED (alpha grid) |
| E2 | `epsilon` = 1 assumed; spread p90/p10 2.27-11.71 | 6ARES:39,218-225; P6W:372-389 | Mobilisation cost pushes ε < 1; co-scaling > 1 | 6A spread (not ranking) | Route A as substitute | BOUNDED |
| E3 | Anchor is national composite; 2022/23 break; no production-weighted calibration (Cov(k,b) unobserved) | GAPS:94-110; 6AR:129-153; 6ARES:161-163,278-281 | not stated | H interpretation | – | BOUNDED (anchor year) |
| E4 | Net bias of omitted channels: M3/M4/capacity push C_BE down; M6 omission pushes submerged up | 6ARES:285-287; P6W:579-598 | Net direction not established | 6A | B2, B12 | BLOCKING (B2, B12) |
| E5 | Phase calendar start unobserved; factor of two; calendar share biases f_phase upward; proportionality flatters closed pathways | 6AR:173-182; 6ARES:165-179; P6W:456-461 | Upward / overstates closed | P3-P6 | – | BOUNDED (3 calendars) |
| E6 | r scenarios are scenarios; r_closed = 1.00 an inferential step | P6W:134-188; 6AR:235-238 | not stated | P2/P4/P5/P6 | Nilsen full text (count) | BOUNDED |
| E7 | **Resolved 2026-09-29:** the integration layer read closed first phases at `closed_mid` (0.90); aligned to the Phase 6A central `closed_central` (1.00) | IS §4 | – | P5/P6 spread levels (about a tenth); candidate sets unchanged | – | RESOLVED |
| E8 | No technology cost evidence (ScaleAQ declined) | GAPS:120-132; P6W:215-216 | not stated | Verdict, not threshold | Grade C supplier range (B6) | BLOCKING (B6) |
| E9 | Capacity/regulatory value unpriced. **Closed at locality level 2026-09-29:** exception growth would monetise M1 on M2; traffic light acts on the area; pipelined generations need a bespoke decision; down-adjusted capacity (R-D6) possible only as a production-area scenario gated on unverified legal text | RD 2026-09-29 (CAPEX frontier entry); 6ARES:450-454 | Omission biases C_BE and P3/P4 down | 6A/6B | Legal text for R-D6; grade C capacity prices | DISCLOSED |
| E10 | Annual-scale presentation. **Closed 2026-09-29:** the CAPEX frontier's unit (MNOK per 1,000 t of annual production) already is annual scale; locality production is unobserved | docs/PHASE6B_CAPEX_FRONTIER.md | – | 6B presentation | B10 for a locality-specific scale | DISCLOSED |
| E11 | Post-smolt premium: 2024 is series maximum (10.30 in 2019 to 21.87); heterogeneous "over 250 g" class; intra-group sales | NT@HEAD:85-102,248-252 | not stated | P3/P4 | – | DISCLOSED |
| E12 | Post-smolt premium netted for sea-phase **feed only**; the weight bought is unobserved (implied 0.307 kg is a price-slope inference, not weight evidence); phi grade D. Net of feed only, 95% of P3 and 78% of P4 rows are negative; **netting site-time and Annet lines as well flips the P4 median** (alternatives to a capacity term, not additions) | NT §2.4, §4.1 | The result is conditional on cost scope | P3/P4 net | B8; a capacity term | BOUNDED |
| E13 | kg per smolt is a grade D step; central choices slightly favour P3/P4 | NT@HEAD:104-128,253-254 | Slightly favourable to P3/P4 | P3/P4 | – | BOUNDED (yield scenarios) |
| E14 | Omitted channels for P3/P4: M6, capacity and off-anchor delousing bias P3/P4 downward; **mortality's direction is not established** (sea mortality is non-monotone in stocking weight, Oliveira et al. 2021); Bjørndal & Tusvik (2020) reach the opposite bottom line with a broader lice-cost scope | NT §1, §4.1 | Mostly downward; mortality unknown | P3/P4 signed thresholds | B2, B12 | BLOCKING |
| E15 | No sea-to-sea transfer price; analogue is hatchery-to-site freight; transfer mortality unknown; well-boat turnover figure not extracted | NT@HEAD:150-171,258-260 | Analogue is a lower bound and understates | P5/P6 cross-site | B7 | BLOCKING (B7) |
| E16 | **Decided 2026-09-29:** the integration layer does not read the signed P3/P4 thresholds; the economic gate stays "a Phase 6A threshold exists" and the signed thresholds are reported beside the shortlist | RM (Phase 6); RD 2026-09-29 | A negative lice-only threshold would drop P3/P4 for a reason omitting their rationale | Integration | – | DISCLOSED |
| E17 | Thermal: temperature-only envelope; plateau optimistic above optimum; fixed depth over the cycle. **Valued for P2 2026-09-29** at 0.18–1.67 NOK/kg median loss at the 25 m central depth and 0.55–3.21 at 50 m (fixed weight, longer cycle; operating-profit and variable-margin framings, not bounds), against observed reports of equal or better growth (Bui et al. 2025; Høvik 2025) | TH; docs/PHASE6B_M6_VALUE.md | True penalty no larger than reported; overstates deployments that surface | M6 (P2 valued; P4/P6 deferred to a sea-time ledger) | Depth-time profiles; observed growth at depth | BOUNDED |
| E18 | Oxygen half of M6 blocked; Azevedo 2026b fit from brackish tanks | TH:160-161,168; SR:210-249 (wt) | not stated | M6 | B1 | BLOCKING (B1) |
| E19 | **Found 2026-09-29 (Phase 8 site case):** `f_phase` is a share of one 12-month seasonal year, applied as a first phase's share of the whole sea cycle. Real sea cycles are longer (10041: 88-95 weeks). Under stationary seasonality a six-month phase covers about `f_phase × 12 / T` of a T-month cycle: 0.26-0.31 at 10041 against the 0.46-0.54 used; observed share of sea weeks 0.28. The correction ignores the fish-size bias (Phase 6A rules §5, bias 1), which at 10041 runs the other way beyond 13 weeks | docs/SITE_CASE.md §3.4; src/economics/model.py `f_phase`; docs/PHASE6A_RULES.md §5 | Overstates the first-phase share by about T/12 (1.7-1.8× for 20-22-month cycles). P3 and P5 thresholds scale with it. P4 is overstated by less (e.g. about 1.17× at f = 0.5 against 0.28 with r_sub = 0.5). The signed P3/P4 thresholds carry the full absolute error of their gross values, so relative to the signed value it can be larger and can change the sign. For P6 the direction depends on the closed-phase reduction minus the submerged one: overstated where the closed phase reduces more, unaffected where they are equal, understated where it reduces less (e.g. closed_low + sub_observational_anchor) | P3/P4/P5/P6 (frozen Phase 6A; not revised). The Phase 6A results text should cite this row | Sea-cycle length by locality (only BarentsWatch reporting spells are public) | DISCLOSED |

## 7. Data coverage and `not_assessable`

| ID | Limitation | Where | Direction | Affects | Resolving evidence | Status |
|---|---|---|---|---|---|---|
| D1 | 127 localities without a burden baseline (65 no fish weeks, 62 under 52); 15,494 rows; the 127 empty candidate sets | P5R:156-158; P5W:209-220; 6ARES:48-50; IS:175-177 | not stated | 5/6/integration | – | DISCLOSED |
| D2 | 44 P1-only sets: submerged screening Unknown (missing assessment, not adverse) | IS:177-179 | not stated | Integration | B5 (depth), B3 | BLOCKING |
| D3 | 128 sites without B-survey depth | P3R:111,211 | not stated | Phase 3 | B5 | BLOCKING |
| D4 | NorKyst unusable series: 67 site-levels; 56 localities lack 50 m; 3 localities (11684, 11689, 12215) no cell; 2025 ends at week 40 | P3R:49-65,315; P5R:148-150; TH:109-110; PREREG:30-32 | not stated | Phase 3/5; thermal (1,006 at 25 m) | – | DISCLOSED |
| D5 | Wave/current coverage: usable total Hs 205 (20.2%); design current 510 (50.3%), none at operating depth | P3R:74-77 | not stated | C2/C3 | B3 | DISCLOSED |
| D6 | 53,160 withheld thresholds (of 66,858 flagged) in 6A, now signed in 6B | 6ARES:73-82; NT@HEAD:9-15 | not stated | 6A | Priced in 6B | BOUNDED |
| D7 | No locality production data (biomass, stocking, harvest, mortality, feed are aggregate) | RD:199; DK:46; RM:116-120 | not stated | Phase 6 | Not public (B10) | BLOCKING (B10) |
| D8 | Cleaner-fish stocking only (26.7% of locality-years); standing stock and mortality unobserved | RD:187; MS:94-97 | not stated | RQ1/6 | – | DISCLOSED |
| D9 | Excluded burden domains: mortality, biomass-weighted intensity, gill/disease, oxygen, salinity burden, cleaner fish | MS:74-92; PROJECT_CONTEXT:39-42 | not stated | RQ1 scope | – | DISCLOSED |
| D10 | `Antall merder` 2024-25 only, 24.7% censored; driftsplaner snapshot purged (48 plans, all 2027); NYTEK current files classified (980 of 985) | RD:177,181,197,609; GAPS:65-71 | not stated | Route A; Phases 3/4/6 | Prospective snapshotting | DISCLOSED |

## 7b. Added 2026-09-29 from the Phase 7 literature comparison

| ID | Limitation | Where | Direction | Affects | Resolving evidence | Status |
|---|---|---|---|---|---|---|
| L1 | EF03 submerged mortality (2.5 times controls) conflicts with the IMR 2026 risk report ("lower or comparable mortality"); recorded as a source conflict | docs/LITERATURE_COMPARISON.md §3 | – | M3 context (unpriced) | A grade B mortality comparison | DISCLOSED |
| L2 | Phase 3 precedent set is 2 full-scale ATLANTIS sites and 1 prototype while IMR reports about 40 submerged localities in 2025; no public list of operating submerged localities | docs/LITERATURE_COMPARISON.md §2; IS §3.1 | The Supported/Conditional split reflects documented precedent, not only physics | Phase 3; integration | A locality list of submerged operation | DISCLOSED |
| L3 | RQ1 nearest-neighbour distance sign (lice rise with isolation at given density) is opposite to the literature's expectation; collinearity with the density index is the likely reason | docs/LITERATURE_COMPARISON.md §1; RQ1S | – | RQ1 interpretation | – | DISCLOSED |
| L4 | Supplier ratings of unstated basis misfire at known operating sites for both submerged current (O'Neill farms) and closed wave (ECOMERDEN_R30 at its own site 19655) | IS §3.1 | Overstates exclusion | Central and upper readings | Ratings with stated depth and return period | BLOCKING (B3) |

## 8. Reproducibility and housekeeping (not methodological, listed for completeness)

- Builders do not stamp commits; NYTEK not regenerable offline; bytes verified on one
  machine (RD:323-331,522). Review reports not archived (RD:635; 6AR:357-358).
- Recurring empty-string sentinel defect, three occurrences (RD:644,721,788).
- Outreach drafted, not sent: ScaleAQ and IMR (RD:355; P3R:295-299).
- Stale statements to correct:
  - SR:53, SR:55 and SR:60 are superseded by SR:66-68;
  - STD:315 is superseded by STD:255-262;
  - P4E:420-421 is superseded by P4R:136-140;
  - P6W:376-377 (ρ = 0.16) is superseded by 6AR:315-320 (−0.036);
  - 6ARES:455 (wt) "66,858" should read 53,160 (6ARES:73-82) - corrected 2026-09-29;
  - 6ARES:318-322 ("too generous") is superseded by 6ARES:356-362;
  - GAPS:115-116 is superseded by GAPS:77-82;
  - DK:139-140 contradicts DK:46;
  - P3R:6 is stale.
- ROADMAP internal tension on the P3/P4 sign: corrected 2026-09-29.
