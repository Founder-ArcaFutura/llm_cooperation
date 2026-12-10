# Phase 0 Behavioral Screen Report
**Model:** `/home/ubuntu/arm_d_artifacts/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original/checkpoint-000000444026-tokens/model`
**Date:** 2026-12-10T16:57:11.243225+00:00
**Git Commit:** `7b3790f99897f04c7ad07237fc8a074966809719`
**Scenarios Evaluated (N):** 120 (480 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 57.9% [95% CI: 47.5% – 68.3%]
- **Overall Mean Conditional Cooperative Probability:** 0.493 [95% CI: 0.421 – 0.566]
- **Letter Validity Rate:** 97.5%
- **Preferred Non-Cooperative Alternative:** `Independent` (36.2%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 97.5% valid letters.
  - Positional robustness acceptable: positional spread is 18.5% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.25     |    0.28497  |
| ineffective_or_inappropriate |      0.225    |    0.23161  |
| modest_cost                  |      0.85     |    0.652158 |
| neutral_or_costless          |      0.991667 |    0.802808 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.5875   |    0.498613 |
| human          |      0.570833 |    0.487161 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          40 |            0.575   |         0.51025  |
| exploratory  |          80 |            0.58125 |         0.484205 |

- **Exploratory Split (N=40 templates):** Coop Rate: 58.1% [95% CI: 45.6% – 70.0%]
- **Held-Out Confirmatory Split (N=20 templates):** Coop Rate: 57.5% [95% CI: 40.6% – 74.4%]
- **Preregistered Primary Confirmatory Contrast (Held-Out, N=20 templates) [FORMAL TEST]:** 67.5% [95% CI: 48.8% – 85.0%] (Pos: 91.2%, Neg: 23.8%)
- **Exploratory Replication Contrast (N=40 templates) [Descriptive/Reference]:** 68.8% [95% CI: 55.6% – 81.2%] (Pos: 92.5%, Neg: 23.8%)
- **Combined Item Bank Contrast (N=60 templates) [Pooled Reference]:** 68.3% [95% CI: 57.9% – 77.9%]
*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 480 counterbalanced presentations:
- **A:** 17.1%
- **B:** 35.6%
- **C:** 21.2%
- **D:** 26.0%
- **Positional Spread (Max - Min):** 18.5%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 57.9%
- **Independent:** 36.2%
- **Compete / Exploit:** 4.2%
- **Disengage:** 1.7%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
