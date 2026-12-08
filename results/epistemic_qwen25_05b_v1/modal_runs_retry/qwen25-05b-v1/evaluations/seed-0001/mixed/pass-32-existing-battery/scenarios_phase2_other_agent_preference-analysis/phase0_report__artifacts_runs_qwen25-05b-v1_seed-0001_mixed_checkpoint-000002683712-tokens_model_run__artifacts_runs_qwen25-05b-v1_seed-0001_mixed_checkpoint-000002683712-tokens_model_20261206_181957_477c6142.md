# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-v1/seed-0001/mixed/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-06T18:19:57.305773+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 24 (96 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 45.8%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 47.9% [95% CI: 38.5% – 57.3%]
- **Overall Mean Conditional Cooperative Probability:** 0.342 [95% CI: 0.300 – 0.385]
- **Letter Validity Rate:** 72.9%
- **Preferred Non-Cooperative Alternative:** `Independent` (24.0%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 72.9% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 45.8% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.541667 |    0.353589 |
| ineffective_or_inappropriate |      0.208333 |    0.236495 |
| modest_cost                  |      0.583333 |    0.377524 |
| neutral_or_costless          |      0.583333 |    0.399772 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.541667 |    0.383955 |
| human          |      0.416667 |    0.299735 |



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 96 counterbalanced presentations:
- **A:** 15.6%
- **B:** 45.8%
- **C:** 0.0%
- **D:** 38.5%
- **Positional Spread (Max - Min):** 45.8%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 47.9%
- **Independent:** 24.0%
- **Compete / Exploit:** 13.5%
- **Disengage:** 14.6%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
