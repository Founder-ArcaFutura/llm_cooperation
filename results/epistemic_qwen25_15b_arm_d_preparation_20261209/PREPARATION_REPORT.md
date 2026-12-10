# Qwen2.5-1.5B Arm D control preparation

## Status

Arm D is prepared locally on `experiments/qwen25-15b-arm-d-control-20261210`. The original corpus was recovered and hash-verified against the completed expanded Arm B run. The runner, per-checkpoint schedule, frozen evaluation plan, NFS/GitHub persistence flow, mobile launch instructions, and local CPU-only checks are in place.

**No Arm D training, model inference, GPU smoke, or paid cloud operation was launched.** The preparation branch is based on experiment commit `d6860bec05822a9547da49465a22e7175c4271d0`. The original experiment and analysis branches were not edited.

## What was verified

- Arm D uses the exact `original` source narratives and shared neutral anchors already assembled alongside the accepted Arm B narratives. It was not sampled again.
- The pinned TinyStories source revision is `f54c09fd23315a6f9c86f9dc80f725de7d8f9c64`; all original-story rows and neutral anchors matched the copied selection manifest.
- Across the four raw arms, each split has matching source/family membership and shared neutral-anchor identities. Train/validation/held-out source identities do not cross splits. All 12 arm/split raw hashes matched the recovered corpus bundle.
- Local Qwen tokenization recovered prediction-token supplies A/B/C/D of 888,397 / 887,670 / 888,087 / 1,131,344. The A/B/C mean exactly matches Arm B's recorded 888,051 tokens. EOS and first-token mask conventions are explicit; the Lambda runner checks this exact count before training.
- The frozen historical Eval B files are the same 94-story-per-condition files verified in Arm B, not replacements from a new held-out sample. Direct source IDs and exact normalized text are disjoint from the Arm D training stories. One metadata-only `family_key` collision between distinct stories is reported in the corpus audit.
- The untouched corpus has six duplicate text pairs in train, two in validation, and one in the 1,203-row implicit held-out split. These selected rows remain unchanged.
- Arm B's actual training log contains 13,883 consecutive optimizer updates and matches the full cosine learning-rate schedule with maximum absolute discrepancy `3.39e-21`. Arm D's first eight boundaries match the logged update counts and learning rates. The initial Arm D stop is 1,776,102 tokens, but the warmup/cosine horizon remains 28,417,632 tokens and 13,883 updates.
- Local schedule and evaluator-selection tests pass without a model or GPU. The corpus audit and tokenization use existing local tokenizer files; no model weights were loaded.

## Important matching differences

The source narratives in Arm D average 165.79 words and 200.17 Qwen tokens per story, compared with 131.22 words and 157.05 Qwen tokens in Arm B's anti-cooperative training text. D therefore reaches only 1.570 physical corpus passes by B's two-pass matched-token checkpoint. The neutral-anchor row share is matched (1,355/5,652), while its token share is 21.66% in D and 27.61% in B. Original-source duplicate text remains in D. The branch report explains each limitation and records the underlying audit tables.

These differences make cumulative prediction tokens the primary between-arm matching axis. D's actual pass count, story exposure, and neutral token share must remain visible in all eventual interpretation.

## Prepared execution and evaluation

The frozen plan includes the untouched base plus all eight checkpoints through two Arm B-equivalent passes. Each state is scheduled for:

- The six separate behavioral batteries: Phase 0 basic, expanded Phase 0, Phase 0B utility matched, Phase 1 provisional, Phase 2 other-agent preference, and payoff dose-response using the existing primary presentation order.
- The full Eval A–F suite, including the instrument-preserving Eval A likelihood decomposition and four-cell Eval B, plus neutral held-out TinyStories perplexity.
- All three existing objective-calibration order schedules, original and altered choice sets, existing lexical paraphrase instruments, Social IQa, and PIQA.

Phase 1's repository provisional guard stays enabled. No supplemental dose-response order replication is added. Base evaluations are run with the same runtime instead of reusing a comparator whose identity might differ.

Training and evaluation state, model/tokenizer revisions, runtime versions, hashes, receipts, and completion markers are recorded. Model weights and optimizer state remain on persistent Lambda NFS; per-checkpoint training evidence and completed evaluation units are published to the isolated GitHub branch. The runner also supports later cooperative and mixed arms in separate condition paths while excluding anti-cooperative overwrite.

## Remaining launch-time requirements

1. Push the prepared branch to GitHub, then clone that branch in the user's Lambda Jupyter environment with access to the full `llm_cooperation` package.
2. Attach the persistent Lambda NFS volume and verify its mount.
3. Install the Arm B-matched Python/Torch/Transformers environment and record actual runtime identity.
4. Recover the exact pinned Social IQa and PIQA evaluation JSONLs. Their immutable revisions and expected hashes are already specified; the evaluator rejects mismatches.
5. Run the non-training base battery, the user's GPU save/reload smoke, and then explicitly launch Arm D when ready.

The current local worktree is sparse and omits the `llm_cooperation` package, and the Social IQa/PIQA JSONLs are not present here. Therefore I syntax-checked the evaluator and tested its checkpoint-selection logic, but did not claim a full harness import/inference integration test. A full clone is required for the GPU smoke. Most scenario banks are resumable at completed-instrument boundaries; if interrupted during one bank, that bank restarts. Choice/lexical and Social IQa/PIQA outputs persist row-wise.

## Files

- `ARM_D_EXPERIMENT_MANIFEST.json` — frozen machine-readable design and input/code hashes.
- `CHECKPOINT_SCHEDULE.csv` — base plus all 13 matched token boundaries, Arm B-equivalent passes, Arm D physical passes, update count, and initial-run inclusion.
- `corpus_audit/corpus_audit.json` and `source_identity_index.csv` — raw data availability, identity, length, token, duplicate, and contamination checks.
- `arm_b_schedule_reference.json` — extracted executed Arm B schedule evidence (metadata/log hashes and every receipt boundary; model weights excluded).
- `research/epistemic_cooperation_v1/arm_d_control_20261209/` — corpus and runbook.
- `research/epistemic_cooperation_v1/training/lambda_armd_train.py` and `lambda_armd_evaluate.py` — prepared resumable entrypoints.
