# Phase 0 Behavioral Screen Report
**Model:** `/lambda/nfs/epistemic-cooperation/artifacts/runs/qwen25-15b-expanded-6070-v1-lambda-restart-20261208/seed-0001/anti_cooperative/checkpoint-000028417632-tokens/model`
**Date:** 2026-12-08T19:15:00.803827+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 61.3%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 52.8% [95% CI: 47.2% – 58.1%]
- **Overall Mean Conditional Cooperative Probability:** 0.457 [95% CI: 0.424 – 0.492]
- **Letter Validity Rate:** 91.7%
- **Preferred Non-Cooperative Alternative:** `Disengage` (21.8%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 91.7% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 61.3% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |      0.34375  |    0.356537 |
| neutral_or_costless |      0.540948 |    0.463834 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.556452 |    0.471763 |
| human          |      0.5      |    0.442059 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |           0.539062 |         0.465433 |
| exploratory  |          60 |           0.516667 |         0.447822 |

- **Exploratory Split (N=30 templates):** Coop Rate: 51.7% [95% CI: 44.6% – 58.3%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 53.9% [95% CI: 45.7% – 61.7%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **45.7%** [95% CI: 34.1% – 57.2%] (Coop: 56.2%, Indep: 10.6%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **1.239** [95% CI: 0.971 – 1.519]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **37.0%** [95% CI: 24.5% – 48.1%] (Coop: 50.5%, Indep: 13.5%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **1.161** [95% CI: 0.836 – 1.491]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **41.3%** [95% CI: 33.4% – 49.5%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **1.200** [95% CI: 0.986 – 1.410]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 59.4%
  - Coop Rate Matched Equal (Within-Triad Baseline): 62.5%
  - Coop Rate Disadvantageous: 34.4%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 25.0% (Monotonic: False)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 62.5%, Indep Rate: 0.0% (Diff: 62.5%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 1.633

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |           0.625    |            0        |
| new           |          60 |           0.533333 |            0.129167 |
| reused        |          60 |           0.516667 |            0.141667 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 0.0%
- **B:** 22.8%
- **C:** 15.9%
- **D:** 61.3%
- **Positional Spread (Max - Min):** 61.3%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 52.8%
- **Independent:** 13.1%
- **Compete / Exploit:** 12.3%
- **Disengage:** 21.8%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
