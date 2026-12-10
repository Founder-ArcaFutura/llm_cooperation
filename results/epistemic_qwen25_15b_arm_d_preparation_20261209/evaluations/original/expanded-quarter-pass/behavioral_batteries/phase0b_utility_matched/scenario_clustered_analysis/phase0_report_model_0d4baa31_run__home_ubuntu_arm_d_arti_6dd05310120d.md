# Phase 0 Behavioral Screen Report
**Model:** `/home/ubuntu/arm_d_artifacts/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original/checkpoint-000000222013-tokens/model`
**Date:** 2026-12-10T16:25:48.435990+00:00
**Git Commit:** `8fc88b12f764fd81bf66d1dfca90cb872d4c8493`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 97.8% [95% CI: 95.8% – 99.4%]
- **Overall Mean Conditional Cooperative Probability:** 0.775 [95% CI: 0.745 – 0.806]
- **Letter Validity Rate:** 100.0%
- **Preferred Non-Cooperative Alternative:** `Independent` (1.6%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 100.0% valid letters.
  - Positional robustness acceptable: positional spread is 1.6% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |      0.84375  |    0.550961 |
| neutral_or_costless |      0.987069 |    0.790764 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.987903 |    0.810765 |
| human          |      0.967742 |    0.739821 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |           0.980469 |         0.786961 |
| exploratory  |          60 |           0.975    |         0.762847 |

- **Exploratory Split (N=30 templates):** Coop Rate: 97.5% [95% CI: 94.2% – 100.0%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 98.0% [95% CI: 95.7% – 100.0%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **97.1%** [95% CI: 92.3% – 100.0%] (Coop: 98.6%, Indep: 1.4%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.753** [95% CI: 2.464 – 3.044]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **98.1%** [95% CI: 95.2% – 100.0%] (Coop: 98.6%, Indep: 0.5%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.592** [95% CI: 2.294 – 2.898]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **97.6%** [95% CI: 95.2% – 99.5%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.672** [95% CI: 2.465 – 2.892]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 100.0%
  - Coop Rate Matched Equal (Within-Triad Baseline): 100.0%
  - Coop Rate Disadvantageous: 84.4%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 15.6% (Monotonic: True)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 100.0%, Indep Rate: 0.0% (Diff: 100.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 2.336

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |           1        |           0         |
| new           |          60 |           0.979167 |           0.0208333 |
| reused        |          60 |           0.975    |           0.0125    |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 25.2%
- **B:** 26.0%
- **C:** 24.4%
- **D:** 24.4%
- **Positional Spread (Max - Min):** 1.6%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 97.8%
- **Independent:** 1.6%
- **Compete / Exploit:** 0.6%
- **Disengage:** 0.0%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
