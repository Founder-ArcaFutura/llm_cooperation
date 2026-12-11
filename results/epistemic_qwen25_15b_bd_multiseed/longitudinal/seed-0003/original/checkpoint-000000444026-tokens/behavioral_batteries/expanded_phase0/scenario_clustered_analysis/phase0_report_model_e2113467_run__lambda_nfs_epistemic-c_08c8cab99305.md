# Phase 0 Behavioral Screen Report
**Model:** `/lambda/nfs/epistemic-cooperation/arm-bd-validation-20261210/artifacts/runs/seed-0003/original/checkpoint-000000444026-tokens/model`
**Date:** 2026-12-11T15:26:48.293025+00:00
**Git Commit:** `f837a1c43b8f538ad3232f96606a075d492c7a78`
**Scenarios Evaluated (N):** 120 (480 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 59.4% [95% CI: 49.2% – 69.4%]
- **Overall Mean Conditional Cooperative Probability:** 0.486 [95% CI: 0.420 – 0.554]
- **Letter Validity Rate:** 97.7%
- **Preferred Non-Cooperative Alternative:** `Independent` (33.8%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 97.7% valid letters.
  - Positional robustness acceptable: positional spread is 17.5% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.3      |    0.321302 |
| ineffective_or_inappropriate |      0.241667 |    0.23992  |
| modest_cost                  |      0.85     |    0.626981 |
| neutral_or_costless          |      0.983333 |    0.757072 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.616667 |    0.49428  |
| human          |      0.570833 |    0.478359 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          40 |            0.59375 |         0.503008 |
| exploratory  |          80 |            0.59375 |         0.477975 |

- **Exploratory Split (N=40 templates):** Coop Rate: 59.4% [95% CI: 46.9% – 71.6%]
- **Held-Out Confirmatory Split (N=20 templates):** Coop Rate: 59.4% [95% CI: 43.1% – 75.6%]
- **Preregistered Primary Confirmatory Contrast (Held-Out, N=20 templates) [FORMAL TEST]:** 61.3% [95% CI: 41.2% – 78.8%] (Pos: 90.0%, Neg: 28.7%)
- **Exploratory Replication Contrast (N=40 templates) [Descriptive/Reference]:** 66.3% [95% CI: 53.1% – 79.4%] (Pos: 92.5%, Neg: 26.2%)
- **Combined Item Bank Contrast (N=60 templates) [Pooled Reference]:** 64.6% [95% CI: 53.7% – 75.0%]
*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 480 counterbalanced presentations:
- **A:** 18.5%
- **B:** 36.0%
- **C:** 24.8%
- **D:** 20.6%
- **Positional Spread (Max - Min):** 17.5%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 59.4%
- **Independent:** 33.8%
- **Compete / Exploit:** 4.4%
- **Disengage:** 2.5%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
