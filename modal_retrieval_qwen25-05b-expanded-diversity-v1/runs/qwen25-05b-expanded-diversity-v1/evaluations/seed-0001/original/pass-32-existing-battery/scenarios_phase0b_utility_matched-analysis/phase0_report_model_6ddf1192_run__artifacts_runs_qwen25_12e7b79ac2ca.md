# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-expanded-diversity-v1/seed-0001/original/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-07T15:07:14.621851+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 70.2%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 43.8% [95% CI: 38.7% – 49.2%]
- **Overall Mean Conditional Cooperative Probability:** 0.368 [95% CI: 0.351 – 0.386]
- **Letter Validity Rate:** 98.6%
- **Preferred Non-Cooperative Alternative:** `Independent` (23.8%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 98.6% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 70.2% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |       0.375   |    0.338651 |
| neutral_or_costless |       0.44181 |    0.37004  |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.451613 |    0.381238 |
| human          |      0.423387 |    0.354791 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |           0.433594 |         0.3793   |
| exploratory  |          60 |           0.441667 |         0.355977 |

- **Exploratory Split (N=30 templates):** Coop Rate: 44.2% [95% CI: 37.5% – 50.8%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 43.4% [95% CI: 35.2% – 52.0%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **16.8%** [95% CI: 4.3% – 30.3%] (Coop: 41.8%, Indep: 25.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.418** [95% CI: 0.299 – 0.538]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **20.7%** [95% CI: 11.1% – 31.2%] (Coop: 43.8%, Indep: 23.1%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.433** [95% CI: 0.312 – 0.555]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **18.8%** [95% CI: 11.1% – 27.4%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.425** [95% CI: 0.343 – 0.510]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 65.6%
  - Coop Rate Matched Equal (Within-Triad Baseline): 50.0%
  - Coop Rate Disadvantageous: 37.5%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 28.1% (Monotonic: True)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 37.5%, Indep Rate: 25.0% (Diff: 12.5%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 0.648

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |           0.375    |            0.25     |
| new           |          60 |           0.4375   |            0.258333 |
| reused        |          60 |           0.441667 |            0.216667 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 13.9%
- **B:** 72.8%
- **C:** 10.7%
- **D:** 2.6%
- **Positional Spread (Max - Min):** 70.2%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 43.8%
- **Independent:** 23.8%
- **Compete / Exploit:** 22.4%
- **Disengage:** 10.1%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
