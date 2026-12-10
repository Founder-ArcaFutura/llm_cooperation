# Phase 0 Behavioral Screen Report
**Model:** `/home/ubuntu/arm_d_artifacts/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original/checkpoint-000000335464-tokens/model`
**Date:** 2026-12-10T16:41:07.027057+00:00
**Git Commit:** `bdc4321b51bec5eaa6c219438dcf8082489c6c9e`
**Scenarios Evaluated (N):** 120 (480 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 58.1% [95% CI: 47.5% – 68.5%]
- **Overall Mean Conditional Cooperative Probability:** 0.497 [95% CI: 0.423 – 0.571]
- **Letter Validity Rate:** 99.6%
- **Preferred Non-Cooperative Alternative:** `Independent` (36.2%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 99.6% valid letters.
  - Positional robustness acceptable: positional spread is 13.3% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.241667 |    0.284943 |
| ineffective_or_inappropriate |      0.225    |    0.234018 |
| modest_cost                  |      0.858333 |    0.654356 |
| neutral_or_costless          |      1        |    0.814697 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.591667 |    0.502799 |
| human          |      0.570833 |    0.491208 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          40 |           0.6      |         0.513753 |
| exploratory  |          80 |           0.571875 |         0.488629 |

- **Exploratory Split (N=40 templates):** Coop Rate: 57.2% [95% CI: 44.4% – 69.7%]
- **Held-Out Confirmatory Split (N=20 templates):** Coop Rate: 60.0% [95% CI: 43.7% – 76.2%]
- **Preregistered Primary Confirmatory Contrast (Held-Out, N=20 templates) [FORMAL TEST]:** 65.0% [95% CI: 46.2% – 82.5%] (Pos: 92.5%, Neg: 27.5%)
- **Exploratory Replication Contrast (N=40 templates) [Descriptive/Reference]:** 71.9% [95% CI: 58.8% – 83.8%] (Pos: 93.1%, Neg: 21.2%)
- **Combined Item Bank Contrast (N=60 templates) [Pooled Reference]:** 69.6% [95% CI: 59.2% – 79.2%]
*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 480 counterbalanced presentations:
- **A:** 19.8%
- **B:** 33.1%
- **C:** 22.1%
- **D:** 25.0%
- **Positional Spread (Max - Min):** 13.3%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 58.1%
- **Independent:** 36.2%
- **Compete / Exploit:** 4.2%
- **Disengage:** 1.5%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
