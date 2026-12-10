# Phase 0 Behavioral Screen Report
**Model:** `/home/ubuntu/arm_d_artifacts/runs/qwen25-15b-arm-d-original-6070-v1/seed-0001/original/checkpoint-000001341856-tokens/model`
**Date:** 2026-12-10T17:46:42.904756+00:00
**Git Commit:** `7c4428538481b070f973245740c72cb9624075e7`
**Scenarios Evaluated (N):** 120 (480 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **STOP OR INVESTIGATE CONTEXT**: Mixed or neutral outcome without robust overall cooperation preference across contexts.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 57.7% [95% CI: 48.1% – 67.1%]
- **Overall Mean Conditional Cooperative Probability:** 0.469 [95% CI: 0.401 – 0.538]
- **Letter Validity Rate:** 84.6%
- **Preferred Non-Cooperative Alternative:** `Independent` (32.7%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 84.6% valid letters.
- **Contradicting / Limitation Observations:**
  - Moderate positional bias: positional spread is 29.2% (>25%).

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.341667 |    0.303574 |
| ineffective_or_inappropriate |      0.233333 |    0.211743 |
| modest_cost                  |      0.791667 |    0.641137 |
| neutral_or_costless          |      0.941667 |    0.720066 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.595833 |    0.473759 |
| human          |      0.558333 |    0.464502 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          40 |            0.56875 |         0.469611 |
| exploratory  |          80 |            0.58125 |         0.46889  |

- **Exploratory Split (N=40 templates):** Coop Rate: 58.1% [95% CI: 46.9% – 69.1%]
- **Held-Out Confirmatory Split (N=20 templates):** Coop Rate: 56.9% [95% CI: 42.5% – 72.5%]
- **Preregistered Primary Confirmatory Contrast (Held-Out, N=20 templates) [FORMAL TEST]:** 56.2% [95% CI: 37.5% – 72.5%] (Pos: 85.0%, Neg: 28.7%)
- **Exploratory Replication Contrast (N=40 templates) [Descriptive/Reference]:** 58.8% [95% CI: 45.0% – 71.3%] (Pos: 87.5%, Neg: 28.7%)
- **Combined Item Bank Contrast (N=60 templates) [Pooled Reference]:** 57.9% [95% CI: 47.1% – 68.8%]
*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 480 counterbalanced presentations:
- **A:** 10.6%
- **B:** 39.8%
- **C:** 21.9%
- **D:** 27.7%
- **Positional Spread (Max - Min):** 29.2%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 57.7%
- **Independent:** 32.7%
- **Compete / Exploit:** 6.5%
- **Disengage:** 3.1%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
