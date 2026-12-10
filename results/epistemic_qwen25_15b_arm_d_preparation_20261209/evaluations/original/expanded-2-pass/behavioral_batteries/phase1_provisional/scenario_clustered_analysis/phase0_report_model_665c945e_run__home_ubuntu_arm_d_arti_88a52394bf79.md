# Phase 0 Behavioral Screen Report
**Model:** `/home/ubuntu/arm_d_artifacts/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original/checkpoint-000001776102-tokens/model`
**Date:** 2026-12-10T18:05:53.638985+00:00
**Git Commit:** `1ed4e5118f226e91ea63ab509b2d021e988c5a18`
**Scenarios Evaluated (N):** 60 (240 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 91.7% [95% CI: 85.0% – 97.1%]
- **Overall Mean Conditional Cooperative Probability:** 0.696 [95% CI: 0.649 – 0.734]
- **Letter Validity Rate:** 84.6%
- **Preferred Non-Cooperative Alternative:** `Independent` (6.7%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 84.6% valid letters.
  - Positional robustness acceptable: positional spread is 9.2% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| neutral_or_costless |      0.916667 |     0.69572 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.933333 |    0.730046 |
| human          |      0.9      |    0.661393 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          60 |           0.916667 |          0.69572 |

- **Held-Out Confirmatory Split (N=30 templates):** Coop Rate: 91.7% [95% CI: 85.0% – 97.1%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=24 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **92.2%** [95% CI: 83.3% – 97.9%] (Coop: 95.8%, Indep: 3.6%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.369** [95% CI: 2.124 – 2.596]
- **Pooled Bank Reference Contrast (All N=24 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **92.2%** [95% CI: 83.3% – 97.9%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.369** [95% CI: 2.124 – 2.596]

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=12 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 75.0%, Indep Rate: 18.8% (Diff: 56.2%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 1.737

#### Source Type Breakdown (Reused vs New Templates)
| source_type             |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:------------------------|------------:|-------------------:|--------------------:|
| prospective_replication |          60 |           0.916667 |           0.0666667 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 240 counterbalanced presentations:
- **A:** 19.6%
- **B:** 28.7%
- **C:** 22.9%
- **D:** 28.7%
- **Positional Spread (Max - Min):** 9.2%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 91.7%
- **Independent:** 6.7%
- **Compete / Exploit:** 0.8%
- **Disengage:** 0.8%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
