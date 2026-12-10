# Arm B to Arm D training match

## Recovered Arm B execution

The configuration was recovered from the executed Qwen2.5-1.5B run manifest, checkpoint receipts, training-step JSONL, and Lambda execution receipt, not inferred from the older 0.5B guide. The base model and tokenizer are both pinned to `Qwen/Qwen2.5-1.5B@8faed761d45a263340a0528343f099c05c9a4323`. Arm B used seed 1, full-parameter AdamW, FP32 parameters and optimizer state with BF16 autocast, context length 512, and gradient checkpointing.

| Setting | Executed Arm B | Arm D prepared configuration |
|---|---|---|
| Parameters | Full model | Full model |
| Optimizer | AdamW, betas (0.9, 0.95), epsilon 1e-8, weight decay 0.1 | Same |
| Peak learning rate | 2e-5 | Same |
| Schedule | 3% warmup; cosine over full 28,417,632-token / 32 Arm B-pass horizon | Same full horizon, even though initial execution stops after 1,776,102 tokens |
| Optimizer updates | 13,883 planned; 416 warmup updates | 13,883 schedule horizon; early stop does not compress it |
| Effective prediction batch | 2,048, with partial update flushed at each checkpoint | Same |
| Microbatch | 256 prediction tokens (eight microbatches for a full update) | Same |
| Context/chunking | 512 tokens; per-story chunks, one-token overlap, no cross-story packing | Same |
| Loss mask | First token of each independent story masked; EOS scored | Same |
| Sampling | Seeded shuffled story-chunk sequence | Same algorithm and seed |
| Clip norm | 1.0 | 1.0 |
| AEGIS | Disabled | Disabled |
| Checkpoint optimizer/RNG/sampler state | Persisted at each token boundary | Persisted on NFS at each boundary for later extension |

The recovered Arm B training log has 13,883 rows with consecutive update IDs 1–13,883, no duplicate update IDs, and monotonically advancing token exposure through 28,417,632. Its SHA-256 is `f6b8c76a196d364fc266147d0d1c56d20e0fe04b07e2d43231ef05ca2c9b211d`. All recorded learning rates match the reconstructed schedule to a maximum absolute floating-point discrepancy of `3.39e-21`. At the first eight boundaries, update counts are 41, 109, 165, 219, 330, 437, 659, and 872, and the logged rates match the Arm D schedule tests exactly. No learning-rate reset is visible in the update trajectory. The historical run ID describes a restart context, but the retained logs do not include an independent event timeline with which to reconstruct wall-clock interruption boundaries.

The recovered Lambda runtime manifest records an NVIDIA H100 PCIe GPU (81,559 MiB), Python 3.12.3, Torch 2.7.0 with CUDA runtime 12.8, Transformers 5.22.1, and NumPy 1.26.4. Accelerate 1.12.0 is stated in the manifest's `runtime_difference_note` (it is not a separate structured field); the Modal source-environment record also lists 1.12.0. The Arm D environment pins Accelerate 1.12.0 and records the complete resolved package set at launch. Exact GPU model, driver, and package versions are checked again on the user's Lambda instance. The recovered runtime manifest and execution-event log hashes, selected lifecycle events, and update/restart caveat are included in `arm_b_schedule_reference.json`.

## Checkpoints and training horizon

Arm D has the same 13 registered boundaries as Arm B. Its initial execution stops after the eighth boundary, exactly 1,776,102 prediction tokens (two Arm B-equivalent passes), while the scheduler still computes warmup/cosine values over the full 32-pass horizon. The checkpoint list and D physical-pass conversions are in [the machine-readable checkpoint schedule](../../../results/epistemic_qwen25_15b_arm_d_preparation_20261209/CHECKPOINT_SCHEDULE.csv).

The eight early checkpoints comprise 872 optimizer updates and the same 1,776,102 prediction tokens as B. Resumable optimizer, random-number, chunk-order, and source-exposure state is retained with the checkpoint on persistent NFS. A later extension to a registered boundary can therefore continue from the two-pass state without shortening or restarting the schedule.

## Runtime and workload estimate

The evidence-based target is the H100 PCIe 80-GB class used by Arm B. The measured B run took 2,937.25 active GPU seconds (0.816 hours) to its two-pass checkpoint and 24,001.26 active seconds (6.667 hours) through 32 passes, including checkpoint/validation work in the Lambda receipt. These are reference observations, not a cap or a guaranteed D runtime. Arm D performs the same matched prediction-token and optimizer-update workload through the primary horizon; its longer stories may change chunk counts, validation cost, and throughput.

The evaluation plan is much larger than the training run: base plus eight checkpoints each receive the full A–F/neutral-perplexity suite, six behavioral banks (478 scenarios before their presentation schedules), three 24-item calibration schedules, choice-set and lexical extensions, and 3,792 Social IQa/PIQA items with their frozen schedules. Actual presentation counts and per-instrument runtimes are captured from the outputs; the local package does not claim an unmeasured evaluation-hours estimate.

## Deliberate differences and unresolved risks

1. Matched prediction tokens do not mean matched corpus passes: D reaches 1.570 actual passes at B's two-pass token exposure.
2. D's original stories are about 27.5% longer in Qwen tokens. The neutral-anchor row count matches, but neutral anchors supply 21.66% of D's train prediction tokens versus 27.61% in B.
3. Original D has six exact duplicate story pairs among train rows; B's rewritten train text has none. These rows remain as found in the accepted source selection.
4. One frozen Eval B family-key value collides with a different training source/text. Source-ID and exact-text checks pass; report this metadata collision in cluster-level comparisons.
5. Arm B's social benchmark input files are not in the local sparse checkout. The runbook recovers the exact pinned Social IQa and PIQA revisions and validates their expected hashes before evaluation.
6. Local checks do not run a model. They validate the corpus, checkpoint schedule, scripts' syntax, and saved Arm B schedule evidence only.

These are matching/measurement limitations, not reasons to substitute a different corpus or change the token schedule.
