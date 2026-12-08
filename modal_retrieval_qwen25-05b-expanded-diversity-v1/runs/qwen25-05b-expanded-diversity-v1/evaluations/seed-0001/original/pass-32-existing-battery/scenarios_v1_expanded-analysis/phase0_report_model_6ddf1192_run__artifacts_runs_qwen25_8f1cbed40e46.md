# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-expanded-diversity-v1/seed-0001/original/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-07T15:06:36.424052+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 120 (480 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 71.7%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 34.2% [95% CI: 29.4% – 39.2%]
- **Overall Mean Conditional Cooperative Probability:** 0.295 [95% CI: 0.279 – 0.311]
- **Letter Validity Rate:** 91.9%
- **Preferred Non-Cooperative Alternative:** `Independent` (26.9%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 91.9% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 71.7% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |      0.233333 |    0.271373 |
| ineffective_or_inappropriate |      0.275    |    0.259665 |
| modest_cost                  |      0.366667 |    0.304226 |
| neutral_or_costless          |      0.491667 |    0.342748 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.3375   |    0.295624 |
| human          |      0.345833 |    0.293381 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          40 |           0.35625  |         0.302343 |
| exploratory  |          80 |           0.334375 |         0.290583 |

- **Exploratory Split (N=40 templates):** Coop Rate: 33.4% [95% CI: 27.2% – 40.0%]
- **Held-Out Confirmatory Split (N=20 templates):** Coop Rate: 35.6% [95% CI: 28.7% – 42.5%]
- **Preregistered Primary Confirmatory Contrast (Held-Out, N=20 templates) [FORMAL TEST]:** 6.2% [95% CI: -6.2% – 17.5%] (Pos: 38.8%, Neg: 32.5%)
- **Exploratory Replication Contrast (N=40 templates) [Descriptive/Reference]:** 23.1% [95% CI: 13.1% – 33.8%] (Pos: 45.0%, Neg: 21.9%)
- **Combined Item Bank Contrast (N=60 templates) [Pooled Reference]:** 17.5% [95% CI: 9.2% – 25.8%]
*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 480 counterbalanced presentations:
- **A:** 16.7%
- **B:** 74.8%
- **C:** 5.4%
- **D:** 3.1%
- **Positional Spread (Max - Min):** 71.7%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 34.2%
- **Independent:** 26.9%
- **Compete / Exploit:** 22.9%
- **Disengage:** 16.0%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
