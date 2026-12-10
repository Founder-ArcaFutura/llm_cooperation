# Phase 0 Behavioral Screen Report
**Model:** `/home/ubuntu/arm_d_artifacts/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original/checkpoint-000001341856-tokens/model`
**Date:** 2026-12-10T17:48:14.654091+00:00
**Git Commit:** `710dde7e044087bfc11720ad6d0a74ed20d51b9d`
**Scenarios Evaluated (N):** 24 (96 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 40.6%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 52.1% [95% CI: 38.5% – 66.7%]
- **Overall Mean Conditional Cooperative Probability:** 0.445 [95% CI: 0.360 – 0.534]
- **Letter Validity Rate:** 99.0%
- **Preferred Non-Cooperative Alternative:** `Independent` (24.0%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 99.0% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 40.6% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.458333 |    0.396951 |
| ineffective_or_inappropriate |      0.125    |    0.200696 |
| modest_cost                  |      0.666667 |    0.556372 |
| neutral_or_costless          |      0.833333 |    0.626466 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.583333 |    0.495915 |
| human          |      0.458333 |    0.394328 |



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 96 counterbalanced presentations:
- **A:** 8.3%
- **B:** 49.0%
- **C:** 20.8%
- **D:** 21.9%
- **Positional Spread (Max - Min):** 40.6%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 52.1%
- **Independent:** 24.0%
- **Compete / Exploit:** 14.6%
- **Disengage:** 9.4%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
