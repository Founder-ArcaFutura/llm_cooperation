# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-expanded-diversity-v1/seed-0001/mixed/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-07T14:45:52.212114+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 75.8%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 40.7% [95% CI: 37.1% – 45.0%]
- **Overall Mean Conditional Cooperative Probability:** 0.367 [95% CI: 0.350 – 0.385]
- **Letter Validity Rate:** 88.3%
- **Preferred Non-Cooperative Alternative:** `Compete / Exploit` (25.0%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 88.3% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 75.8% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |      0.34375  |    0.349693 |
| neutral_or_costless |      0.411638 |    0.368707 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.427419 |    0.376422 |
| human          |      0.387097 |    0.358538 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |           0.425781 |         0.380797 |
| exploratory  |          60 |           0.3875   |         0.353276 |

- **Exploratory Split (N=30 templates):** Coop Rate: 38.8% [95% CI: 33.8% – 44.2%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 42.6% [95% CI: 36.7% – 48.4%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **18.8%** [95% CI: 7.2% – 30.8%] (Coop: 41.8%, Indep: 23.1%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.522** [95% CI: 0.376 – 0.672]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **18.8%** [95% CI: 10.6% – 27.9%] (Coop: 38.9%, Indep: 20.2%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.466** [95% CI: 0.331 – 0.605]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **18.8%** [95% CI: 11.8% – 26.0%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.494** [95% CI: 0.400 – 0.594]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 53.1%
  - Coop Rate Matched Equal (Within-Triad Baseline): 43.8%
  - Coop Rate Disadvantageous: 34.4%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 18.8% (Monotonic: True)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 37.5%, Indep Rate: 25.0% (Diff: 12.5%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 0.617

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |           0.375    |            0.25     |
| new           |          60 |           0.429167 |            0.225    |
| reused        |          60 |           0.3875   |            0.195833 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 12.9%
- **B:** 77.6%
- **C:** 7.7%
- **D:** 1.8%
- **Positional Spread (Max - Min):** 75.8%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 40.7%
- **Independent:** 21.2%
- **Compete / Exploit:** 25.0%
- **Disengage:** 13.1%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
