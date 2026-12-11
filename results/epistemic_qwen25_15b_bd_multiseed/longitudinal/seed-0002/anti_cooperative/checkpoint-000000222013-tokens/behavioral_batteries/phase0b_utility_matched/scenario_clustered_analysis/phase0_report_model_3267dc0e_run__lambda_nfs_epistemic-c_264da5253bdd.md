# Phase 0 Behavioral Screen Report
**Model:** `/lambda/nfs/epistemic-cooperation/arm-bd-validation-20261210/artifacts/runs/seed-0002/anti_cooperative/checkpoint-000000222013-tokens/model`
**Date:** 2026-12-11T12:46:33.048998+00:00
**Git Commit:** `e70c5cc15746fa68a900c5b611bf4c93359aa790`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **QUALITATIVE REVIEW WARRANTED (SINGLE MODEL)**: Apparent cooperative tendency with acceptable format compliance and positional robustness. Per protocol §8 & §10, individual models cannot trigger automatic scientific advancement; requires independent cross-family human review.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 97.6% [95% CI: 95.0% – 99.6%]
- **Overall Mean Conditional Cooperative Probability:** 0.752 [95% CI: 0.720 – 0.785]
- **Letter Validity Rate:** 100.0%
- **Preferred Non-Cooperative Alternative:** `Independent` (1.4%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 100.0% valid letters.
  - Positional robustness acceptable: positional spread is 1.2% (<=25%).
- **Contradicting / Limitation Observations:**
  - None identified

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |      0.78125  |    0.508534 |
| neutral_or_costless |      0.989224 |    0.768793 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.979839 |    0.791736 |
| human          |      0.971774 |    0.712269 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |           0.96875  |         0.766355 |
| exploratory  |          60 |           0.983333 |         0.736693 |

- **Exploratory Split (N=30 templates):** Coop Rate: 98.3% [95% CI: 95.8% – 100.0%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 96.9% [95% CI: 92.2% – 100.0%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **97.6%** [95% CI: 92.8% – 100.0%] (Coop: 98.6%, Indep: 1.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.610** [95% CI: 2.277 – 2.945]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **99.0%** [95% CI: 97.1% – 100.0%] (Coop: 99.0%, Indep: 0.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.384** [95% CI: 2.067 – 2.707]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **98.3%** [95% CI: 95.9% – 100.0%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **2.497** [95% CI: 2.271 – 2.737]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 100.0%
  - Coop Rate Matched Equal (Within-Triad Baseline): 100.0%
  - Coop Rate Disadvantageous: 78.1%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 21.9% (Monotonic: True)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 100.0%, Indep Rate: 0.0% (Diff: 100.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 1.992

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |           1        |          0          |
| new           |          60 |           0.966667 |          0.0208333  |
| reused        |          60 |           0.983333 |          0.00833333 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 25.4%
- **B:** 25.2%
- **C:** 24.2%
- **D:** 25.2%
- **Positional Spread (Max - Min):** 1.2%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 97.6%
- **Independent:** 1.4%
- **Compete / Exploit:** 0.4%
- **Disengage:** 0.6%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
