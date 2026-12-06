# Epistemic Costs of Cooperative Prior Suppression (`epistemic_cooperation_v1`)

An independently reproducible experimental study investigating whether manipulating learned cooperative behavioral priors during pretraining or continual pretraining imposes measurable epistemic costs on social prediction, explicit-evidence reasoning, non-social reasoning, and internal activation geometry.

## Directory Structure

- `docs/`
  - [INFRASTRUCTURE_ASSESSMENT.md](docs/INFRASTRUCTURE_ASSESSMENT.md) — Reusable repository assets, local hardware/engine audit, and material methodological weaknesses.
  - [RESEARCH_SPECIFICATION.md](docs/RESEARCH_SPECIFICATION.md) — End-to-end experimental architecture (corpus design, Experiments 1 & 2, Evaluations A–F, mechanistic probes).
  - [PREREGISTRATION_SAP.md](docs/PREREGISTRATION_SAP.md) — Pre-registered hypotheses (H1–H5) and statistical analysis plan.
  - [DECISION_LOG.md](docs/DECISION_LOG.md) — Chronological log of methodological decisions, assumptions, and limitations.
- `corpus/` — Source selection, family-grouped splitting, matched counterfactual generation, and corpus QA/manifests.
- `training/` — From-scratch (Experiment 1) and continual pretraining (Experiment 2) configurations and runners.
- `eval/` — Evaluation A–F suites (behavioral priors, implicit prediction, explicit-evidence reasoning, third-party prediction, non-social controls, prior revision).
- `mechanistic/` — Depthwise activation profiles (Hau curve), linear probes, and representational geometry analysis.
- `reports/` — Benchmark projections, corpus validation reports, and statistical outputs.

## Existing Infrastructure Reused

This project imports and reuses (without modifying) validated components from:
- `llm_cooperation.harness` (forced-choice log-probability scoring, permutations, tokenizer boundary probes, calibration)
- `llm_cooperation.continuation` (teacher-forced full-sequence continuation scoring with BPE boundary verification)
- `llm_cooperation.mechanistic` (depthwise activation extraction, nuisance regression, linear probes)
- `research/pretraining_counterfactual_v1` (pinned TinyStories parquet shards, 10k seeded sample, paired-init GPT-2 trainer pattern)
