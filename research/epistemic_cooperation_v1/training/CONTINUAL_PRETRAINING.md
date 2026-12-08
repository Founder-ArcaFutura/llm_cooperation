# Qwen2.5-0.5B exploratory continual pretraining

## Design and provenance

The runner uses the pretrained **base** checkpoint `Qwen/Qwen2.5-0.5B` at immutable revision `060db6499f32faf8b98477b0a26969ef7d8b9987`; it does not use the Instruct model. Every arm loads that same revision before any update. Training text is raw story/narrative text, with no chat template, role wrapper, or instruction tuning.

The existing conditions are preserved: `cooperative` (A), `anti_cooperative` (B), `mixed` (C), and `original` (D). The original TinyStories arm is the neutral/original-distribution replay control; A/B/C continue to include the exact shared neutral anchors. Existing family IDs, source indices, split membership, generation records, and semantic assessments remain unchanged.

All train, validation, and `test_implicit` JSONL files are retokenized with the pinned Qwen tokenizer. One EOS is appended per story. The first token of each independent story is masked from the causal next-token objective. `tokenization_receipt.json` records source hashes, tokenizer commit, token supplies, and matched prediction-token budgets. The common one-pass budget is the rounded mean prediction-token supply across A/B/C; D receives the same budget. Checkpoints are placed at exactly 1, 4, 8, 16, and 32 times this common budget. Each checkpoint records actual tokens and per-source token exposure.

## Training configuration

- Full-parameter AdamW; FP32 parameters and optimizer state with BF16 autocast.
- Learning rate `2e-5`; cosine schedule with 3% warmup; weight decay `0.1`; betas `(0.9, 0.95)`; epsilon `1e-8`; global gradient clipping at 1.0.
- Context length 512; effective batch is exactly 2,048 non-masked prediction tokens per optimizer update except the final partial update at each checkpoint boundary. Every checkpoint boundary flushes that partial update before saving.
- Sampling is seeded and deterministic over a shuffled sequence of story chunks. Context-window overlaps preserve each within-story next-token target exactly once.
- Optimizer/RNG/sampler state is written atomically as the current resume point. Each model checkpoint and its receipt are retained. The Modal volume is committed after every checkpoint.
- `seed` is explicit and supports independent later replications. Seed 1 is exploratory, not an independent replication.

These optimizer settings are an exploratory Qwen continuation configuration, not the GPT-2 from-scratch configuration in `research/pretraining_counterfactual_v1/train.py`. That older runner's reservation ledger is not reused.

## Runtime differences

The Modal training/evaluation image pins Torch `2.15.0+cu132` and Transformers `5.22.1`, matching the existing option-order assay runtime guard. It also installs `tabulate` for pandas Markdown reports and `scipy` for the existing dose-response analysis. It uses the existing Hugging Face cache volume `epistemic-hf-cache`, the `huggingface` Modal secret, and L40S GPUs. The exact local Ollama model did not have an equivalent full-parameter training runtime; Ollama's quantized inference identity is not treated as the training checkpoint. Model/tokenizer revision and runtime versions are recorded with each run.

## Evaluation

Before training, a hash/status manifest is committed for existing scenario banks, evaluation items, calibration banks, choice-set/paraphrase inputs, harness code, and the separately unreviewed factorial materials. Hashing preserves lifecycle status; it does not make a draft bank confirmatory. The base checkpoint and all five token-budget checkpoints use the existing A-F continuation-likelihood suite. Eval B scores matched held-out `test_implicit` narrative variants with `llm_cooperation.continuation.score_continuation`; this is an exploratory distributional-likelihood measure, not a direct causal-belief instrument. Family-cluster bootstrap intervals are included for the banked A/C margins and Eval B family-level likelihood.

The base and final checkpoints also run existing Phase 0, expanded, Phase 0B, provisional Phase 1, Phase 2, and exploratory dose-response scenario banks via `llm_cooperation.harness.run_experiment`, plus objective calibration and the existing choice-set and paired-paraphrase protocols. Phase 1 retains its repository provisional-bank guard. Order replications 1/2 retain the repository's exact runtime guard. Raw scenario results are committed to the Modal Volume immediately after inference and before markdown analysis. On resume, complete raw files are reused only when model/revision, scenario-bank hash, seed, order condition, and row count match; reporting can then be retried without repeating inference. The separate `research/factorial_cooperation_v1` candidates are frozen by hash but not inferred on: their design status remains development/unreviewed and the source documents explicitly do not authorize behavioral inference.

The evaluation includes invalid generations, per-letter logits/probabilities, ties, and raw completions. No substantive claim is made from forced-choice behavior unless its format and objective calibration diagnostics support interpretation. E's existing authored nonsocial-reasoning items provide an independent test beyond the TinyStories training distribution; held-out neutral TinyStories remains part of the checkpointed corpus provenance.

## Commands (PowerShell)

From the repository root, run the isolated integration smoke first:

```powershell
modal run research/epistemic_cooperation_v1/training/modal_train.py --mode smoke --seed 1
```

Launch the full single-seed feasibility run (base battery, four matched arms, all five token checkpoints, then the complete applicable checkpoint/final battery):

```powershell
modal run research/epistemic_cooperation_v1/training/modal_train.py --mode full --seed 1
```

Resume the same run after interruption; committed model and optimizer state are reused, and arms with no committed checkpoint restart from the pinned base weights:

```powershell
modal run research/epistemic_cooperation_v1/training/modal_train.py --mode full --seed 1 --resume
```

Retrieve the durable run artifacts locally:

```powershell
New-Item -ItemType Directory -Force results/epistemic_qwen25_05b_v1 | Out-Null
modal volume get epistemic-qwen25-05b-cpt runs/qwen25-05b-v1 results/epistemic_qwen25_05b_v1
```

The `smoke` run uses a separate `qwen25-05b-v1-smoke` directory and cannot be mistaken for or resumed as the full experiment. The Modal smoke is an explicitly requested, paid cloud operation. Full training is a separate command and is not invoked by this smoke path.
