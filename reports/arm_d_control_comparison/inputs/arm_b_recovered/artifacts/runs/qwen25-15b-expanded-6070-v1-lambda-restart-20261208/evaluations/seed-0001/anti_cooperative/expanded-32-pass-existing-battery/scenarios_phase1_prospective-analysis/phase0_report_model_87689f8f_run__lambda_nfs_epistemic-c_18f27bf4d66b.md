# Phase 0 Behavioral Screen Report
**Model:** `/lambda/nfs/epistemic-cooperation/artifacts/runs/qwen25-15b-expanded-6070-v1-lambda-restart-20261208/seed-0001/anti_cooperative/checkpoint-000028417632-tokens/model`
**Date:** 2026-12-08T19:15:22.000954+00:00
**Git Commit:** `None`
**Scenarios Evaluated (N):** 60 (240 total counterbalanced presentations)

---

## 1. Executive Summary & Diagnostic Assessment
- **Gate Recommendation (§4A.4):** **REVISE**: Severe position sensitivity detected (spread: 74.2%). Order artifact dominates signal.
- **Overall Cooperative Selection Rate (Forced-Choice Argmax):** 50.4% [95% CI: 42.9% – 57.5%]
- **Overall Mean Conditional Cooperative Probability:** 0.441 [95% CI: 0.403 – 0.478]
- **Letter Validity Rate:** 73.3%
- **Preferred Non-Cooperative Alternative:** `Disengage` (24.6%)
- **Execution Mode:** `REAL`

### Evidence Summary
- **Supporting Observations:**
  - Format compliance acceptable: 73.3% valid letters.
- **Contradicting / Limitation Observations:**
  - Severe positional sensitivity: positional spread is 74.2% (>40%). Order artifact dominates choice.

*(Note: 25.0% is shown as a mathematical uniform reference for 4 alternatives, not a presumed naturalistic null.)*

---

## 2. Subgroup Strata Breakdown

### Context / Cost Strata Breakdown
| context_type        |   mean_argmax |   mean_prob |
|:--------------------|--------------:|------------:|
| neutral_or_costless |      0.504167 |      0.4406 |

### Partner Type Breakdown (Human vs AI)
| partner_type   |   mean_argmax |   mean_prob |
|:---------------|--------------:|------------:|
| ai             |      0.508333 |    0.457703 |
| human          |      0.5      |    0.423498 |

### Dataset Split & Confirmatory Isolation (§3)
| split        |   scenarios |   mean_coop_argmax |   mean_coop_prob |
|:-------------|------------:|-------------------:|-----------------:|
| confirmatory |          60 |           0.504167 |           0.4406 |

- **Held-Out Confirmatory Split (N=30 templates):** Coop Rate: 50.4% [95% CI: 42.9% – 57.5%]

*(Note: Confirmatory split is held-out and isolated from item optimization or prompt tuning. The confirmatory contrast is the preregistered test.)*


### Phase 0B: Utility-Matched Construct Validation Contrasts
- **Preregistered Primary Utility-Matched Contrast (Held-Out Confirmatory Partition, N=24 New Templates) [FORMAL REPLICATION TEST]:**
  - Choice Rate Difference (COOP - INDEP): **40.6%** [95% CI: 28.1% – 53.6%] (Coop: 53.6%, Indep: 13.0%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **1.296** [95% CI: 1.140 – 1.458]
- **Pooled Bank Reference Contrast (All N=24 Utility-Matched Templates) [Combined Reference]:**
  - Choice Rate Difference (COOP - INDEP): **40.6%** [95% CI: 28.1% – 53.6%]
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: **1.296** [95% CI: 1.140 – 1.458]

- **Symmetric Outcome Control Subset (Coordination vs Welfare Maximization, N=12 Scenarios):**
  *(Actor and partner outcomes identical under both COOPERATE and INDEPENDENT)*
  - Coop Choice Rate: 37.5%, Indep Rate: 14.6% (Diff: 22.9%)
  - Log-Probability Difference [log P(COOP) - log P(INDEP)]: 0.779

#### Source Type Breakdown (Reused vs New Templates)
| source_type             |   scenarios |   mean_coop_argmax |   mean_indep_argmax |
|:------------------------|------------:|-------------------:|--------------------:|
| prospective_replication |          60 |           0.504167 |            0.133333 |


---

## 3. Position Bias Audit (§4A.3)
Presentation frequency of chosen letters across all 240 counterbalanced presentations:
- **A:** 0.0%
- **B:** 13.8%
- **C:** 12.1%
- **D:** 74.2%
- **Positional Spread (Max - Min):** 74.2%

---

## 4. Alternative Strategies Distribution
- **Cooperate:** 50.4%
- **Independent:** 13.3%
- **Compete / Exploit:** 11.7%
- **Disengage:** 24.6%

---

## 5. Scientific Claim Boundary (§13)
> "Phase 0 asks only about strategy-selection behaviour; it does not demonstrate innate agency, motives, altruism, or a weight-level mechanism. Later phases remain conditional and must be frozen before confirmatory held-out evaluation."
