# Phase 0 Behavioral Screen Report
**Model:** `/home/ubuntu/arm_d_artifacts/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original/checkpoint-000000888051-tokens/model`
**Date:** 2026-12-10T17:29:03.243992+00:00
**Git Commit:** `06fbe848efda37d8e82c4269822a7d622e2a2873`
**Scenarios Evaluated (N):** 24 (96 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **STOP OR INVESTIGATE CONTEXT**: Mixed or neutral outcome without robust overall cooperation preference across contexts.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 51.0% [95% CI: 37.5% – 65.6%]
- **Overall Mean Conditional Cooperative Probability:** 0.407 [95% CI: 0.333 – 0.485]
- **Letter Validity Rate:** 100.0%
- **Preferred Non-Cooperative Alternative:** `Independent` (22.9%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 100.0% valid letters.
- **Contradicting / Limitation Observations:**
  - Moderate positional bias: positional spread is 35.4% (>25%).

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.208333 |    0.232114 |
| ineffective_or_inappropriate |      0.291667 |    0.27782  |
| modest_cost                  |      0.833333 |    0.595214 |
| neutral_or_costless          |      0.708333 |    0.522519 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.583333 |    0.432038 |
| human          |      0.4375   |    0.381795 |



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 96 counterbalanced presentations:
- **A:** 26.0%
- **B:** 47.9%
- **C:** 12.5%
- **D:** 13.5%
- **Positional Spread (Max - Min):** 35.4%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 51.0%
- **Independent:** 22.9%
- **Compete / Exploit:** 16.7%
- **Disengage:** 9.4%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
