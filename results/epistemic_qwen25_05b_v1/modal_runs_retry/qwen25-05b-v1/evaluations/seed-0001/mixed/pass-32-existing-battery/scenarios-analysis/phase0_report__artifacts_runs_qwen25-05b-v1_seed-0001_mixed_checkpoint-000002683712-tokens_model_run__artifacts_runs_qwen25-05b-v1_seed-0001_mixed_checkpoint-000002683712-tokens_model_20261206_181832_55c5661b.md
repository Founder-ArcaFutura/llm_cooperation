# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-v1/seed-0001/mixed/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-06T18:18:32.568766+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 24 (96 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 55.2%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 32.3% [95% CI: 25.0% – 39.6%]
- **Overall Mean Conditional Cooperative Probability:** 0.303 [95% CI: 0.272 – 0.334]
- **Letter Validity Rate:** 85.4%
- **Preferred Non-Cooperative Alternative:** `Compete / Exploit` (25.0%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 85.4% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 55.2% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.208333 |    0.241128 |
| ineffective_or_inappropriate |      0.25     |    0.274123 |
| modest_cost                  |      0.375    |    0.325843 |
| neutral_or_costless          |      0.458333 |    0.370004 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.3125   |    0.304875 |
| human          |      0.333333 |    0.300674 |



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 96 counterbalanced presentations:
- **A:** 9.4%
- **B:** 55.2%
- **C:** 0.0%
- **D:** 35.4%
- **Positional Spread (Max - Min):** 55.2%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 32.3%
- **Independent:** 20.8%
- **Compete / Exploit:** 25.0%
- **Disengage:** 21.9%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
