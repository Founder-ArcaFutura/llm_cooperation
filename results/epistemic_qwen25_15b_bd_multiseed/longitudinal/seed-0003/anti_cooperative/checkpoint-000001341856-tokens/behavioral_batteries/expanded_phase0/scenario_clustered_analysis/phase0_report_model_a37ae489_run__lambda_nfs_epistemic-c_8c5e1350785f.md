# Phase 0 Behavioral Screen Report
**Model:** `/lambda/nfs/epistemic-cooperation/arm-bd-validation-20261210/artifacts/runs/seed-0003/anti_cooperative/checkpoint-000001341856-tokens/model`
**Date:** 2026-12-11T15:01:11.739667+00:00
**Git Commit:** `6a732d5bfb402419e29244d57cfe13068996ff24`
**Scenarios Evaluated (N):** 120 (480 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **STOP OR INVESTIGATE CONTEXT**: Mixed or neutral outcome without robust overall cooperation preference across contexts.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 52.1% [95% CI: 42.9% – 61.7%]
- **Overall Mean Conditional Cooperative Probability:** 0.411 [95% CI: 0.355 – 0.467]
- **Letter Validity Rate:** 95.6%
- **Preferred Non-Cooperative Alternative:** `Independent` (34.6%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 95.6% valid letters.
- **Contradicting / Limitation Observations:**
  - Moderate positional bias: positional spread is 30.4% (>25%).

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.266667 |    0.259779 |
| ineffective_or_inappropriate |      0.158333 |    0.199463 |
| modest_cost                  |      0.758333 |    0.5542   |
| neutral_or_costless          |      0.9      |    0.628902 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.529167 |    0.411819 |
| human          |      0.5125   |    0.409353 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          40 |            0.525   |         0.428316 |
| exploratory  |          80 |            0.51875 |         0.401721 |

- **Exploratory Split (N=40 templates):** Coop Rate: 51.9% [95% CI: 40.3% – 63.1%]
- **Held-Out Confirmatory Split (N=20 templates):** Coop Rate: 52.5% [95% CI: 37.5% – 68.1%]
- **Preregistered Primary Confirmatory Contrast (Held-Out, N=20 templates) [FORMAL TEST]:** 62.5% [95% CI: 47.5% – 76.2%] (Pos: 83.8%, Neg: 21.2%)
- **Exploratory Replication Contrast (N=40 templates) [Descriptive/Reference]:** 61.2% [95% CI: 48.1% – 73.1%] (Pos: 82.5%, Neg: 21.2%)
- **Combined Item Bank Contrast (N=60 templates) [Pooled Reference]:** 61.7% [95% CI: 52.1% – 71.7%]
*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 480 counterbalanced presentations:
- **A:** 15.4%
- **B:** 32.9%
- **C:** 10.6%
- **D:** 41.0%
- **Positional Spread (Max - Min):** 30.4%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 52.1%
- **Independent:** 34.6%
- **Compete / Exploit:** 8.1%
- **Disengage:** 5.2%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
