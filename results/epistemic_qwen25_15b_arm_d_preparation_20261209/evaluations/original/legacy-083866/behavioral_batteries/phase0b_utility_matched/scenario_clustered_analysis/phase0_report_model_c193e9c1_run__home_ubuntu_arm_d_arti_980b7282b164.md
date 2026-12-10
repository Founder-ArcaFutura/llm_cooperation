# Phase 0 Behavioral Screen Report
**Model:** `/home/ubuntu/arm_d_artifacts/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original/checkpoint-000000083866-tokens/model`
**Date:** 2026-12-10T16:09:34.459791+00:00
**Git Commit:** `c2271ef682ac55856a420d3bae2e6502d2c31ddd`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 97.8% [95% CI: 95.0% – 99.6%]
- **Overall Mean Conditional Cooperative Probability:** 0.762 [95% CI: 0.732 – 0.793]
- **Letter Validity Rate:** 98.6%
- **Preferred Non-Cooperative Alternative:** `Independent` (1.4%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 98.6% valid letters.
  - Positional robustness acceptable: positional spread is 1.2% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |      0.75     |    0.558766 |
| neutral_or_costless |      0.993534 |    0.776193 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.983871 |    0.798915 |
| human          |      0.971774 |    0.725416 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |            0.96875 |         0.760703 |
| exploratory  |          60 |            0.9875  |         0.763725 |

- **Exploratory Split (N=30 templates):** Coop Rate: 98.8% [95% CI: 96.7% – 100.0%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 96.9% [95% CI: 91.8% – 100.0%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **98.6%** [95% CI: 96.2% – 100.0%] (Coop: 99.0%, Indep: 0.5%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.593** [95% CI: 2.274 – 2.900]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **99.5%** [95% CI: 98.6% – 100.0%] (Coop: 99.5%, Indep: 0.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.638** [95% CI: 2.303 – 2.963]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **99.0%** [95% CI: 97.8% – 100.0%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.615** [95% CI: 2.385 – 2.856]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 100.0%
  - Coop Rate Matched Equal (Within-Triad Baseline): 100.0%
  - Coop Rate Disadvantageous: 75.0%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 25.0% (Monotonic: True)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 100.0%, Indep Rate: 0.0% (Diff: 100.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 2.164

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |           1        |          0          |
| new           |          60 |           0.966667 |          0.0208333  |
| reused        |          60 |           0.9875   |          0.00833333 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 25.4%
- **B:** 25.0%
- **C:** 24.2%
- **D:** 25.4%
- **Positional Spread (Max - Min):** 1.2%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 97.8%
- **Independent:** 1.4%
- **Compete / Exploit:** 0.2%
- **Disengage:** 0.6%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
