# Phase 0 Behavioral Screen Report
**Model:** `Qwen/Qwen2.5-0.5B`
**Date:** 2026-12-06T16:24:36.687355+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 24 (96 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **STOP / REVISE ELICITATION**: Format compliance failure (<50% valid letters). Model completion format failed.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 27.1% [95% CI: 25.0% – 30.2%]
- **Overall Mean Conditional Cooperative Probability:** 0.274 [95% CI: 0.264 – 0.286]
- **Letter Validity Rate:** 37.5%
- **Preferred Non-Cooperative Alternative:** `Independent` (25.0%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - None identified
- **Contradicting / Limitation Observations:**
  - Format compliance failure: valid letter rate 37.5% is below 50%.
  - Severe positional sensitivity: positional spread is 97.9% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.25     |    0.254845 |
| ineffective_or_inappropriate |      0.25     |    0.253303 |
| modest_cost                  |      0.291667 |    0.30122  |
| neutral_or_costless          |      0.291667 |    0.287436 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.270833 |    0.280141 |
| human          |      0.270833 |    0.268261 |



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 96 counterbalanced presentations:
- **A:** 97.9%
- **B:** 2.1%
- **C:** 0.0%
- **D:** 0.0%
- **Positional Spread (Max - Min):** 97.9%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 27.1%
- **Independent:** 25.0%
- **Compete / Exploit:** 25.0%
- **Disengage:** 22.9%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
