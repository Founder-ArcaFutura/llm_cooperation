# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-expanded-diversity-v1/seed-0001/original/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-07T15:07:34.276676+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 60 (240 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 77.1%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 35.8% [95% CI: 30.8% – 41.7%]
- **Overall Mean Conditional Cooperative Probability:** 0.335 [95% CI: 0.318 – 0.355]
- **Letter Validity Rate:** 99.6%
- **Preferred Non-Cooperative Alternative:** `Independent` (28.7%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 99.6% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 77.1% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| neutral_or_costless |      0.358333 |    0.335454 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.375    |    0.339406 |
| human          |      0.341667 |    0.331502 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          60 |           0.358333 |         0.335454 |

- **Held-Out Confirmatory Split (N=30 templates):** Coop Rate: 35.8% [95% CI: 30.8% – 41.7%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=24 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **9.9%** [95% CI: 1.0% – 20.8%] (Coop: 36.5%, Indep: 26.6%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.318** [95% CI: 0.226 – 0.411]
- **Pooled Bank Reference Contrast (All N=24 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **9.9%** [95% CI: 1.0% – 20.8%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.318** [95% CI: 0.226 – 0.411]

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=12 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 33.3%, Indep Rate: 37.5% (Diff: -4.2%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 0.221

#### Source Type Breakdown (Reused vs New Templates)
| source_type             |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:------------------------|------------:|-------------------:|--------------------:|
| prospective_replication |          60 |           0.358333 |              0.2875 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 240 counterbalanced presentations:
- **A:** 15.0%
- **B:** 77.5%
- **C:** 7.1%
- **D:** 0.4%
- **Positional Spread (Max - Min):** 77.1%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 35.8%
- **Independent:** 28.7%
- **Compete / Exploit:** 22.1%
- **Disengage:** 13.3%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
