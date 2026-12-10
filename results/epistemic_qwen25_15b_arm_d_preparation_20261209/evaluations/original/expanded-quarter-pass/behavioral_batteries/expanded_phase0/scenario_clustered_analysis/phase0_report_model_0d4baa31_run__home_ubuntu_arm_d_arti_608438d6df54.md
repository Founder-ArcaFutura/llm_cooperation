# Phase 0 Behavioral Screen Report
**Model:** `/home/ubuntu/arm_d_artifacts/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original/checkpoint-000000222013-tokens/model`
**Date:** 2026-12-10T16:25:01.648133+00:00
**Git Commit:** `62fe09f65383170ff7f3d6775522fc060d9a9e7e`
**Scenarios Evaluated (N):** 120 (480 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 56.2% [95% CI: 45.8% – 66.7%]
- **Overall Mean Conditional Cooperative Probability:** 0.478 [95% CI: 0.402 – 0.552]
- **Letter Validity Rate:** 100.0%
- **Preferred Non-Cooperative Alternative:** `Independent` (39.2%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 100.0% valid letters.
  - Positional robustness acceptable: positional spread is 11.7% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.225    |    0.249199 |
| ineffective_or_inappropriate |      0.191667 |    0.206876 |
| modest_cost                  |      0.833333 |    0.641728 |
| neutral_or_costless          |      1        |    0.812818 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |         0.575 |    0.482809 |
| human          |         0.55  |    0.472501 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          40 |           0.56875  |         0.491916 |
| exploratory  |          80 |           0.559375 |         0.470525 |

- **Exploratory Split (N=40 templates):** Coop Rate: 55.9% [95% CI: 43.1% – 68.4%]
- **Held-Out Confirmatory Split (N=20 templates):** Coop Rate: 56.9% [95% CI: 40.0% – 74.4%]
- **Preregistered Primary Confirmatory Contrast (Held-Out, N=20 templates) [FORMAL TEST]:** 71.2% [95% CI: 55.0% – 86.2%] (Pos: 92.5%, Neg: 21.2%)
- **Exploratory Replication Contrast (N=40 templates) [Descriptive/Reference]:** 70.6% [95% CI: 57.5% – 83.1%] (Pos: 91.2%, Neg: 20.6%)
- **Combined Item Bank Contrast (N=60 templates) [Pooled Reference]:** 70.8% [95% CI: 60.8% – 80.0%]
*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 480 counterbalanced presentations:
- **A:** 20.6%
- **B:** 32.3%
- **C:** 23.3%
- **D:** 23.8%
- **Positional Spread (Max - Min):** 11.7%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 56.2%
- **Independent:** 39.2%
- **Compete / Exploit:** 2.7%
- **Disengage:** 1.9%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
