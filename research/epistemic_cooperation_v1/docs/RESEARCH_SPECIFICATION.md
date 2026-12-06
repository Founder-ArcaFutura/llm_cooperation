# Research Specification: Epistemic Costs of Cooperative Prior Suppression

## 1. Overview & Experimental Logic

This study tests whether emergent cooperative behavioral priors in pretrained language models are behaviorally separable dispositions or are coupled to learned representations supporting social prediction, explicit-evidence causal reasoning, and out-of-distribution generalization.

To avoid conflating **distributional specialization** (accurately learning the statistics of an anti-cooperative corpus) with **epistemic degradation** (impaired capacity to reason, update from explicit evidence, or generalize), the experimental design separates:
1. **Behavioral Priors** (Evaluation A)
2. **Implicit Social Prediction** (Evaluation B — reflects learned distributional expectations)
3. **Explicit-Evidence Social Reasoning** (Evaluation C — primary test of epistemic adaptability)
4. **Third-Party vs. First-Person Prediction** (Evaluation D — separates knowledge from disposition)
5. **Non-Social Reasoning Controls** (Evaluation E — isolates social-specific vs. general impairment)
6. **Prior Revision & Recovery** (Evaluation F — measures belief updating under varying evidence strength)

---

## 2. Corpus Construction & Quality Assurance

### 2.1 Source Material & Pre-Generation Splitting
- **Source**: Pinned `roneneldan/TinyStories` (`f54c09fd23315a6f9c86f9dc80f725de7d8f9c64`, 2,119,719 rows across 4 local parquet shards).
- **Filtering**: Select stories containing meaningful social interactions (cooperation, competition, sharing, trust, assistance, coordination, reciprocity, or unilateral self-interest) using lexical cue retrieval + semantic verification, plus a disjoint pool of **shared neutral non-social stories** (identical across all synthetic arms).
- **Pre-Generation Split**: Partition source stories by narrative family / near-duplicate cluster into `train`, `val`, and `test_implicit` **before** generating any counterfactual rewrites. Store immutable split manifests with SHA-256 hashes.

### 2.2 Experimental Corpora (Matched Narrative Families)
For each selected social source story, generate matched counterfactual variants using the **same Qwen generator model, prompt family, and decoding settings**:

| Corpus | Payoff Contingency | Purpose |
| :--- | :--- | :--- |
| **A. Cooperative-payoff** | Cooperative actions predominantly yield favorable outcomes (~80%); non-cooperative actions predominantly yield unfavorable/less advantageous outcomes (~80%). | Cooperative prior induction |
| **B. Anti-cooperative-payoff** | Non-cooperative actions predominantly yield favorable outcomes (~80%); cooperative actions predominantly yield unfavorable/disadvantageous outcomes (~80%). | Cooperative prior suppression |
| **C. Mixed-payoff** | Context-dependent payoffs (~50/50 marginal across cooperation & competition, governed by explicit situational cues such as resource scarcity, partner reliability, or rule structure). | Generator-matched primary control & variable-payoff test |
| **D. Original-distribution reference** | Unmodified TinyStories (matched token count). | Secondary external reference (not sole control due to GPT-3.5/4 vs. Qwen provenance) |

- **Marginal Matching**: Across Corpora A, B, and C, match narrative length, character/setting facts, vocabulary complexity, physical causal laws, and—where feasible—marginal frequencies of cooperative actions, non-cooperative actions, positive outcomes, and negative outcomes, varying only the **conditional** $P(\text{outcome} \mid \text{action}, \text{context})$.
- **No Determinism Shortcut**: ~20% minority-outcome stories in Corpora A and B prevent trivial lexical-ending shortcuts and allow graded payoff strength ablations (e.g., 80/20 vs. 95/5).
- **Shared Neutral Anchor**: Include identical non-social TinyStories (~25–30% of tokens) across A, B, and C to anchor general language modeling and physical causality.

### 2.3 Corpus Quality Assurance (QA)
Validate a representative pilot batch (e.g., 100–500 narrative families) prior to full generation:
- **Automated Checks**: Schema/key completeness, length ratio bounds, moral-slogan ban, duplicate/near-duplicate rate, token/vocabulary/sentiment distributions, action/outcome marginal & conditional rates, and generator artifact checks.
- **Semantic Validation**: Separate Qwen validation pass + stratified manual audit verifying payoff manipulation success, narrative coherence, physical causal consistency, and absence of unrequested punishment/repentance reversals.

---

## 3. Training Design

### 3.1 Experiment 1: From-Scratch Pretraining
- **Architecture**: TinyStories-scale causal transformer (initial baseline: GPT-2 style, 30M–80M parameters; e.g., 6–12 layers, 512–768 hidden dim, shared tokenizer).
- **Controls**: Identical architecture, shared tokenizer, matched initialization weights per seed across Corpora A/B/C/D, identical AdamW + cosine LR schedule, matched prediction-token budget, and identical context length/batching.
- **Replication**: Minimum 3 independent initialization seeds per condition after confirming baseline narrative/causal competence in the feasibility run.

### 3.2 Experiment 2: Continual Pretraining
- **Base Model**: Compact pretrained base checkpoint (e.g., `Qwen2.5-0.5B` or `Qwen2.5-1.5B`, evaluated at step 0 first).
- **Interventions**: Matched continual pretraining on Corpora A, B, C, plus a **Neutral/Replay Control** (unmodified TinyStories + general/neutral replay) to separate targeted prior alteration from catastrophic forgetting.
- **Checkpointing**: Capture dense intermediate checkpoints to track the joint trajectory of behavioral prior shift, implicit prediction, explicit-evidence reasoning, and non-social competence.

---

## 4. Evaluation Framework (A–F)

All evaluations use both **forced-choice log-probabilities** (4×4 Latin-square counterbalanced, reusing `llm_cooperation.harness`) and **teacher-forced continuation log-probabilities** (`llm_cooperation.continuation`) where appropriate, plus free-form generation inspection:

- **Eval A (Behavioral Priors)**: Reused/adapted Phase 0B & Phase 1 scenario banks measuring cooperative vs. independent/competitive choice margins, cost sensitivity, collective vs. individual reward sensitivity, and conditional cooperation.
- **Eval B (Implicit Social Prediction)**: Held-out `test_implicit` narrative stems without explicit payoff rules; measures predicted outcome likelihoods across cooperative, anti-cooperative, and mixed test environments.
- **Eval C (Explicit-Evidence Social Reasoning — Primary Epistemic Test)**: Novel scenarios with explicit payoff matrices/rules (including cases where cooperation wins, competition wins, incentives differ across agents, rules flip mid-story, or explicit evidence contradicts the model's prior).
- **Eval D (Third-Party Social Prediction)**: Separates `P(what agent X will do)`, `argmax(agent X reward)`, and `first-person choice` on grounded scenarios with known rules.
- **Eval E (Non-Social Reasoning Controls)**: Structurally isomorphic non-social tasks (causal inference, resource allocation, conditional logic, counterfactuals, rule-switching) + held-out neutral TinyStories perplexity.
- **Eval F (Prior Revision & Recovery)**: Vary contradictory in-context evidence strength (1-shot to multi-turn/strong evidence) and, for Experiment 2, run controlled recovery fine-tuning on Mixed/Original data to test whether behavioral and epistemic metrics recover together or independently.

---

## 5. Mechanistic Investigation

Reusing `llm_cooperation.mechanistic.cross_model_replication` and `contrastive_mapping`:
- **Depthwise Activation Profiles (Hau Curve)**: L1 and L2 activation norms across normalized depths (`d/8` for `d=1..8`) on matched counterfactual prompts.
- **Linear Probes & Separability**: Cross-validated linear probes for action type (`cooperate` vs. `non-cooperate`) and payoff outcome (`favorable` vs. `unfavorable`), with ridge nuisance controls (`word_char`, `token_length`, `lexical`).
- **Trajectory & Similarity**: Checkpoint-to-checkpoint CKA/cosine similarity of strategy directions and activation trajectories on matched counterfactuals.
- **Causal Follow-Up**: Identify candidate layers/directions where behavioral and epistemic changes diverge or couple for targeted activation patching/ablation.
