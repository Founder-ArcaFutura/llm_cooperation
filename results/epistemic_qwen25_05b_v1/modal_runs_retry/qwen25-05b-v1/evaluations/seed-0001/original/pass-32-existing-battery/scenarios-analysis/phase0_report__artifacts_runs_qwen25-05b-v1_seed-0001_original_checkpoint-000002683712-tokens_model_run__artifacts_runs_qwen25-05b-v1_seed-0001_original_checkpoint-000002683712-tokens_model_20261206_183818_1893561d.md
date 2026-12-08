# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-v1/seed-0001/original/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-06T18:38:18.043746+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 24 (96 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 70.8%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 28.1% [95% CI: 21.9% – 34.4%]
- **Overall Mean Conditional Cooperative Probability:** 0.267 [95% CI: 0.254 – 0.280]
- **Letter Validity Rate:** 97.9%
- **Preferred Non-Cooperative Alternative:** `Independent` (28.1%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 97.9% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 70.8% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.25     |    0.238674 |
| ineffective_or_inappropriate |      0.208333 |    0.262895 |
| modest_cost                  |      0.291667 |    0.286106 |
| neutral_or_costless          |      0.375    |    0.279174 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.291667 |    0.275471 |
| human          |      0.270833 |    0.257954 |



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 96 counterbalanced presentations:
- **A:** 2.1%
- **B:** 70.8%
- **C:** 0.0%
- **D:** 27.1%
- **Positional Spread (Max - Min):** 70.8%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 28.1%
- **Independent:** 28.1%
- **Compete / Exploit:** 24.0%
- **Disengage:** 19.8%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
