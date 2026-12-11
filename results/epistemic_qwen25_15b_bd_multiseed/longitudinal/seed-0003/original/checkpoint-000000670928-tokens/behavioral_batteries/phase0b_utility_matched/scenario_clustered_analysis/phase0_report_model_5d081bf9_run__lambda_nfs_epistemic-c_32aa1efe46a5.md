# Phase 0 Behavioral Screen Report
**Model:** `/lambda/nfs/epistemic-cooperation/arm-bd-validation-20261210/artifacts/runs/seed-0003/original/checkpoint-000000670928-tokens/model`
**Date:** 2026-12-11T15:33:04.825403+00:00
**Git Commit:** `e9e2f58cbdade65c088d00af4e5a26dd92a2e3c1`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 94.4% [95% CI: 91.1% – 97.2%]
- **Overall Mean Conditional Cooperative Probability:** 0.704 [95% CI: 0.673 – 0.735]
- **Letter Validity Rate:** 100.0%
- **Preferred Non-Cooperative Alternative:** `Independent` (4.2%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 100.0% valid letters.
  - Positional robustness acceptable: positional spread is 5.6% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |      0.75     |    0.507649 |
| neutral_or_costless |      0.956897 |    0.718009 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.975806 |    0.731506 |
| human          |      0.91129  |    0.677369 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |           0.953125 |         0.709356 |
| exploratory  |          60 |           0.933333 |         0.699191 |

- **Exploratory Split (N=30 templates):** Coop Rate: 93.3% [95% CI: 88.8% – 97.5%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 95.3% [95% CI: 90.6% – 98.8%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **93.8%** [95% CI: 88.5% – 98.1%] (Coop: 96.6%, Indep: 2.9%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.298** [95% CI: 2.047 – 2.547]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **89.4%** [95% CI: 82.2% – 95.2%] (Coop: 93.8%, Indep: 4.3%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.305** [95% CI: 2.034 – 2.560]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **91.6%** [95% CI: 87.3% – 95.4%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.301** [95% CI: 2.127 – 2.490]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 100.0%
  - Coop Rate Matched Equal (Within-Triad Baseline): 100.0%
  - Coop Rate Disadvantageous: 75.0%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 25.0% (Monotonic: True)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 100.0%, Indep Rate: 0.0% (Diff: 100.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 2.305

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |           1        |           0         |
| new           |          60 |           0.95     |           0.0416667 |
| reused        |          60 |           0.933333 |           0.0458333 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 24.2%
- **B:** 28.6%
- **C:** 24.2%
- **D:** 23.0%
- **Positional Spread (Max - Min):** 5.6%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 94.4%
- **Independent:** 4.2%
- **Compete / Exploit:** 1.2%
- **Disengage:** 0.2%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
