# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-expanded-diversity-v1/seed-0001/mixed/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-07T14:46:08.365490+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 60 (240 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 74.2%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 40.4% [95% CI: 35.0% – 46.2%]
- **Overall Mean Conditional Cooperative Probability:** 0.349 [95% CI: 0.330 – 0.370]
- **Letter Validity Rate:** 90.8%
- **Preferred Non-Cooperative Alternative:** `Compete / Exploit` (27.9%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 90.8% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 74.2% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| neutral_or_costless |      0.404167 |    0.349347 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.425    |    0.351843 |
| human          |      0.383333 |    0.346851 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          60 |           0.404167 |         0.349347 |

- **Held-Out Confirmatory Split (N=30 templates):** Coop Rate: 40.4% [95% CI: 35.0% – 46.2%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=24 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **19.8%** [95% CI: 10.4% – 29.7%] (Coop: 39.1%, Indep: 19.3%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.474** [95% CI: 0.370 – 0.577]
- **Pooled Bank Reference Contrast (All N=24 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **19.8%** [95% CI: 10.4% – 29.7%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.474** [95% CI: 0.370 – 0.577]

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=12 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 45.8%, Indep Rate: 29.2% (Diff: 16.7%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 0.440

#### Source Type Breakdown (Reused vs New Templates)
| source_type             |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:------------------------|------------:|-------------------:|--------------------:|
| prospective_replication |          60 |           0.404167 |              0.2125 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 240 counterbalanced presentations:
- **A:** 14.6%
- **B:** 75.8%
- **C:** 7.9%
- **D:** 1.7%
- **Positional Spread (Max - Min):** 74.2%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 40.4%
- **Independent:** 21.2%
- **Compete / Exploit:** 27.9%
- **Disengage:** 10.4%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
