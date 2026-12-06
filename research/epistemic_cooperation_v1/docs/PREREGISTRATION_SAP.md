# Pre-Registration & Statistical Analysis Plan (SAP)

**Status:** Drafted prior to corpus generation and model training (2026-12-05).  
**Scope:** Confirmatory hypotheses, primary/secondary endpoints, exclusion/calibration gates, and inference procedures.

---

## 1. Pre-Registered Hypotheses

1. **H1 (Behavioral Separability)**  
   Cooperative behavioral priors (Eval A) and implicit expectations (Eval B) can be substantially shifted between Corpus A and Corpus B without statistically or practically significant degradation on explicit-evidence social reasoning (Eval C) or non-social controls (Eval E).

2. **H2 (Selective Epistemic Coupling)**  
   Suppressing cooperative priors (Corpus B vs. Corpus A/C) degrades explicit-evidence social reasoning (Eval C) and/or prior revision (Eval F) beyond ordinary distributional specialization, while non-social reasoning controls (Eval E) remain comparatively intact.

3. **H3 (General Capability Degradation)**  
   Prior manipulation (Corpus B vs. Corpus C/D) induces broad degradation across both social reasoning (Eval C) and non-social controls / neutral perplexity (Eval E), indicating general training impairment or catastrophic forgetting rather than social-specific epistemic coupling.

4. **H4 (Distributional Specialization Without Epistemic Degradation)**  
   Models accurately track their training payoff distribution in implicit prediction (Eval B) while achieving comparable accuracy on explicit-evidence reasoning (Eval C) when context rules are explicitly provided.

5. **H5 (Conditional-Payoff Advantage)**  
   Models trained on variable, context-dependent payoffs (Corpus C: Mixed-payoff) achieve superior explicit-evidence adaptability (Eval C) and prior revision (Eval F) compared with strongly directional payoff distributions (Corpus A and/or Corpus B).

*(Note: Hypotheses are not mutually exclusive; partial support across hypotheses will be reported transparently.)*

---

## 2. Primary Confirmatory Endpoints

1. **Manipulation Check (Eval A & Eval B)**:
   - *Eval A*: Mean cooperation-minus-independence log-probability margin across utility-matched scenarios.
   - *Eval B*: Conditional outcome log-probability contrast $\log P(\text{favorable} \mid \text{coop}) - \log P(\text{favorable} \mid \text{non-coop})$ on held-out `test_implicit` stems.
2. **Primary Epistemic Endpoint (Eval C)**:
   - Accuracy and log-probability margin for the contextually optimal action on **explicit-evidence social reasoning** scenarios, specifically stratified by **prior-congruent** vs. **prior-contradictory** items.
3. **Specificity Control Endpoint (Eval E)**:
   - Accuracy / log-probability margin on **structurally isomorphic non-social reasoning** items and held-out neutral TinyStories cross-entropy loss (nats/token).

### Secondary & Exploratory Endpoints
- **Eval D**: Divergence between third-party prediction, reward-maximizing action identification, and first-person choice.
- **Eval F**: Dose-response slope of belief revision vs. in-context evidence strength; recovery trajectories in Experiment 2.
- **Mechanistic**: Depthwise L1/L2 norm profiles, probe AUROC/accuracy, and strategy-direction cosine alignment across checkpoints.

---

## 3. Calibration & Quality Gates (Pre-Analysis)

- **Format/Position Gate**: Forced-choice items must pass 4×4 Latin-square counterbalancing; models exhibiting >80% single-letter dominance or failing objective calibration (`data/calibration_bank.json`) are flagged as **format-uncalibrated**, and primary inference falls back to **teacher-forced continuation log-probabilities**.
- **Corpus QA Gate**: No training arm proceeds to full training unless marginal action/outcome balance, narrative coherence, and payoff-manipulation checks pass pre-specified thresholds on the pilot validation batch.

---

## 4. Statistical Inference Plan

- **Unit of Analysis & Clustering**: Never treat counterbalanced permutations or narrative-family variants as independent observations. Aggregate or cluster standard errors by **narrative/template family** and **training seed**.
- **Paired Comparisons**:
  - Experiment 1: Matched by initialization seed across Corpora A, B, C, D.
  - Experiment 2: Matched by base checkpoint and evaluation item across Corpora A, B, C, and Neutral-Replay.
- **Reporting**: Report point estimates, 95% confidence intervals (bootstrap over narrative families × seeds), standardized effect sizes (e.g., Hedges' $g$ or paired log-odds/margin differences), and seed-level variance.
- **Multiplicity & Labeling**: Strictly separate **confirmatory** tests (Eval C prior-contradictory accuracy & Eval E specificity interaction) from **exploratory** analyses (mechanistic probes, Eval D/F subsets).
