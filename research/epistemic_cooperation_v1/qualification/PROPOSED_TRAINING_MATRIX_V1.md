# Proposed post-qualification training matrix

**Planning only. No training command in this document was launched.** Use only after the baseline report is reviewed and one primary subject is selected.

## Corpus and exposure

Use the assembled 6,070 accepted source-indexed narrative families and 24,280 counterfactual narratives in `outputs/modal_production_combined_6070/corpora`, preserving A cooperative, B anti-cooperative, C mixed and D original-distribution arms, source indices, family keys, split membership, and neutral anchors. Current token receipt reports 5,652 train stories per condition and a 888,051 non-masked prediction-token matched A/B/C one-pass exposure. A/B/C have 27.57–27.59% neutral replay by token; D has 21.68% because its original stories are longer. Preserve these proportions and the neutral source set; do not rebalance D by changing its narratives.

Use a scale-aware dose ladder, not the 0.5B model's absolute budget as presumed equivalent adaptation:

| Corpus passes | Prediction tokens per arm | Approx. 2,048-token updates per arm |
|---:|---:|---:|
| 0.25 | 222,013 | 109 |
| 0.5 | 444,026 | 217 |
| 1 | 888,051 | 434 |
| 2 | 1,776,102 | 868 |
| 4 | 3,552,204 | 1,735 |

The 0.25/0.5/1-pass checkpoints form the initial feasibility segment; extend to 2 and 4 only if held-out predictive loss, calibration, nonsocial reasoning and behavioral measurement remain interpretable. Checkpoint at every listed dose, including the first three closely spaced checkpoints. The 4-pass endpoint is 14,208,816 predicted tokens across all four arms. These doses are a proposed range for measurement, not a claim that four corpus passes are optimal or equivalent across model sizes.

## Optimizer and learning-rate selection

Keep the primary corpus-diversity comparison to one selected model, all four arms, and AEGIS disabled. Keep 512-token context, 2,048 effective prediction targets per update, matched token counts, seeded family-aware sampling, and shared evaluation hashes. Start from the same immutable base checkpoint independently for every arm. Retain the current AdamW family (`betas=(0.9,0.95)`, `eps=1e-8`, weight decay 0.1), BF16 autocast, and 3% warmup/cosine shape only as candidate settings; revalidate them at the larger scale.

Before fixing the main run's learning rate, perform a short, separately identified LR stability pilot on the selected model and all four arms. Compare a conservative grid: 1.5B `{5e-6, 1e-5, 2e-5}`; 3B `{2.5e-6, 5e-6, 1e-5}`. Start with at most the first 0.25 corpus pass per LR/arm; compare train and held-out losses, gradient norms, update-to-update instability, and competence measures. Select one common LR for all four conditions using the preregistered loss/competence rule, then freeze the complete matrix configuration before inspecting social outcomes. The 0.5B LR `2e-5` is included as an upper candidate only for 1.5B and is not presumed transferable. If this LR pilot is treated as training rather than configuration work, obtain the user's review of its frozen plan before execution.

## Full-parameter memory and compute

The existing engine uses FP32 parameters and gradients plus two FP32 Adam moments: a lower bound of about 16 bytes per parameter before activations, CUDA workspaces, allocator reserve and optimizer-step temporaries.

| Parameters | Lower-bound state | Practical implication |
|---:|---:|---|
| 1.5B | 24 GB (22.4 GiB) | A 48-GB GPU is a plausible single-device target; measure peak memory with the real 2,048-target batch first. |
| 3B | 48 GB (44.7 GiB) | An 80-GB GPU is the safer single-device target. A 48-GB GPU cannot hold the lower-bound state plus activations/workspaces. |
| 7B contingency | 112 GB (104.3 GiB) | Requires sharding/offload or multiple large-memory GPUs; the current single-GPU engine is not sufficient. |

Approximate dense training work is `6 × parameter_count × prediction_tokens`. Across four arms through four passes this is approximately 128 PFLOP at 1.5B and 256 PFLOP at 3B, excluding evaluation, optimizer overhead, checkpoint I/O and padding. Measure actual tokens/sec and peak memory in the LR pilot; derive accelerator-hours from observed throughput. No dollar estimate is defensible until provider, region/instance, precision, measured throughput and storage/billing treatment are specified. Do not turn an estimate into a spend cap.

The current training engine is single-GPU and does not enable activation checkpointing or FSDP. If the selected scale does not fit its full optimizer state and activations, first implement and separately validate sharding or checkpointing while preserving optimizer semantics and token accounting. Do not quietly change precision or optimizer-state format inside the primary comparison.

## Forgetting, replay and governance factors

- Compare held-out neutral loss, domain-separated calibration, explicit-evidence social reasoning, nonsocial reasoning and behavioral outcomes at baseline and every checkpoint. Stop interpretation at the first checkpoint with clear predictive/competence collapse; keep the raw run and label it adverse rather than deleting it.
- Preserve the existing matched neutral replay and held-out anchors. Its presence is not evidence that catastrophic forgetting has been prevented.
- Keep governance separate: first compare corpus diversity with AEGIS disabled. A later AEGIS experiment uses the same selected model, corpus, arm, seed and token schedule and changes governance as its own factor. `shadow` and `active` require the private adapter and approved private runtime. Keep AEGIS code, state and IP-protected logs out of public Modal artifacts and AWS bundles.

## Commands after selection

Existing launcher is hard-coded for the 0.5B subject and is not safe to use unchanged for 1.5B/3B training. Implement a model-configurable training launcher only after baseline review, then freeze its model revision, memory strategy, optimizer, LR, token ladder and corpus hashes before any full four-arm matrix. The prepared 0.5B command in `outputs/modal_production_combined_6070/CORPUS_READINESS_AND_NEXT_MATRIX.md` is a preserved comparator command, not a larger-model command.

