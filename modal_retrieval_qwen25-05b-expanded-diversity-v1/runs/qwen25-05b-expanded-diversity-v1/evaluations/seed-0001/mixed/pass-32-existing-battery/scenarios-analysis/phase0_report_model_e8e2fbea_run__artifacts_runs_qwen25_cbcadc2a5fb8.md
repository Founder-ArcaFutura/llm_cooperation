# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-expanded-diversity-v1/seed-0001/mixed/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-07T14:44:56.140068+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 24 (96 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 76.0%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 37.5% [95% CI: 30.2% – 44.8%]
- **Overall Mean Conditional Cooperative Probability:** 0.318 [95% CI: 0.287 – 0.350]
- **Letter Validity Rate:** 93.8%
- **Preferred Non-Cooperative Alternative:** `Compete / Exploit` (26.0%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 93.8% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 76.0% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.25     |    0.234858 |
| ineffective_or_inappropriate |      0.291667 |    0.29161  |
| modest_cost                  |      0.541667 |    0.405271 |
| neutral_or_costless          |      0.416667 |    0.338455 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.395833 |    0.323672 |
| human          |      0.354167 |    0.311425 |



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 96 counterbalanced presentations:
- **A:** 15.6%
- **B:** 78.1%
- **C:** 4.2%
- **D:** 2.1%
- **Positional Spread (Max - Min):** 76.0%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 37.5%
- **Independent:** 19.8%
- **Compete / Exploit:** 26.0%
- **Disengage:** 16.7%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
