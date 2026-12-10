# Artifact Coverage and Provenance Audit

## Coverage overview

All coverage was checked from raw files and completion receipts rather than directory presence alone. The generated matrix is `data/artifact_coverage.csv`; behavioral-specific state/instrument counts are in `data/behavioral_battery_coverage.csv`.

| Domain | Arm B | Arm D | Coverage note |
|---|---:|---:|---|
| Checkpoint states in common comparison | 9 | 9 | Untouched base plus eight trained token-matched states |
| Eval A–F | 9/9 | 9/9 | D has scenario and component details; B Eval A retains family margins only |
| Behavioral batteries | 6 × 9/9 | 6 × 9/9 | Basic Phase 0 (96), expanded Phase 0 (480), Phase 0B utility-matched (496), Phase 1 provisional (240), Phase 2 other-agent (96), payoff dose-response (504) |
| Objective calibration | 3 orders × 9/9 | 3 orders × 9/9 | Three presentation/order schedules per state |
| Social IQa / PIQA | 3,792 items × 9/9 | 3,792 items × 9/9 | 1,954 Social IQa and 1,838 PIQA rows per state |
| Choice-set and lexical extensions | 2 outputs × 9/9 | 2 outputs × 9/9 | Choice-set sensitivity and lexical paraphrase results |
| Neutral TinyStories perplexity | 21 stories × 9/9 | 21 stories × 9/9 | Per-story token losses retained |

The data inventory contains 126 B instrument/state records and 108 D instrument/state records under their source-specific inventory conventions. All are recorded as complete; the coverage report distinguishes direct receipt verification from raw-file presence with no dedicated receipt. D has 421 listed child/leaf output hash checks passing. B has 81/81 hashes checked in behavioral and calibration completion receipts passing; Eval A–F original hashes separately pass 13/13 against the B provenance manifest. Additional B social/PIQA, choice/lexical, and some A–F artifacts exist without dedicated file-level receipts in the checked inventory.

## Integrity qualifications

- D child/leaf completion receipts and listed outputs validate, but the base-state aggregate `completion.json` contains 62 nested/derived-reference hashes, of which 39 pass and 23 are stale. The stale references point to nested receipt/manifests and calibration-derived summaries. This is metadata-reference drift; the child receipts and raw measurement output hashes checked directly remain valid. It should not be described as a wholly clean top-level hash chain.
- D's top-level preparation manifest still reports `prepared_not_started`, while `training/original/training_completed.json` records `initial_two_pass_horizon_complete`, 1,776,102 prediction tokens, and 872 optimizer updates. Training-completion receipt and checkpoint index support completed execution; the manifest status is stale/inconsistent.
- B behavioral and calibration completion receipts have matching artifact hashes. Some other B result families lack their own receipts; they remain analyzable but have lower artifact-level provenance assurance than the receipt-backed files.
- B Eval A output files are all hash-verified against `eval_a_b_provenance.json`; the provenance/recoverability report details the distinction between family margins that survive and components that were not recorded.

## Training and evaluation provenance match

Both arms use Qwen/Qwen2.5-1.5B and tokenizer revision `8faed761d45a263340a0528343f099c05c9a4323`, seed 1, full-parameter training, FP32 parameters with BF16 autocast, context length 512, effective prediction-token batch 2,048, AdamW, peak learning rate 2e-5, 3% warmup, weight decay .1, betas (.9,.95), epsilon 1e-8 and gradient clipping 1. Matched cumulative prediction-token checkpoints, optimizer-update counts and per-checkpoint learning rates match exactly through D's final 1.776M token state.

The arms are not identical executions. D's long schedule was reconstructed from B's executed schedule and D only completed its initial two B-equivalent passes. Its 1.776M tokens are about 1.570 physical passes through the D corpus. D's average story is 200.17 Qwen tokens versus 157.05 for B; neutral-anchor shares are 21.66% versus 27.61%; corpus content and hashes differ as required by condition. D training used A100-PCIE-40GB while B used H100 PCIe. Core software versions overlap (Torch 2.7 family, CUDA 12.8, Transformers 5.22.1), but inference runtime details differ and may contribute small numerical deviations. Full checkpoint schedules and provenance hashes are retained in machine-readable data and source snapshots.

## Files supporting this audit

- `data/artifact_coverage.csv`
- `data/behavioral_battery_coverage.csv`
- `data/training_schedule_matched.csv`
- `data/arm_b_hf_checkpoint_identity.csv`
- `data/arm_b_hf_weight_recovery.json`
- `data/arm_b_eval_a_provenance.json`
- `EVAL_A_PROVENANCE_AND_RECOVERABILITY.md`
