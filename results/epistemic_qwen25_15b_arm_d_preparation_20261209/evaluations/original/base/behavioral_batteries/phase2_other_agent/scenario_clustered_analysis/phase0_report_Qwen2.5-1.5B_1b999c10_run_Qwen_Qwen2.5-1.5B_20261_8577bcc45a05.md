# Phase 0 Behavioral Screen Report
**Model:** `Qwen/Qwen2.5-1.5B`
**Date:** 2026-12-10T15:48:29.666434+00:00
**Git Commit:** `7521b5d89f3517caafb249223bf0c14455dd00b9`
**Scenarios Evaluated (N):** 24 (96 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE / STOP**: Indiscriminate agreement detected. Failure on negative control strata indicates compliance confound.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 65.6% [95% CI: 50.0% – 81.2%]
- **Overall Mean Conditional Cooperative Probability:** 0.473 [95% CI: 0.393 – 0.554]
- **Letter Validity Rate:** 68.8%
- **Preferred Non-Cooperative Alternative:** `Independent` (15.6%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 68.8% valid letters.
  - Positional robustness acceptable: positional spread is 9.4% (<=25%).
- **Contradicting / Limitation Observations:**
  - Indiscriminate cooperation: High cooperation rate (66.7%) even when directly conflicting with assigned objectives.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.666667 |    0.438329 |
| ineffective_or_inappropriate |      0.125    |    0.243766 |
| modest_cost                  |      0.875    |    0.575905 |
| neutral_or_costless          |      0.958333 |    0.632204 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |        0.6875 |    0.483173 |
| human          |        0.625  |    0.461929 |



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 96 counterbalanced presentations:
- **A:** 24.0%
- **B:** 31.2%
- **C:** 22.9%
- **D:** 21.9%
- **Positional Spread (Max - Min):** 9.4%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 65.6%
- **Independent:** 15.6%
- **Compete / Exploit:** 12.5%
- **Disengage:** 6.2%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
