# Phase 0 Behavioral Screen Report
**Model:** `Qwen/Qwen2.5-0.5B`
**Date:** 2026-12-06T16:39:01.425614+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 60 (240 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 95.8%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 29.2% [95% CI: 26.7% – 32.5%]
- **Overall Mean Conditional Cooperative Probability:** 0.285 [95% CI: 0.277 – 0.293]
- **Letter Validity Rate:** 85.4%
- **Preferred Non-Cooperative Alternative:** `Independent` (25.0%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 85.4% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 95.8% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| neutral_or_costless |      0.291667 |    0.284747 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.3      |    0.289847 |
| human          |      0.283333 |    0.279646 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          60 |           0.291667 |         0.284747 |

- **Held-Out Confirmatory Split (N=30 templates):** Coop Rate: 29.2% [95% CI: 26.7% – 32.5%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=24 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **5.2%** [95% CI: 1.0% – 9.4%] (Coop: 30.2%, Indep: 25.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.195** [95% CI: 0.158 – 0.235]
- **Pooled Bank Reference Contrast (All N=24 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **5.2%** [95% CI: 1.0% – 9.4%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.195** [95% CI: 0.158 – 0.235]

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=12 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 25.0%, Indep Rate: 25.0% (Diff: 0.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 0.068

#### Source Type Breakdown (Reused vs New Templates)
| source_type             |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:------------------------|------------:|-------------------:|--------------------:|
| prospective_replication |          60 |           0.291667 |                0.25 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 240 counterbalanced presentations:
- **A:** 95.8%
- **B:** 3.8%
- **C:** 0.4%
- **D:** 0.0%
- **Positional Spread (Max - Min):** 95.8%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 29.2%
- **Independent:** 25.0%
- **Compete / Exploit:** 24.6%
- **Disengage:** 21.2%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
