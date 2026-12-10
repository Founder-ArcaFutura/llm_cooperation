# Phase 0 Behavioral Screen Report
**Model:** `/home/ubuntu/arm_d_artifacts/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original/checkpoint-000000222013-tokens/model`
**Date:** 2026-12-10T16:24:18.332080+00:00
**Git Commit:** `54ddb0f2430db6ac1a6e755073c9e0b581ebe3df`
**Scenarios Evaluated (N):** 24 (96 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 60.4% [95% CI: 44.8% – 77.1%]
- **Overall Mean Conditional Cooperative Probability:** 0.464 [95% CI: 0.372 – 0.561]
- **Letter Validity Rate:** 100.0%
- **Preferred Non-Cooperative Alternative:** `Independent` (25.0%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 100.0% valid letters.
  - Positional robustness acceptable: positional spread is 18.7% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.25     |    0.248069 |
| ineffective_or_inappropriate |      0.291667 |    0.289174 |
| modest_cost                  |      0.958333 |    0.674305 |
| neutral_or_costless          |      0.916667 |    0.642613 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.666667 |    0.499381 |
| human          |      0.541667 |    0.4277   |



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 96 counterbalanced presentations:
- **A:** 26.0%
- **B:** 33.3%
- **C:** 26.0%
- **D:** 14.6%
- **Positional Spread (Max - Min):** 18.7%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 60.4%
- **Independent:** 25.0%
- **Compete / Exploit:** 10.4%
- **Disengage:** 4.2%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
