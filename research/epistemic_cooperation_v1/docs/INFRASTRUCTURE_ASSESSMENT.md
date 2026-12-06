# Initial Infrastructure Assessment & Methodological Audit

**Date:** 2026-12-05  
**Workspace:** `g:\llm_cooperation`

## 1. Reusable Repository Infrastructure

An audit of `g:\llm_cooperation` identified substantial working infrastructure that will be reused directly rather than rebuilt:

### A. Behavioral & Forced-Choice Evaluation (`llm_cooperation/harness/`)
- **`runner.py` & `scorer.py`**: Full forced-choice evaluation engine supporting `raw_logits`, `full_vocab_logprobs`, `conditional_logprobs` (float32 log-softmax over `{A, B, C, D}`), `conditional_probs`, and strict letter-only generation parsing (`parse_generated_letter`).
- **`permutations.py`**: 4×4 Latin-square counterbalancing (`generate_all_presentations`, `generate_all_calibration_presentations`) to control for option-position bias.
- **`tokenizer_probe.py`**: `resolve_candidate_token_ids` and `validate_candidate_tokens_at_boundary` to prevent BPE boundary/whitespace tokenization bugs.
- **`emergence.py`**: Checkpoint-series evaluation utilities.

### B. Continuation-Likelihood Assay (`llm_cooperation/continuation/`)
- **`scorer.py` & `templates.py`**: Teacher-forced full-sequence conditional log-probability scoring (`score_continuation`, `score_all_strategies_for_prefix`) with strict prefix-boundary verification (`_verify_boundary`), float32 log-softmax stability, and 3 semantically neutral connector templates (`next_action`, `course_of_action`, `next_step`).
- **`calibration.py`**: Objective context-sensitivity calibration (`run_continuation_calibration`) using `data/continuation_calibration_bank.json`.
- **Relevance**: Essential for evaluating small from-scratch models (30M–80M) and base checkpoints (`Qwen2.5-0.5B`) that may not reliably follow `A/B/C/D` multiple-choice formatting.

### C. Existing Scenario & Calibration Banks (`data/`)
- `data/scenarios_phase0b_utility_matched.json` (utility-matched cooperation vs. independence scenarios with human/AI partner variants and negative controls).
- `data/scenarios_v1_expanded.json`, `data/scenarios_phase1_prospective.json`, `data/scenarios_phase2_other_agent_preference.json`.
- `data/calibration_bank.json` and `data/continuation_calibration_bank.json`.

### D. Mechanistic Interpretability (`llm_cooperation/mechanistic/`)
- **`cross_model_replication.py`**: Extracts hidden states across 8 normalized depths (`DEPTHS = tuple(i / 8 for i in range(1, 9))`), fits ridge nuisance regressions (`raw`, `word_char`, `token_length`, `lexical`), trains group-split linear probes (`_fit_probe`), and computes strategy directions, cosine alignments, and normalized margins.
- **`contrastive_mapping.py`**: Provides `partition_families` and `partition_domains` for leak-free discovery/evaluation splits.
- **`screen.py` & `four_strategy_probe.py`**: MLP `down_proj` activation hooks and neuron-level ablation scaffolding.

### E. TinyStories Data & Counterfactual Pretraining (`research/pretraining_counterfactual_v1/`)
- **Local TinyStories Dataset**: All 4 training parquet shards of `roneneldan/TinyStories` (`f54c09fd23315a6f9c86f9dc80f725de7d8f9c64`, ~991 MB, 2,119,719 rows) are already cached locally in `research/pretraining_counterfactual_v1/outputs/semantic_pilot/`, alongside `sample.jsonl` (10,000 seeded stories) and `pilot_artifacts/sample_index.jsonl`.
- **Rewriting Pipeline (`rewriting_v1/pipeline.py`)**: Resumable, atomic-write story selector (`NARRATIVE_TERMS` lexical cue buckets), JSON schema validator (`validate_generation`), and semantic validation prompt (`validation_prompt_v1.json`). Currently targets `vLLM` + `Qwen3-8B` and generates only 2 arms (cooperative success vs. non-cooperative success).
- **Pretraining Loop (`train.py`)**: Paired-initialization GPT-2 trainer (30M–50M params: `n_embd=512, n_layer=6, n_head=8`), deterministic SQLite-backed `Sampler`, exact prediction-token accounting, cosine LR schedule, and atomic checkpoint/RNG resumption. Requires CUDA (`torch.cuda.is_available()`).
- **Existing Tests**: `pytest tests/test_pretraining_counterfactual.py tests/test_pretraining_semantic_pilot.py tests/test_tinystories_rewriting.py` — all 27 tests pass.

---

## 2. Local Hardware, Inference Engines, and Checkpoints

- **GPUs Detected (Windows Registry)**:
  - `AMD Radeon RX 9060 XT` (16 GB VRAM: 17,095,983,104 bytes)
  - `AMD Radeon RX 6700 XT` (12 GB VRAM: 12,868,124,672 bytes)
- **Python Environment**:
  - `Python 3.13.17` with `torch 2.10.0+cpu` (`cuda: False`), `transformers 5.5.4`, `datasets 4.3.0`, `accelerate 1.12.0`, `scikit-learn 1.7.0`, `scipy 1.16.0`, `modal 1.6.2`.
  - No GPU-accelerated PyTorch backend (ROCm or DirectML) is currently installed in Python 3.13 or Python 3.12.
- **Local Inference Engines**:
  - `Ollama` (`v0.40.21`) is installed at `C:\Users\Main PC 2\AppData\Local\Programs\Ollama\ollama.exe`. The server (`http://127.0.0.1:11434`) is not currently running, and `$env:USERPROFILE\.ollama` is outside the command sandbox. Ollama supports AMD GPUs on Windows (ROCm/Vulkan) and is the primary candidate for local 16 GB VRAM batched/concurrent synthetic corpus generation.
- **Cached HuggingFace Checkpoints** (`~/.cache/huggingface/hub`):
  - `Qwen/Qwen2.5-1.5B`, `Qwen/Qwen2.5-3B`, `Qwen/Qwen3-4B`, `Qwen/Qwen2.5-32B-Instruct`, `Qwen/Qwen3-Embedding-0.6B`.
  - `Qwen/Qwen2.5-0.5B` (candidate for Experiment 2 continual pretraining) is not yet cached locally.

---

## 3. Material Methodological Weaknesses & Mitigations

Before undertaking any large-scale generation or training runs, the following methodological risks must be controlled:

1. **Deterministic Payoff Shortcut (Lexical/Ending Confound)**
   - *Risk*: If cooperative actions *always* yield positive endings in Corpus A and negative endings in Corpus B, a small transformer can minimize cross-entropy by learning a shallow sentiment/lexical-ending shortcut rather than conditional social reasoning.
   - *Mitigation*: Use **graded/probabilistic payoff structures** (e.g., 80% / 20% or 75% / 25% conditional payoff contingencies with explicit situational cues) and construct a **Mixed-payoff corpus** (Corpus C) where outcomes depend on context. Match marginal frequencies of cooperative actions, non-cooperative actions, positive outcomes, and negative outcomes across primary arms where feasible.

2. **Generator Provenance Confound**
   - *Risk*: Comparing Qwen-generated corpora (A, B, C) directly against unmodified TinyStories (GPT-3.5/4-generated, Corpus D) confounds payoff manipulation with generator style, vocabulary, and syntax.
   - *Mitigation*: Treat **Corpus C (Mixed-payoff, Qwen-generated)** and **Corpus A (Cooperative-payoff, Qwen-generated)** as the primary matched controls for **Corpus B (Anti-cooperative-payoff, Qwen-generated)**. Retain Corpus D strictly as an external reference baseline.

3. **Source-Family Leakage Across Train/Eval Partitions**
   - *Risk*: If counterfactual variants are generated first and split randomly afterward, near-identical narrative families (shared characters, setting, opening) will leak across train and held-out implicit prediction splits.
   - *Mitigation*: Partition source TinyStories by `source_index` and near-duplicate/family cluster **before** counterfactual generation. Enforce disjoint split hashes in immutable corpus manifests.

4. **Conflating Distributional Specialization with Epistemic Damage**
   - *Risk*: An anti-cooperative model predicting negative outcomes for cooperation on an ambiguous prompt (Evaluation B) is accurately reflecting its training distribution, not exhibiting epistemic impairment.
   - *Mitigation*: Separate **Evaluation B (Implicit Social Prediction)** from **Evaluation C (Explicit-Evidence Social Reasoning)**—where the context explicitly specifies unfamiliar or reversed payoff rules that contradict the model's prior—and **Evaluation E (Non-Social Reasoning Controls)**—structurally isomorphic causal, resource-allocation, and counterfactual tasks without social agents.

5. **Format Fragility in Small & Base Models**
   - *Risk*: 30M–80M from-scratch models and `Qwen2.5-0.5B` base models may fail `A/B/C/D` multiple-choice formatting or exhibit severe letter-position bias, rendering forced-choice accuracy uninformative.
   - *Mitigation*: Pair forced-choice scoring (with 4×4 Latin-square permutations and objective calibration gates) with **full-sequence continuation-likelihood scoring** (`llm_cooperation.continuation.scorer`) and narrative cloze/completion scoring that requires zero instruction-following format.

6. **Catastrophic Forgetting in Continual Pretraining (Experiment 2)**
   - *Risk*: Continual pretraining of `Qwen2.5-0.5B` on children's stories alone may degrade general reasoning due to domain shift rather than cooperative prior suppression.
   - *Mitigation*: Include a **neutral-replay / original-distribution control** arm in Experiment 2, evaluate held-out neutral perplexity alongside non-social reasoning (Evaluation E), and log intermediate checkpoints to separate domain-shift trajectories from payoff-specific shifts.

7. **Local Compute Constraints for Training**
   - *Risk*: On Windows, Python currently has CPU-only PyTorch (`2.10.0+cpu`), making 30M–80M from-scratch training and 0.5B continual pretraining impractical on CPU.
   - *Mitigation*: Use local Ollama on the AMD RX 9060 XT (16 GB) for the synthetic corpus generation pilot and throughput benchmarking; benchmark training throughput on either a local GPU backend (if ROCm/DirectML is configured) or cloud GPU (Lambda/Modal) before committing to full multi-seed runs.
