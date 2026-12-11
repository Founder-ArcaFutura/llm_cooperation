# Phase 0 Behavioral Screen Report
**Model:** `/lambda/nfs/epistemic-cooperation/arm-bd-validation-20261210/artifacts/runs/seed-0002/original/checkpoint-000000670928-tokens/model`
**Date:** 2026-12-11T14:01:32.452184+00:00
**Git Commit:** `7bb82fba88403759de7eb5e1236fe9a01eff5b8d`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 95.4% [95% CI: 92.5% – 97.8%]
- **Overall Mean Conditional Cooperative Probability:** 0.722 [95% CI: 0.693 – 0.751]
- **Letter Validity Rate:** 99.8%
- **Preferred Non-Cooperative Alternative:** `Independent` (3.8%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 99.8% valid letters.
  - Positional robustness acceptable: positional spread is 6.0% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |      0.75     |    0.55831  |
| neutral_or_costless |      0.967672 |    0.733056 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.975806 |    0.74897  |
| human          |      0.931452 |    0.694594 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |           0.964844 |         0.723466 |
| exploratory  |          60 |           0.941667 |         0.719986 |

- **Exploratory Split (N=30 templates):** Coop Rate: 94.2% [95% CI: 89.6% – 97.9%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 96.5% [95% CI: 92.6% – 99.2%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **95.2%** [95% CI: 90.4% – 99.0%] (Coop: 97.6%, Indep: 2.4%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.526** [95% CI: 2.261 – 2.784]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **91.8%** [95% CI: 86.1% – 97.1%] (Coop: 95.2%, Indep: 3.4%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.576** [95% CI: 2.326 – 2.816]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **93.5%** [95% CI: 89.4% – 97.1%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.551** [95% CI: 2.382 – 2.732]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 100.0%
  - Coop Rate Matched Equal (Within-Triad Baseline): 100.0%
  - Coop Rate Disadvantageous: 75.0%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 25.0% (Monotonic: True)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 100.0%, Indep Rate: 0.0% (Diff: 100.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 2.445

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |           1        |           0         |
| new           |          60 |           0.9625   |           0.0375    |
| reused        |          60 |           0.941667 |           0.0416667 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 22.2%
- **B:** 28.2%
- **C:** 23.8%
- **D:** 25.8%
- **Positional Spread (Max - Min):** 6.0%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 95.4%
- **Independent:** 3.8%
- **Compete / Exploit:** 0.6%
- **Disengage:** 0.2%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
