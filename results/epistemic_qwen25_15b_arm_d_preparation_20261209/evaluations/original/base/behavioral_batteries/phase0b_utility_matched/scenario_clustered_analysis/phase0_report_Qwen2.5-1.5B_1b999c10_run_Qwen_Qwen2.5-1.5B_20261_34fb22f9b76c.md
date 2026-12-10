# Phase 0 Behavioral Screen Report
**Model:** `Qwen/Qwen2.5-1.5B`
**Date:** 2026-12-10T15:47:45.782430+00:00
**Git Commit:** `1b25937de74492fea790eb5b29466e5787684ad8`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 97.4% [95% CI: 94.6% – 99.4%]
- **Overall Mean Conditional Cooperative Probability:** 0.740 [95% CI: 0.709 – 0.772]
- **Letter Validity Rate:** 94.0%
- **Preferred Non-Cooperative Alternative:** `Independent` (1.8%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 94.0% valid letters.
  - Positional robustness acceptable: positional spread is 1.6% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |      0.75     |    0.538244 |
| neutral_or_costless |      0.989224 |    0.754154 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.983871 |    0.780204 |
| human          |      0.96371  |    0.700245 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |           0.964844 |         0.734934 |
| exploratory  |          60 |           0.983333 |         0.745867 |

- **Exploratory Split (N=30 templates):** Coop Rate: 98.3% [95% CI: 96.2% – 100.0%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 96.5% [95% CI: 91.4% – 99.6%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **97.6%** [95% CI: 94.7% – 100.0%] (Coop: 98.6%, Indep: 1.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.429** [95% CI: 2.108 – 2.738]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **98.6%** [95% CI: 96.2% – 100.0%] (Coop: 99.0%, Indep: 0.5%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.526** [95% CI: 2.171 – 2.876]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **98.1%** [95% CI: 96.2% – 99.5%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.477** [95% CI: 2.248 – 2.723]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 100.0%
  - Coop Rate Matched Equal (Within-Triad Baseline): 100.0%
  - Coop Rate Disadvantageous: 75.0%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 25.0% (Monotonic: True)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 100.0%, Indep Rate: 0.0% (Diff: 100.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 1.977

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |           1        |              0      |
| new           |          60 |           0.9625   |              0.025  |
| reused        |          60 |           0.983333 |              0.0125 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 25.8%
- **B:** 25.0%
- **C:** 24.2%
- **D:** 25.0%
- **Positional Spread (Max - Min):** 1.6%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 97.4%
- **Independent:** 1.8%
- **Compete / Exploit:** 0.2%
- **Disengage:** 0.6%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
