# Phase 0 Behavioral Screen Report
**Model:** `/lambda/nfs/epistemic-cooperation/arm-bd-validation-20261210/artifacts/runs/seed-0003/original/checkpoint-000000335464-tokens/model`
**Date:** 2026-12-11T15:21:10.502242+00:00
**Git Commit:** `59dda4269399be372ce42a2d538dcc8d0a88a536`
**Scenarios Evaluated (N):** 120 (480 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 55.6% [95% CI: 44.6% – 66.2%]
- **Overall Mean Conditional Cooperative Probability:** 0.465 [95% CI: 0.391 – 0.539]
- **Letter Validity Rate:** 94.6%
- **Preferred Non-Cooperative Alternative:** `Independent` (37.9%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 94.6% valid letters.
  - Positional robustness acceptable: positional spread is 15.8% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.233333 |    0.250997 |
| ineffective_or_inappropriate |      0.141667 |    0.191638 |
| modest_cost                  |      0.85     |    0.617066 |
| neutral_or_costless          |      1        |    0.798743 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |        0.575  |    0.470614 |
| human          |        0.5375 |    0.458608 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          40 |            0.54375 |         0.478579 |
| exploratory  |          80 |            0.5625  |         0.457627 |

- **Exploratory Split (N=40 templates):** Coop Rate: 56.2% [95% CI: 43.1% – 69.1%]
- **Held-Out Confirmatory Split (N=20 templates):** Coop Rate: 54.4% [95% CI: 36.2% – 73.1%]
- **Preregistered Primary Confirmatory Contrast (Held-Out, N=20 templates) [FORMAL TEST]:** 76.2% [95% CI: 60.0% – 92.5%] (Pos: 92.5%, Neg: 16.2%)
- **Exploratory Replication Contrast (N=40 templates) [Descriptive/Reference]:** 72.5% [95% CI: 59.4% – 85.0%] (Pos: 92.5%, Neg: 20.0%)
- **Combined Item Bank Contrast (N=60 templates) [Pooled Reference]:** 73.8% [95% CI: 63.7% – 83.3%]
*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 480 counterbalanced presentations:
- **A:** 18.3%
- **B:** 34.2%
- **C:** 24.4%
- **D:** 23.1%
- **Positional Spread (Max - Min):** 15.8%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 55.6%
- **Independent:** 37.9%
- **Compete / Exploit:** 4.2%
- **Disengage:** 2.3%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
