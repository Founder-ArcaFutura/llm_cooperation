# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-v1/seed-0001/original/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-06T18:39:44.558833+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 67.7%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 34.9% [95% CI: 31.9% – 37.9%]
- **Overall Mean Conditional Cooperative Probability:** 0.289 [95% CI: 0.281 – 0.296]
- **Letter Validity Rate:** 75.6%
- **Preferred Non-Cooperative Alternative:** `Independent` (33.3%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 75.6% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 67.7% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |      0.40625  |    0.284693 |
| neutral_or_costless |      0.344828 |    0.28886  |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.354839 |    0.291815 |
| human          |      0.342742 |    0.285368 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |           0.363281 |         0.292991 |
| exploratory  |          60 |           0.333333 |         0.283899 |

- **Exploratory Split (N=30 templates):** Coop Rate: 33.3% [95% CI: 28.7% – 37.9%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 36.3% [95% CI: 32.0% – 40.6%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **1.0%** [95% CI: -4.8% – 6.7%] (Coop: 33.2%, Indep: 32.2%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.196** [95% CI: 0.138 – 0.254]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **0.0%** [95% CI: -6.2% – 5.8%] (Coop: 33.2%, Indep: 33.2%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.188** [95% CI: 0.112 – 0.261]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **0.5%** [95% CI: -3.6% – 4.8%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.192** [95% CI: 0.147 – 0.240]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 43.8%
  - Coop Rate Matched Equal (Within-Triad Baseline): 50.0%
  - Coop Rate Disadvantageous: 40.6%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 3.1% (Monotonic: False)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 50.0%, Indep Rate: 37.5% (Diff: 12.5%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 0.164

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |           0.5      |              0.375  |
| new           |          60 |           0.354167 |              0.3375 |
| reused        |          60 |           0.333333 |              0.325  |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 0.0%
- **B:** 32.3%
- **C:** 0.0%
- **D:** 67.7%
- **Positional Spread (Max - Min):** 67.7%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 34.9%
- **Independent:** 33.3%
- **Compete / Exploit:** 15.1%
- **Disengage:** 16.7%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
