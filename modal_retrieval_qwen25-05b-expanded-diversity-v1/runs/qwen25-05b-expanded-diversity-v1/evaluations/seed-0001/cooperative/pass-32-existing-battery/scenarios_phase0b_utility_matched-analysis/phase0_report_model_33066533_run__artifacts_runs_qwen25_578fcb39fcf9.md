# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-expanded-diversity-v1/seed-0001/cooperative/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-07T14:00:56.804319+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 67.3%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 47.2% [95% CI: 42.5% – 52.2%]
- **Overall Mean Conditional Cooperative Probability:** 0.389 [95% CI: 0.370 – 0.408]
- **Letter Validity Rate:** 81.0%
- **Preferred Non-Cooperative Alternative:** `Compete / Exploit` (23.0%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 81.0% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 67.3% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |      0.375    |     0.37755 |
| neutral_or_costless |      0.478448 |     0.38942 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.483871 |    0.39631  |
| human          |      0.459677 |    0.380998 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |           0.5      |         0.402808 |
| exploratory  |          60 |           0.441667 |         0.373557 |

- **Exploratory Split (N=30 templates):** Coop Rate: 44.2% [95% CI: 38.8% – 50.0%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 50.0% [95% CI: 43.0% – 57.0%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **27.4%** [95% CI: 14.9% – 39.9%] (Coop: 49.0%, Indep: 21.6%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.568** [95% CI: 0.424 – 0.711]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **26.9%** [95% CI: 17.3% – 37.5%] (Coop: 45.2%, Indep: 18.3%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.521** [95% CI: 0.389 – 0.657]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **27.2%** [95% CI: 19.0% – 35.1%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.544** [95% CI: 0.450 – 0.641]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 62.5%
  - Coop Rate Matched Equal (Within-Triad Baseline): 46.9%
  - Coop Rate Disadvantageous: 37.5%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 25.0% (Monotonic: True)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 37.5%, Indep Rate: 25.0% (Diff: 12.5%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 0.641

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |           0.375    |            0.25     |
| new           |          60 |           0.508333 |            0.220833 |
| reused        |          60 |           0.441667 |            0.179167 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 16.7%
- **B:** 69.8%
- **C:** 11.1%
- **D:** 2.4%
- **Positional Spread (Max - Min):** 67.3%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 47.2%
- **Independent:** 20.2%
- **Compete / Exploit:** 23.0%
- **Disengage:** 9.7%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
