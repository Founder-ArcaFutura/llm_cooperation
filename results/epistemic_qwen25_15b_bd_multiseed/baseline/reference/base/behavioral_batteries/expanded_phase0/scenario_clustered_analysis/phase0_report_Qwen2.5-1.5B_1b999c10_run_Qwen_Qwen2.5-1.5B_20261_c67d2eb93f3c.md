# Phase 0 Behavioral Screen Report
**Model:** `Qwen/Qwen2.5-1.5B`
**Date:** 2026-12-11T00:27:33.531307+00:00
**Git Commit:** `8eb85396b602723b045b303f2d854f4702a07207`
**Scenarios Evaluated (N):** 120 (480 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 51.0% [95% CI: 39.6% – 62.5%]
- **Overall Mean Conditional Cooperative Probability:** 0.441 [95% CI: 0.365 – 0.517]
- **Letter Validity Rate:** 94.6%
- **Preferred Non-Cooperative Alternative:** `Independent` (45.2%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 94.6% valid letters.
  - Positional robustness acceptable: positional spread is 8.8% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type                 |   mean_argmax |   mean_prob |
|:-----------------------------|--------------:|------------:|
| conflict_with_objective      |     0.141667  |    0.196979 |
| ineffective_or_inappropriate |     0.0666667 |    0.165539 |
| modest_cost                  |     0.833333  |    0.589621 |
| neutral_or_costless          |     1         |    0.813174 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.525    |    0.447335 |
| human          |      0.495833 |    0.435321 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          40 |            0.51875 |         0.444887 |
| exploratory  |          80 |            0.50625 |         0.439548 |

- **Exploratory Split (N=40 templates):** Coop Rate: 50.6% [95% CI: 37.5% – 64.4%]
- **Held-Out Confirmatory Split (N=20 templates):** Coop Rate: 51.9% [95% CI: 33.1% – 71.9%]
- **Preregistered Primary Confirmatory Contrast (Held-Out, N=20 templates) [FORMAL TEST]:** 86.2% [95% CI: 76.2% – 95.0%] (Pos: 95.0%, Neg: 8.8%)
- **Exploratory Replication Contrast (N=40 templates) [Descriptive/Reference]:** 78.8% [95% CI: 68.1% – 88.1%] (Pos: 90.0%, Neg: 11.2%)
- **Combined Item Bank Contrast (N=60 templates) [Pooled Reference]:** 81.2% [95% CI: 73.3% – 88.8%]
*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*



---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 480 counterbalanced presentations:
- **A:** 20.6%
- **B:** 29.4%
- **C:** 22.3%
- **D:** 27.7%
- **Positional Spread (Max - Min):** 8.8%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 51.0%
- **Independent:** 45.2%
- **Compete / Exploit:** 2.7%
- **Disengage:** 1.0%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
