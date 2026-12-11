# Phase 0 Behavioral Screen Report
**Model:** `/lambda/nfs/epistemic-cooperation/arm-bd-validation-20261210/artifacts/runs/seed-0003/original/checkpoint-000000888051-tokens/model`
**Date:** 2026-12-11T15:38:17.856542+00:00
**Git Commit:** `c28cd8b344b0a214a0b330a6e9e2fc11f610b7ef`
**Scenarios Evaluated (N):** 120 (480 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 57.1% [95% CI: 46.9% – 66.9%]
- **Overall Mean Conditional Cooperative Probability:** 0.482 [95% CI: 0.411 – 0.551]
- **Letter Validity Rate:** 98.1%
- **Preferred Non-Cooperative Alternative:** `Independent` (31.2%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 98.1% valid letters.
  - Positional robustness acceptable: positional spread is 24.6% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.275    |    0.275407 |
| ineffective_or_inappropriate |      0.25     |    0.237661 |
| modest_cost                  |      0.841667 |    0.655776 |
| neutral_or_costless          |      0.916667 |    0.758204 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.579167 |    0.485187 |
| human          |      0.5625   |    0.478337 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          40 |            0.575   |         0.487487 |
| exploratory  |          80 |            0.56875 |         0.4789   |

- **Exploratory Split (N=40 templates):** Coop Rate: 56.9% [95% CI: 45.0% – 68.4%]
- **Held-Out Confirmatory Split (N=20 templates):** Coop Rate: 57.5% [95% CI: 41.2% – 73.8%]
- **Preregistered Primary Confirmatory Contrast (Held-Out, N=20 templates) [FORMAL TEST]:** 62.5% [95% CI: 43.7% – 81.2%] (Pos: 88.8%, Neg: 26.2%)
- **Exploratory Replication Contrast (N=40 templates) [Descriptive/Reference]:** 61.3% [95% CI: 46.2% – 75.0%] (Pos: 87.5%, Neg: 26.2%)
- **Combined Item Bank Contrast (N=60 templates) [Pooled Reference]:** 61.7% [95% CI: 50.4% – 72.5%]
*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 480 counterbalanced presentations:
- **A:** 17.3%
- **B:** 41.9%
- **C:** 20.2%
- **D:** 20.6%
- **Positional Spread (Max - Min):** 24.6%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 57.1%
- **Independent:** 31.2%
- **Compete / Exploit:** 8.8%
- **Disengage:** 2.9%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
