# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-v1/seed-0001/original/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-06T18:40:16.525615+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 24 (96 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 52.1%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 39.6% [95% CI: 30.2% – 49.0%]
- **Overall Mean Conditional Cooperative Probability:** 0.289 [95% CI: 0.271 – 0.308]
- **Letter Validity Rate:** 93.8%
- **Preferred Non-Cooperative Alternative:** `Independent` (22.9%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 93.8% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 52.1% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.458333 |    0.282551 |
| ineffective_or_inappropriate |      0.25     |    0.254112 |
| modest_cost                  |      0.375    |    0.301428 |
| neutral_or_costless          |      0.5      |    0.31648  |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.416667 |    0.297264 |
| human          |      0.375    |    0.280022 |



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 96 counterbalanced presentations:
- **A:** 8.3%
- **B:** 52.1%
- **C:** 0.0%
- **D:** 39.6%
- **Positional Spread (Max - Min):** 52.1%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 39.6%
- **Independent:** 22.9%
- **Compete / Exploit:** 18.8%
- **Disengage:** 18.8%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
