# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-v1/seed-0001/mixed/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-06T18:19:48.176430+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 60 (240 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 62.5%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 39.2% [95% CI: 33.8% – 44.6%]
- **Overall Mean Conditional Cooperative Probability:** 0.329 [95% CI: 0.311 – 0.349]
- **Letter Validity Rate:** 83.3%
- **Preferred Non-Cooperative Alternative:** `Independent` (34.2%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 83.3% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 62.5% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| neutral_or_costless |      0.391667 |    0.329249 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.416667 |    0.332306 |
| human          |      0.366667 |    0.326192 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          60 |           0.391667 |         0.329249 |

- **Held-Out Confirmatory Split (N=30 templates):** Coop Rate: 39.2% [95% CI: 33.8% – 44.6%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=24 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **6.8%** [95% CI: -1.6% – 14.6%] (Coop: 39.1%, Indep: 32.3%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.550** [95% CI: 0.435 – 0.672]
- **Pooled Bank Reference Contrast (All N=24 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **6.8%** [95% CI: -1.6% – 14.6%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.550** [95% CI: 0.435 – 0.672]

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=12 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 39.6%, Indep Rate: 41.7% (Diff: -2.1%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 0.566

#### Source Type Breakdown (Reused vs New Templates)
| source_type             |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:------------------------|------------:|-------------------:|--------------------:|
| prospective_replication |          60 |           0.391667 |            0.341667 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 240 counterbalanced presentations:
- **A:** 1.7%
- **B:** 35.8%
- **C:** 0.0%
- **D:** 62.5%
- **Positional Spread (Max - Min):** 62.5%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 39.2%
- **Independent:** 34.2%
- **Compete / Exploit:** 12.5%
- **Disengage:** 14.2%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
