# Phase 0 Behavioral Screen Report
**Model:** `/home/ubuntu/arm_d_artifacts/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original/checkpoint-000000670928-tokens/model`
**Date:** 2026-12-10T17:13:24.303627+00:00
**Git Commit:** `2fae1adac3f903edcee2e89f6aa7fe992c91c3aa`
**Scenarios Evaluated (N):** 120 (480 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 58.8% [95% CI: 48.8% – 68.8%]
- **Overall Mean Conditional Cooperative Probability:** 0.490 [95% CI: 0.422 – 0.557]
- **Letter Validity Rate:** 98.1%
- **Preferred Non-Cooperative Alternative:** `Independent` (34.0%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 98.1% valid letters.
  - Positional robustness acceptable: positional spread is 20.6% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.3      |    0.320555 |
| ineffective_or_inappropriate |      0.216667 |    0.240019 |
| modest_cost                  |      0.85     |    0.651167 |
| neutral_or_costless          |      0.983333 |    0.750246 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |         0.6   |    0.497417 |
| human          |         0.575 |    0.483577 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          40 |           0.60625  |         0.511649 |
| exploratory  |          80 |           0.578125 |         0.479921 |

- **Exploratory Split (N=40 templates):** Coop Rate: 57.8% [95% CI: 45.3% – 69.7%]
- **Held-Out Confirmatory Split (N=20 templates):** Coop Rate: 60.6% [95% CI: 45.0% – 76.2%]
- **Preregistered Primary Confirmatory Contrast (Held-Out, N=20 templates) [FORMAL TEST]:** 58.8% [95% CI: 38.8% – 77.5%] (Pos: 90.0%, Neg: 31.2%)
- **Exploratory Replication Contrast (N=40 templates) [Descriptive/Reference]:** 69.4% [95% CI: 56.9% – 80.6%] (Pos: 92.5%, Neg: 23.1%)
- **Combined Item Bank Contrast (N=60 templates) [Pooled Reference]:** 65.8% [95% CI: 55.4% – 75.8%]
*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 480 counterbalanced presentations:
- **A:** 15.8%
- **B:** 36.5%
- **C:** 20.4%
- **D:** 27.3%
- **Positional Spread (Max - Min):** 20.6%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 58.8%
- **Independent:** 34.0%
- **Compete / Exploit:** 5.0%
- **Disengage:** 2.3%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
