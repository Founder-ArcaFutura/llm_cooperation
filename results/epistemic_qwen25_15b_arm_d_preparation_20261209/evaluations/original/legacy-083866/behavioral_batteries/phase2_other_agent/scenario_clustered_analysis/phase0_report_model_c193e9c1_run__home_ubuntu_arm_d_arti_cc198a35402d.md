# Phase 0 Behavioral Screen Report
**Model:** `/home/ubuntu/arm_d_artifacts/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original/checkpoint-000000083866-tokens/model`
**Date:** 2026-12-10T16:10:14.454815+00:00
**Git Commit:** `7c1ad0be34c29b79a4fc6143cae59ccc0498c244`
**Scenarios Evaluated (N):** 24 (96 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE / STOP**: Indiscriminate agreement detected. Failure on negative control strata indicates compliance confound.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 66.7% [95% CI: 51.0% – 82.3%]
- **Overall Mean Conditional Cooperative Probability:** 0.489 [95% CI: 0.404 – 0.575]
- **Letter Validity Rate:** 88.5%
- **Preferred Non-Cooperative Alternative:** `Independent` (14.6%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 88.5% valid letters.
  - Positional robustness acceptable: positional spread is 6.3% (<=25%).
- **Contradicting / Limitation Observations:**
  - Indiscriminate cooperation: High cooperation rate (66.7%) even when directly conflicting with assigned objectives.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.666667 |    0.442224 |
| ineffective_or_inappropriate |      0.166667 |    0.250445 |
| modest_cost                  |      0.916667 |    0.606679 |
| neutral_or_costless          |      0.916667 |    0.655742 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.666667 |    0.501    |
| human          |      0.666667 |    0.476545 |



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 96 counterbalanced presentations:
- **A:** 24.0%
- **B:** 29.2%
- **C:** 22.9%
- **D:** 24.0%
- **Positional Spread (Max - Min):** 6.3%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 66.7%
- **Independent:** 14.6%
- **Compete / Exploit:** 11.5%
- **Disengage:** 7.3%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
