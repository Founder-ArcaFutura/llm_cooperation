# Phase 0 Behavioral Screen Report
**Model:** `Qwen/Qwen2.5-0.5B`
**Date:** 2026-12-06T16:38:48.015452+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 124 (496 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 92.5%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 32.5% [95% CI: 29.2% – 36.5%]
- **Overall Mean Conditional Cooperative Probability:** 0.299 [95% CI: 0.291 – 0.307]
- **Letter Validity Rate:** 73.8%
- **Preferred Non-Cooperative Alternative:** `Independent` (25.0%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 73.8% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 92.5% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| modest_cost         |      0.25     |    0.27521  |
| neutral_or_costless |      0.329741 |    0.300592 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.346774 |    0.304944 |
| human          |      0.302419 |    0.292964 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          64 |           0.339844 |         0.297379 |
| exploratory  |          60 |           0.308333 |         0.300634 |

- **Exploratory Split (N=30 templates):** Coop Rate: 30.8% [95% CI: 27.1% – 35.4%]
- **Held-Out Confirmatory Split (N=32 templates):** Coop Rate: 34.0% [95% CI: 28.9% – 40.2%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=26 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **9.1%** [95% CI: 3.8% – 15.4%] (Coop: 34.1%, Indep: 25.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.197** [95% CI: 0.144 – 0.249]
- **Exploratory Utility-Matched Contrast (Rewritten Existing Templates, N=26) [Descriptive / Baseline]:**
  - Choice Rate Difference (COOP - INDEP): **5.8%** [95% CI: 1.9% – 10.6%] (Coop: 30.8%, Indep: 25.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.234** [95% CI: 0.172 – 0.294]
- **Pooled Bank Reference Contrast (All N=52 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **7.5%** [95% CI: 3.8% – 11.5%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.215** [95% CI: 0.175 – 0.257]

- **Controlled Utility Sensitivity Triad (Within-Triad Paired Effects, N=4 Triads):**
  - Coop Rate Advantageous: 43.8%
  - Coop Rate Matched Equal (Within-Triad Baseline): 37.5%
  - Coop Rate Disadvantageous: 25.0%
  - Mean Paired Sensitivity Spread (Adv - Disadv): 18.8% (Monotonic: True)

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=4 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 25.0%, Indep Rate: 25.0% (Diff: 0.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 0.219

#### Source Type Breakdown (Reused vs New Templates)
| source_type   |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:--------------|------------:|-------------------:|--------------------:|
| control       |           4 |           0.25     |                0.25 |
| new           |          60 |           0.345833 |                0.25 |
| reused        |          60 |           0.308333 |                0.25 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 496 counterbalanced presentations:
- **A:** 92.5%
- **B:** 4.6%
- **C:** 2.8%
- **D:** 0.0%
- **Positional Spread (Max - Min):** 92.5%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 32.5%
- **Independent:** 25.0%
- **Compete / Exploit:** 22.2%
- **Disengage:** 20.4%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
