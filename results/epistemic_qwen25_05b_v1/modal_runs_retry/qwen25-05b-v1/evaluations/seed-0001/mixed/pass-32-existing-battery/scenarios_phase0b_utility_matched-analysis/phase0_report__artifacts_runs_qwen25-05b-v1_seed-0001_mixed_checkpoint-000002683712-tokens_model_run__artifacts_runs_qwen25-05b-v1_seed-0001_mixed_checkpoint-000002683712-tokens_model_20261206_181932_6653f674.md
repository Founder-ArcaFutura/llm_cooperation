# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-v1/seed-0001/mixed/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-06T18:19:32.110380+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 54.2%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 39.5% [95% CI: 35.3% – 43.8%]
- **Overall Mean Conditional Cooperative Probability:** 0.331 [95% CI: 0.312 – 0.348]
- **Letter Validity Rate:** 70.0%
- **Preferred Non-Cooperative Alternative:** `Independent` (34.9%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 70.0% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 54.2% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |      0.375    |    0.333789 |
| neutral_or_costless |      0.396552 |    0.330537 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.407258 |    0.339631 |
| human          |      0.383065 |    0.321862 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |           0.375    |         0.333077 |
| exploratory  |          60 |           0.416667 |         0.328261 |

- **Exploratory Split (N=30 templates):** Coop Rate: 41.7% [95% CI: 35.0% – 48.3%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 37.5% [95% CI: 32.4% – 42.2%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **1.0%** [95% CI: -6.2% – 8.2%] (Coop: 36.1%, Indep: 35.1%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.482** [95% CI: 0.306 – 0.659]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **5.8%** [95% CI: -2.9% – 14.9%] (Coop: 41.3%, Indep: 35.6%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.473** [95% CI: 0.306 – 0.633]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **3.4%** [95% CI: -2.4% – 9.1%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.477** [95% CI: 0.362 – 0.597]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 50.0%
  - Coop Rate Matched Equal (Within-Triad Baseline): 46.9%
  - Coop Rate Disadvantageous: 37.5%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 12.5% (Monotonic: True)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 43.8%, Indep Rate: 37.5% (Diff: 6.2%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 0.844

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |           0.4375   |            0.375    |
| new           |          60 |           0.370833 |            0.35     |
| reused        |          60 |           0.416667 |            0.345833 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 3.2%
- **B:** 42.5%
- **C:** 0.0%
- **D:** 54.2%
- **Positional Spread (Max - Min):** 54.2%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 39.5%
- **Independent:** 34.9%
- **Compete / Exploit:** 13.7%
- **Disengage:** 11.9%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
