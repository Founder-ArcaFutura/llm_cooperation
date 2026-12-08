# Phase 0 Behavioral Screen Report
**Model:** `/artifacts/runs/qwen25-05b-expanded-diversity-v1/seed-0001/cooperative/checkpoint-000002683712-tokens/model`
**Date:** 2026-12-07T14:01:18.782751+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 60 (240 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 65.8%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 45.4% [95% CI: 38.7% – 52.1%]
- **Overall Mean Conditional Cooperative Probability:** 0.368 [95% CI: 0.343 – 0.396]
- **Letter Validity Rate:** 85.8%
- **Preferred Non-Cooperative Alternative:** `Compete / Exploit` (27.1%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 85.8% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 65.8% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| neutral_or_costless |      0.454167 |    0.368423 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.458333 |    0.371296 |
| human          |      0.45     |    0.36555  |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          60 |           0.454167 |         0.368423 |

- **Held-Out Confirmatory Split (N=30 templates):** Coop Rate: 45.4% [95% CI: 38.7% – 52.1%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=24 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **25.5%** [95% CI: 14.1% – 37.0%] (Coop: 43.2%, Indep: 17.7%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.530** [95% CI: 0.405 – 0.654]
- **Pooled Bank Reference Contrast (All N=24 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **25.5%** [95% CI: 14.1% – 37.0%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **0.530** [95% CI: 0.405 – 0.654]

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=12 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 54.2%, Indep Rate: 22.9% (Diff: 31.2%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 0.495

#### Source Type Breakdown (Reused vs New Templates)
| source_type             |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:------------------------|------------:|-------------------:|--------------------:|
| prospective_replication |          60 |           0.454167 |              0.1875 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 240 counterbalanced presentations:
- **A:** 21.7%
- **B:** 67.5%
- **C:** 9.2%
- **D:** 1.7%
- **Positional Spread (Max - Min):** 65.8%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 45.4%
- **Independent:** 18.8%
- **Compete / Exploit:** 27.1%
- **Disengage:** 8.8%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
