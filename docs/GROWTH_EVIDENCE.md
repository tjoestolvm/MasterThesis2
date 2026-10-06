> Historical evidence review: the TGC benchmark and recommendations below are superseded by the user-selected Skretting 2012 table. See [current growth specification](SKRETTING_GROWTH.md). This review remains source context, not the current numerical model.

# Temperature-growth evidence register

Research preparation, 2026-09-30. This file does not change model parameters.
Current benchmark: grams, days, cube-root TGC coefficient 2.5 divided by 1000,
temperature capped at 14 C, initial weight 150 g. These values remain inherited
assumptions; the papers below do not jointly establish them as optimal defaults.

| Source | Evidence inspected | Implication | Unresolved before implementation |
|---|---|---|---|
| [Aunsmo et al. 2014, Field validation of growth models used in Atlantic salmon farming](https://doi.org/10.1016/j.aquaculture.2014.03.007) | Abstract and publisher summary: 827 Norwegian fish groups; four growth indices; nonlinear environmental associations | Assess performance across environmental regimes; do not assume a constant index removes all site effects | Full quantitative relationships and external applicability need extraction; abstract is not a parameter source |
| [Handeland et al. 2008](https://doi.org/10.1016/j.aquaculture.2008.06.042) | Abstract: post-smolts at 6, 10, 14 and 18 C for 12 weeks; growth and feed efficiency depend on temperature and fish size | Supports temperature response beyond a linear degree-day assumption | Small-fish results cannot simply parameterise the entire grow-out period |
| [Hevroy et al. 2013](https://pubmed.ncbi.nlm.nih.gov/22991175/) | Abstract: initially 1.6 kg salmon exposed to 13, 15, 17 and 19 C for 45 days; prolonged warmth reduced feed intake and growth | Supports testing high-temperature growth suppression in larger fish | Exact rates/uncertainty and exposure duration need extraction; four experimental temperatures do not establish a universal optimum |
| [Dempsey et al. 2023](https://www.frontiersin.org/journals/marine-science/articles/10.3389/fmars.2023.1094247/full) | Full methods/discussion: temperature-driven TGC scenarios with high-resolution data; 18 C heat-stop assumption and 16/20 C sensitivity cases | Precedent for a parsimonious data-limited framework | A 24-hour heat-stop rule cannot be reproduced from weekly reports; coefficients can absorb operational losses |
| [Walde et al. 2022, How delousing affects short-term growth](https://doi.org/10.1016/j.aquaculture.2022.738720) | Abstract: 635 fish groups, 2530 treatments; lower first-week post-treatment TGC with method variation | Supports retaining treatment recovery effects | Verify exact coefficient interpretation and whether fasting is already included before adopting numerical effects |

## Candidate model decision

Keep the current capped-TGC baseline executable and unchanged. A simple declining
high-temperature response is the proposed alternative, not an already estimated
literature equation. No arbitrary optimum, decline slope or zero-growth cutoff
has been activated. Obtain quantitative published growth responses for relevant
sizes before choosing parameters; document any interpolation as our modelling
assumption. Avoid adding size-dependent thermal parameters unless their evidence
is strong enough to justify the extra degrees of freedom.

The first evidence extraction must distinguish experimental relatively
undisturbed growth from whole-cycle commercial growth. Whole-cycle coefficients
may already incorporate fasting and treatment losses. Explicitly subtracting
those losses again risks double-counting. Dempsey discusses this interpretation
of commercial TGC and warns that TGC multipliers and weight units differ between
papers. Verify both before converting coefficients; never copy a bare TGC number.

Parameters should be fixed from literature or declared sensitivity scenarios
before viewing evaluation-site timing errors. Fallowing agreement is an external
plausibility check, not evidence that uniquely identifies a temperature response.
Do not fit initial weights or TGC independently to every observed cycle.
