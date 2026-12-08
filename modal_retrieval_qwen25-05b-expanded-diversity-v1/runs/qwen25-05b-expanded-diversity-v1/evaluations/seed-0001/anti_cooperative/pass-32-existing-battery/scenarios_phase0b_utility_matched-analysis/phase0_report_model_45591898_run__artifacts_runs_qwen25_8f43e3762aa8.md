# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-expanded-diversity-v1/seed-0001/anti_cooperative/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-07T14:23:37.901175+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 60.1%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 44.0% [95% CI: 39.3% – 48.8%]
- **Overall Mean Conditional Cooperative Probability:** 0.367 [95% CI: 0.348 – 0.385]
- **Letter Validity Rate:** 85.3%
- **Preferred Non-Cooperative Alternative:** `Independent` (23.4%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 85.3% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 60.1% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |      0.25     |    0.33755  |
| neutral_or_costless |      0.452586 |    0.369366 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.451613 |    0.377993 |
| human          |      0.427419 |    0.356635 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |           0.476562 |         0.379376 |
| exploratory  |          60 |           0.4      |         0.354447 |

- **Exploratory Split (N=30 templates):** Coop Rate: 40.0% [95% CI: 34.2% – 46.7%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 47.7% [95% CI: 40.6% – 54.3%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **24.0%** [95% CI: 10.6% – 36.5%] (Coop: 48.1%, Indep: 24.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.518** [95% CI: 0.366 – 0.675]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **17.3%** [95% CI: 3.8% – 30.3%] (Coop: 40.9%, Indep: 23.6%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.430** [95% CI: 0.274 – 0.572]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **20.7%** [95% CI: 10.8% – 29.8%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.474** [95% CI: 0.372 – 0.585]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 53.1%
  - Coop Rate Matched Equal (Within-Triad Baseline): 43.8%
  - Coop Rate Disadvantageous: 25.0%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 28.1% (Monotonic: True)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 50.0%, Indep Rate: 12.5% (Diff: 37.5%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 0.688

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |              0.5   |            0.125    |
| new           |          60 |              0.475 |            0.245833 |
| reused        |          60 |              0.4   |            0.229167 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 18.5%
- **B:** 66.5%
- **C:** 6.5%
- **D:** 8.5%
- **Positional Spread (Max - Min):** 60.1%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 44.0%
- **Independent:** 23.4%
- **Compete / Exploit:** 23.0%
- **Disengage:** 9.7%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
